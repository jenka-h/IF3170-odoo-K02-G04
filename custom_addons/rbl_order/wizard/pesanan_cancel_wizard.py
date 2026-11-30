# -*- coding: utf-8 -*-
from odoo import models, fields, _
from odoo.exceptions import UserError


class RblPesananCancelWizard(models.TransientModel):
    """
    Wizard untuk membatalkan pesanan dan mencatat alasan pembatalan (FR-06).
    """
    _name = "rbl.pesanan.cancel.wizard"
    _description = "Wizard Pembatalan Pesanan"

    pesanan_id = fields.Many2one(
        "rbl.pesanan",
        string="Pesanan",
        required=True,
    )
    alasan_pembatalan = fields.Text(
        string="Alasan Pembatalan",
        required=True,
        help="Wajib memasukkan alasan mengapa pesanan ini dibatalkan.",
    )

    def action_confirm_cancel(self):
        self.ensure_one()
        if not self.alasan_pembatalan:
            raise UserError(_("Mohon isi alasan pembatalan pesanan."))
        if self.pesanan_id.status == "selesai":
            raise UserError(_("Pesanan yang sudah selesai tidak dapat dibatalkan."))

        self.pesanan_id.write({
            "status": "batal",
            "alasan_pembatalan": self.alasan_pembatalan,
        })
        # Mencatat log di chatter pesanan
        self.pesanan_id.message_post(
            body=_("Pesanan dibatalkan dengan alasan: %s") % self.alasan_pembatalan
        )
        return {"type": "ir.actions.act_window_close"}
