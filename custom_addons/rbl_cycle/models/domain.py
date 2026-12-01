from odoo import models, fields
from odoo.addons.rbl_access.models.domain import OPS, SUP, PART
from odoo.addons.rbl_orders.models.domain import dt, local, ensure, SECTIONS


class Signal(models.Model):
    _name = "rbl.signal"
    _description = "Notifikasi, tugas dan eskalasi"
    _order = "id desc"
    order_id = fields.Many2one(
        "rbl.pesanan", required=True, index=True, ondelete="cascade"
    )
    recipient_id = fields.Many2one("res.users", required=True, index=True)
    kind = fields.Selection(
        [
            ("assignment", "Penugasan"),
            ("issue", "Kendala"),
            ("reminder", "Pengingat tenggat"),
            ("escalation", "Eskalasi"),
        ],
        required=True,
    )
    reason = fields.Char(required=True)
    stage = fields.Selection(
        [
            ("wait", "Menunggu Tindak Lanjut"),
            ("work", "Sedang Ditangani"),
            ("closed", "Selesai Ditangani"),
        ],
        default="wait",
    )
    follow = fields.Text()
    read_at = fields.Datetime()
    dedup = fields.Char(index=True)
    _sql_constraints = [
        ("unique_delivery", "unique(dedup)", "Notifikasi ini telah terkirim.")
    ]


class CycleService(models.AbstractModel):
    _inherit = "rbl.service"

    def _people(self, roles):
        return self.env["res.users"].sudo().search([("rbl_role", "in", list(roles))])

    def _supervisors(self, section):
        return self._people({"sb" if section == "bakery" else "sk"}) or self._people(
            {"sp", "head"}
        )

    def _signal(self, o, users, kind, reason, key=None):
        box = self.env["rbl.signal"].sudo()
        for u in users:
            k = f"{o.id}:{kind}:{u.id}:{key}" if key else False
            if k and box.search_count([("dedup", "=", k)]):
                continue
            box.create(
                dict(
                    order_id=o.id, recipient_id=u.id, kind=kind, reason=reason, dedup=k
                )
            )
            if kind == "escalation":
                self._audit(
                    "Kirim eskalasi",
                    "Eskalasi",
                    o.name,
                    o.section,
                    None,
                    {
                        "alasan": reason,
                        "penerima": u.name,
                        "status": "Menunggu Tindak Lanjut",
                    },
                )

    def _op_people(self, p):
        self._allow(OPS)
        return [
            dict(
                id=u.id, name=u.name, role=u.rbl_role, section=PART.get(u.rbl_role, "")
            )
            for u in self._people(SUP | {"cp", "cb", "ck", "head"})
        ]

    def _op_assign(self, p):
        o = self._record("rbl.pesanan", p["id"])
        self._section(o.section, SUP)
        sec = p.get("section", o.section)
        self._section(sec, SUP)
        pic = self._people(
            {"cb" if sec == "bakery" else "ck", "sb" if sec == "bakery" else "sk"}
        ).filtered(lambda u: u.id == int(p["pic_id"]))
        ensure(
            pic and o.state not in ("done", "cancel"),
            "PIC atau status pesanan tidak sesuai.",
        )
        before = {
            "PIC": o.pic_id.name,
            "bagian": o.section,
            "prioritas": o.priority,
            "jadwal": local(o.scheduled),
        }
        o.sudo().write(
            dict(
                section=sec,
                pic_id=pic.id,
                priority=p.get("priority", "normal"),
                scheduled=dt(p.get("scheduled") or p.get("pickup")),
            )
        )
        self._signal(o, pic, "assignment", "Penugasan baru: " + o.name)
        self._audit(
            "Tetapkan PIC",
            "Pemenuhan",
            o.name,
            sec,
            before,
            {
                "PIC": pic.name,
                "bagian": sec,
                "prioritas": o.priority,
                "jadwal": local(o.scheduled),
                "catatan": p.get("note", ""),
            },
        )
        return True

    def _op_transition(self, p):
        o = self._record("rbl.pesanan", p["id"])
        r = self._allow(OPS)
        target = p["state"]
        old = o.state
        self._check_ref("state", target)
        ensure(
            (old, target)
            in {
                ("new", "confirmed"),
                ("confirmed", "production"),
                ("production", "ready"),
                ("ready", "done"),
            },
            "Urutan status tidak sah.",
        )
        if target in ("confirmed", "done"):
            self._allow({"cp", "sp"})
        else:
            self._section(o.section, {"sb", "sk", "cb", "ck"})
            ensure(
                r in SUP or self.env.user == o.pic_id,
                "Pesanan tidak ditugaskan kepada Anda.",
            )
        o.sudo().write(
            dict(
                state=target,
                **({"finished": fields.Datetime.now()} if target == "done" else {}),
            )
        )
        if p.get("issue"):
            self._signal(o, self._supervisors(o.section), "issue", p["issue"])
        self._audit(
            "Perbarui status",
            "Pemenuhan",
            o.name,
            o.section,
            old,
            dict(status=target, catatan=p.get("note", ""), kendala=p.get("issue", "")),
        )
        return True

    def _op_cancel(self, p):
        o = self._record("rbl.pesanan", p["id"])
        self._section(o.section, SUP | {"head", "cp"})
        reason = (p.get("reason") or "").strip()
        ensure(
            reason and p.get("confirmed") is True,
            "Alasan dan konfirmasi pembatalan wajib diisi.",
        )
        ensure(o.state not in ("done", "cancel"), "Pesanan sudah ditutup.")
        self._check_ref("state", "cancel")
        old = o.state
        o.sudo().write(dict(state="cancel", cancel_reason=reason))
        self._audit(
            "Batalkan pesanan",
            "Pesanan",
            o.name,
            o.section,
            old,
            {"status": "Dibatalkan", "alasan": reason},
        )
        return True

    def _op_inbox(self, p):
        self._allow(OPS)
        return self.env["rbl.signal"].search_read(
            [("recipient_id", "=", self.env.uid)],
            ["order_id", "kind", "reason", "stage", "read_at", "create_date"],
            limit=80,
        )

    def _op_read(self, p):
        s = self._record("rbl.signal", p["id"])
        ensure(s.recipient_id.id == self.env.uid, "Penerima tidak sesuai.")
        s.sudo().write({"read_at": fields.Datetime.now()})
        return True


class CancelWizard(models.TransientModel):
    _name = "rbl.cancel.wizard"
    _description = "Konfirmasi pembatalan pesanan"
    order_id = fields.Many2one("rbl.pesanan", required=True)
    reason = fields.Text(string="Alasan pembatalan", required=True)

    def action_confirm(self):
        self.ensure_one()
        self.env["rbl.service"]._op_cancel(
            dict(id=self.order_id.id, reason=self.reason, confirmed=True)
        )
        return {"type": "ir.actions.act_window_close"}
