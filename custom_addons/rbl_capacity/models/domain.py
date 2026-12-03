from collections import defaultdict
from datetime import timedelta

from odoo import api, fields, models
from odoo.addons.rbl_access.models.domain import OPS, SUP
from odoo.addons.rbl_orders.models.domain import dt, local, num, ensure, SECTIONS


class Capacity(models.Model):
    _name = "rbl.capacity"
    _description = "Kapasitas harian per produk dan satuan"
    _order = "day desc,section,product_id"
    day = fields.Date(required=True, index=True)
    section = fields.Selection(SECTIONS, required=True)
    product_id = fields.Many2one("rbl.product", required=True)
    unit = fields.Char(required=True)
    amount = fields.Float(required=True)
    validated = fields.Boolean(default=False)
    _sql_constraints = [
        (
            "unique_slot",
            "unique(day,section,product_id,unit)",
            "Kapasitas untuk cakupan ini sudah tercatat.",
        )
    ]


class CapacityService(models.AbstractModel):
    _inherit = "rbl.service"

    def _op_capacity_save(self, p):
        self._section(p["section"], {"sb", "sk"})
        prod = self._record("rbl.product", p["product_id"])
        ensure(
            prod.active and prod.section == p["section"] and prod.unit == p["unit"],
            "Bagian, produk atau satuan tidak sesuai.",
        )
        key = dict(
            day=fields.Date.to_date(p["day"]),
            section=p["section"],
            product_id=prod.id,
            unit=p["unit"],
        )
        ensure(key["day"], "Periode wajib diisi.")
        c = self.env["rbl.capacity"].search(
            [(k, "=", v) for k, v in key.items()], limit=1
        )
        v = num(p["amount"])
        old = {"jumlah": c.amount, "valid": c.validated} if c else None
        ensure(
            not c
            or c.amount == v
            or (
                p.get("confirmed") is True
                and p.get("previous_amount", c.amount) == c.amount
            ),
            "Konfirmasi perubahan kapasitas diperlukan.",
        )
        vals = dict(amount=v, validated=p.get("validated") is True)
        if c:
            c.sudo().write(vals)
        else:
            c = self.env["rbl.capacity"].sudo().create(dict(key, **vals))
        self._audit(
            "Tetapkan kapasitas",
            "Kapasitas",
            prod.code,
            c.section,
            old,
            dict(key, **vals),
        )
        return c.id

    def _capacity_rows(self, start, end, section=None):
        dom = [("day", ">=", start), ("day", "<=", end)]
        if section:
            dom.append(("section", "=", section))
        rows = {}
        work = defaultdict(float)
        for c in self.env["rbl.capacity"].search(dom):
            key = (str(c.day), c.section, c.product_id.id, c.unit)
            rows[key] = dict(
                id=c.id,
                day=str(c.day),
                section=c.section,
                product_id=c.product_id.id,
                product=c.product_id.name,
                unit=c.unit,
                amount=c.amount,
                valid=c.validated,
            )
        # Production date takes precedence; otherwise use pickup day (WIB).
        a = dt(str(start))
        b = dt(str(end)) + timedelta(days=1)
        d = [
            ("order_id.state", "not in", ["cancel", "done"]),
            "|",
            "&",
            ("order_id.scheduled", ">=", a),
            ("order_id.scheduled", "<", b),
            "&",
            ("order_id.scheduled", "=", False),
            "&",
            ("order_id.pickup", ">=", a),
            ("order_id.pickup", "<", b),
        ]
        if section:
            d.append(("order_id.section", "=", section))
        for l in self.env["rbl.line"].search(d):
            o = l.order_id
            key = (
                local(o.scheduled or o.pickup)[:10],
                o.section,
                l.product_id.id,
                l.unit,
            )
            work[key] += l.qty
            rows.setdefault(
                key,
                dict(
                    id=False,
                    day=key[0],
                    section=o.section,
                    product_id=l.product_id.id,
                    product=l.product_id.name,
                    unit=l.unit,
                    amount=None,
                    valid=False,
                ),
            )
        for k, row in rows.items():
            load = work[k]
            cap = row["amount"]
            ok = row["valid"]
            row.update(
                load=load,
                left=cap - load if ok else None,
                remaining=max(cap - load, 0) if ok else None,
                excess=max(load - cap, 0) if ok else None,
                indicator=(
                    "Belum tersedia"
                    if not ok
                    else (
                        "Overload"
                        if load > cap
                        else "Hampir penuh" if cap and load >= 0.85 * cap else "Aman"
                    )
                ),
            )
        return sorted(rows.values(), key=lambda r: (r["day"], r["section"], r["product"]))

    def _op_capacities(self, p):
        self._allow(OPS)
        if p.get("section"):
            self._section(p["section"], OPS)
            ensure(p["section"] in dict(SECTIONS), "Bagian tidak valid.")
        day = fields.Date.to_date(p["day"])
        ensure(day, "Periode wajib diisi.")
        return self._capacity_rows(day, day, p.get("section"))

    @api.model
    def _cron_escalate(self):
        monitor = self.env.ref("rbl_monitor.monitor_cron", raise_if_not_found=False)
        if not monitor or not monitor.active:
            self._escalate_active_orders()

    def _escalate_active_orders(self):
        now = fields.Datetime.now()
        span = int(
            self.env["ir.config_parameter"].sudo().get_param("rbl.reminder_minutes", "60")
        )
        near_deadline = now + timedelta(minutes=span)
        orders = self.env["rbl.pesanan"].search(
            [("state", "not in", ["cancel", "done"])]
        )
        overload = {}
        for order in orders:
            day = local(order.scheduled or order.pickup)[:10]
            if day not in overload:
                overload[day] = {
                    (row["section"], row["product_id"], row["unit"])
                    for row in self._capacity_rows(day, day)
                    if row["indicator"] == "Overload"
                }
            reasons = []
            if order.pickup < now:
                reasons.append("Terlambat")
            if not order.pic_id and order.pickup <= near_deadline:
                reasons.append("Belum memiliki PIC")
            if any(
                (order.section, line.product_id.id, line.unit) in overload[day]
                for line in order.line_ids
            ):
                reasons.append("Kapasitas terlampaui")
            if reasons:
                recipients = self._supervisors(order.section)
                for reason in reasons:
                    self._signal(
                        order, recipients, "escalation", reason, f"{order.pickup}:{reason}"
                    )

    def _op_escalate(self, p):
        o = self._record("rbl.pesanan", p["id"])
        self._section(o.section, SUP | {"head", "cp", "cb", "ck"})
        targets = self._supervisors(o.section) | self._people({"head", "sp"})
        dest = targets.filtered(lambda u: u.id == int(p["recipient_id"]))
        reason = p.get("reason")
        ensure(
            dest
            and isinstance(reason, str)
            and reason.strip()
            and o.state not in ("cancel", "done"),
            "Penerima, alasan atau status tidak sah.",
        )
        self._signal(o, dest, "escalation", reason.strip())
        return True

    def _can_follow(self, signal, role):
        return signal.kind == "escalation" and (
            role in SUP | {"head"}
            or signal.recipient_id == self.env.user
            or signal.order_id.pic_id == self.env.user
        )

    def _op_follow(self, p):
        s = self._record("rbl.signal", p["id"])
        o = s.order_id
        role = self._section(o.section, OPS - {"admin"})
        ensure(self._can_follow(s, role), "Tindak lanjut di luar kewenangan.")
        action = p.get("action")
        ensure(
            isinstance(action, str) and action.strip() and p.get("stage") in ("work", "closed"),
            "Tindakan dan status wajib diisi.",
        )
        old = [s.stage, s.follow]
        s.sudo().write(dict(stage=p["stage"], follow=action.strip()))
        self._audit(
            "Tindak lanjut", "Eskalasi", o.name, o.section, old, [s.stage, s.follow]
        )
        return True

    def _op_issues(self, p):
        role = self._allow(OPS - {"admin"})
        ds = [("kind", "in", ["escalation", "reminder", "issue"])]
        if p.get("order"):
            order = self._record("rbl.pesanan", p["order"])
            ds.append(("order_id", "=", order.id))
        else:
            ds.append(("order_id.state", "not in", ["done", "cancel"]))
        if p.get("section"):
            self._section(p["section"], OPS - {"admin"})
            ds.append(("order_id.section", "=", p["section"]))
        if p.get("kind"):
            ds.append(("kind", "=", p["kind"]))
        if p.get("stage"):
            ds.extend([("kind", "=", "escalation"), ("stage", "=", p["stage"])])
        return [
            dict(
                id=s.id,
                order_id=s.order_id.id,
                name=s.order_id.name,
                customer=s.order_id.customer_id.name or "",
                state=s.order_id.state,
                section=s.order_id.section,
                pickup=local(s.order_id.pickup),
                pic=s.order_id.pic_id.name or "",
                kind=s.kind,
                reason=s.reason,
                stage=s.stage,
                follow=s.follow or "",
                recipient=s.recipient_id.name,
                can_follow=self._can_follow(s, role),
            )
            for s in self.env["rbl.signal"].search(ds)
        ]
