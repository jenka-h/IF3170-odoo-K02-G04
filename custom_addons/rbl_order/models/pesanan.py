# -*- coding: utf-8 -*-
from odoo import models, fields, api, _
from odoo.exceptions import UserError


class RblPesanan(models.Model):
    """
    Kelas yang merepresentasikan pesanan pelanggan (Tabel 1.16 & D-02).
    Mengelola informasi pesanan mulai dari pencatatan hingga pemenuhan atau pembatalan.
    """
    _name = "rbl.pesanan"
    _description = "Pesanan Pelanggan"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "jadwal_pengambilan asc, id desc"

    name = fields.Char(
        string="Nomor Pesanan",
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: _("New"),
        tracking=True,
    )
    pelanggan_id = fields.Many2one(
        "res.partner",
        string="Pelanggan",
        required=True,
        tracking=True,
    )
    nomor_kontak = fields.Char(
        related="pelanggan_id.phone",
        string="Nomor Kontak",
        readonly=True,
    )
    kanal_pemesanan = fields.Selection(
        [
            ("offline", "Toko Langsung (Offline)"),
            ("whatsapp", "WhatsApp"),
            ("telepon", "Telepon"),
            ("lainnya", "Lainnya"),
        ],
        string="Kanal Pemesanan",
        default="offline",
        required=True,
        tracking=True,
    )
    waktu_pemesanan = fields.Datetime(
        string="Waktu Pemesanan",
        default=fields.Datetime.now,
        required=True,
        readonly=True,
    )
    jadwal_pengambilan = fields.Datetime(
        string="Jadwal Pengambilan",
        required=True,
        tracking=True,
    )
    status = fields.Selection(
        [
            ("draft", "Draft"),
            ("konfirmasi", "Dikonfirmasi"),
            ("proses", "Sedang Diproses"),
            ("siap_ambil", "Siap Diambil"),
            ("selesai", "Selesai"),
            ("batal", "Dibatalkan"),
        ],
        string="Status",
        default="draft",
        required=True,
        tracking=True,
    )
    prioritas = fields.Selection(
        [
            ("0", "Normal"),
            ("1", "Tinggi"),
            ("2", "Sangat Mendesak"),
        ],
        string="Prioritas",
        default="0",
        tracking=True,
    )
    pic_id = fields.Many2one(
        "res.users",
        string="Penanggung Jawab (PIC)",
        tracking=True,
        help="Pengguna yang ditugaskan menangani pemenuhan pesanan ini (FR-09)",
    )
    produksi_id = fields.Many2one(
        "rbl.produksi",
        string="Bagian Produksi",
        tracking=True,
        help="Bagian produksi yang menangani pesanan (Bakery / Kitchen)",
    )
    alasan_pembatalan = fields.Text(
        string="Alasan Pembatalan",
        readonly=True,
        tracking=True,
    )
    catatan_pengelolaan = fields.Text(
        string="Catatan Pesanan",
    )
    total_harga = fields.Monetary(
        string="Total Harga",
        compute="_compute_total_harga",
        store=True,
        currency_field="currency_id",
        tracking=True,
    )
    currency_id = fields.Many2one(
        "res.currency",
        string="Mata Uang",
        default=lambda self: self.env.company.currency_id,
    )
    detail_ids = fields.One2many(
        "rbl.pesanan.line",
        "pesanan_id",
        string="Detail Pesanan",
    )

    @api.depends("detail_ids.subtotal")
    def _compute_total_harga(self):
        for record in self:
            record.total_harga = sum(record.detail_ids.mapped("subtotal"))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", _("New")) == _("New"):
                vals["name"] = self.env["ir.sequence"].next_by_code("rbl.pesanan") or _("New")
        return super(RblPesanan, self).create(vals_list)

    # FR-08: Alur Status Pengerjaan
    def action_konfirmasi(self):
        for rec in self:
            if rec.status != "draft":
                raise UserError(_("Hanya pesanan berstatus Draft yang dapat dikonfirmasi."))
            rec.status = "konfirmasi"

    def action_proses(self):
        for rec in self:
            if rec.status != "konfirmasi":
                raise UserError(_("Pesanan harus dalam status Dikonfirmasi sebelum dapat diproses."))
            rec.status = "proses"

    def action_siap_ambil(self):
        for rec in self:
            if rec.status != "proses":
                raise UserError(_("Hanya pesanan yang sedang diproses yang dapat diubah ke Siap Diambil."))
            rec.status = "siap_ambil"

    def action_selesai(self):
        for rec in self:
            if rec.status != "siap_ambil":
                raise UserError(_("Pesanan harus berstatus Siap Diambil sebelum diselesaikan/diserahkan ke pelanggan."))
            rec.status = "selesai"

    def action_batal_wizard(self):
        """Membuka pop-up wizard untuk mengisi alasan pembatalan (FR-06)."""
        self.ensure_one()
        if self.status == "selesai":
            raise UserError(_("Pesanan yang sudah selesai tidak dapat dibatalkan!"))
        return {
            "name": _("Batalkan Pesanan"),
            "type": "ir.actions.act_window",
            "res_model": "rbl.pesanan.cancel.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {"default_pesanan_id": self.id},
        }


class RblPesananLine(models.Model):
    """
    Kelas yang merepresentasikan rincian produk dalam suatu pesanan (Tabel 1.18 & D-03).
    Disediakan agar bagian 2 bisa melengkapi produk tanpa mengubah relasi.
    """
    _name = "rbl.pesanan.line"
    _description = "Detail Pesanan Pelanggan"

    pesanan_id = fields.Many2one(
        "rbl.pesanan",
        string="Pesanan",
        required=True,
        ondelete="cascade",
    )
    product_id = fields.Many2one(
        "product.product",
        string="Produk",
        required=True,
    )
    jumlah = fields.Float(
        string="Jumlah",
        default=1.0,
        required=True,
    )
    harga_satuan = fields.Monetary(
        string="Harga Satuan",
        related="product_id.lst_price",
        readonly=False,
    )
    subtotal = fields.Monetary(
        string="Subtotal",
        compute="_compute_subtotal",
        store=True,
    )
    currency_id = fields.Many2one(
        related="pesanan_id.currency_id",
        string="Mata Uang",
        readonly=True,
    )
    catatan = fields.Char(
        string="Catatan Khusus",
    )

    @api.depends("jumlah", "harga_satuan")
    def _compute_subtotal(self):
        for line in self:
            line.subtotal = line.jumlah * line.harga_satuan
