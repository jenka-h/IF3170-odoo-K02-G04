from collections import Counter
from datetime import timedelta
from odoo import api, models, fields
from odoo.addons.rbl_access.models.domain import OPS, REPORT
from odoo.addons.rbl_orders.models.domain import local, ensure, dt


class Monitor(models.AbstractModel):
    _name = "rbl.report"
    _description = "Pemantau terjadwal"

    @api.model
    def _tick(self):
        service = self.env["rbl.service"]
        now = fields.Datetime.now()
        span = int(
            self.env["ir.config_parameter"]
            .sudo()
            .get_param("rbl.reminder_minutes", "60")
        )
        orders = (
            self.env["rbl.pesanan"]
            .sudo()
            .search([("state", "not in", ["cancel", "done"])])
        )
        by_day = {}
        for o in orders:
            sec = o.section
            deadline = o.pickup
            key = str(deadline)
            if deadline <= now + timedelta(minutes=span):
                service._signal(
                    o,
                    o.pic_id or service._supervisors(sec),
                    "reminder",
                    "Terlambat" if deadline < now else "Mendekati tenggat",
                    key,
                )
            reasons = []
            if deadline < now:
                reasons.append("Terlambat")
            if not o.pic_id and deadline <= now + timedelta(minutes=span):
                reasons.append("Belum memiliki PIC")
            day = local(o.scheduled or deadline)[:10]
            if day not in by_day:
                by_day[day] = {
                    (r["section"], r["product_id"], r["unit"])
                    for r in service.sudo()._capacity_rows(day, day)
                    if r["indicator"] == "Overload"
                }
            if any((sec, l.product_id.id, l.unit) in by_day[day] for l in o.line_ids):
                reasons.append("Kapasitas terlampaui")
            for reason in reasons:
                service._signal(
                    o,
                    service._supervisors(sec),
                    "escalation",
                    reason,
                    key + ":" + reason,
                )


class Reporting(models.AbstractModel):
    _inherit = "rbl.service"

    def _op_dashboard(self, p):
        self._allow(OPS)
        now = fields.Datetime.now()
        span = int(
            self.env["ir.config_parameter"]
            .sudo()
            .get_param("rbl.reminder_minutes", "60")
        )
        os = self.env["rbl.pesanan"].search(self._domain(p))
        active = os.filtered(lambda x: x.state not in ("done", "cancel"))
        late = active.filtered(lambda x: x.pickup < now)
        near = active.filtered(
            lambda x: now <= x.pickup <= now + timedelta(minutes=span)
        )
        day = p.get("day") or local(now)[:10]
        cap = self._capacity_rows(day, day, p.get("section"))
        return dict(
            active=len(active),
            near=len(near),
            late=len(late),
            production=len(os.filtered(lambda o: o.state == "production")),
            ready=len(os.filtered(lambda o: o.state == "ready")),
            done=len(os.filtered(lambda o: o.state == "done")),
            over=sum(r["indicator"] == "Overload" for r in cap),
            states=dict(Counter(os.mapped("state"))),
            trend=dict(sorted(Counter(local(o.ordered)[:10] for o in os).items())),
            capacity=cap,
            attention=[self._summary(o) for o in (late | near)[:12]],
        )

    def _op_report(self, p):
        self._allow(REPORT)
        ensure(
            not (p.get("since") and p.get("until") and p["until"] < p["since"]),
            "Rentang tanggal tidak sah.",
        )
        os = self.env["rbl.pesanan"].search(self._domain(p), order="ordered desc")
        now = fields.Datetime.now()
        rows = [
            dict(
                self._summary(o),
                late=bool((o.finished or now) > o.pickup and o.state != "cancel"),
            )
            for o in os
        ]
        return dict(
            trend=dict(sorted(Counter(local(o.ordered)[:10] for o in os).items())),
            rows=rows,
            count=len(rows),
            total=sum(o.total for o in os),
            done=sum(o.state == "done" for o in os),
            cancel=sum(o.state == "cancel" for o in os),
            late=sum(x["late"] for x in rows),
            states=dict(Counter(os.mapped("state"))),
            channels=dict(Counter(os.mapped("channel"))),
        )
