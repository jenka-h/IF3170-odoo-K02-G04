from odoo.tests import tagged
from odoo.exceptions import AccessError, ValidationError
from odoo.addons.rbl_access.testing import BusinessCase


@tagged("post_install", "-at_install", "rbl")
class TestCapacity(BusinessCase):
    def slot(self):
        oid, p = self.order()
        return oid, dict(
            day=p["pickup"][:10],
            section="bakery",
            product_id=p["lines"][0]["product_id"],
            unit="pcs",
            amount=3,
            validated=True,
        )

    def test_fr10_confirm(self):
        _, p = self.slot()
        with self.assertRaises(AccessError):
            self.s("sk")._op_capacity_save(p)
        self.s("sb")._op_capacity_save(p)
        with self.assertRaises(ValidationError):
            self.s("sb")._op_capacity_save(dict(p, amount=2))
        with self.assertRaises(ValidationError):
            self.s("sb")._op_capacity_save(
                dict(p, amount=2, confirmed=True, previous_amount=1)
            )
        self.s("sb")._op_capacity_save(dict(p, amount=2, confirmed=True))
        self.assertEqual(self.s("sb")._op_capacities(p)[0]["amount"], 2)

    def test_fr11_comparison(self):
        oid, p = self.slot()
        s = self.s("sb")
        self.assertEqual(s._op_capacities(p)[0]["indicator"], "Belum tersedia")
        s._op_capacity_save(dict(p, validated=False))
        self.assertIsNone(s._op_capacities(p)[0]["excess"])
        s._op_capacity_save(p)
        row = s._op_capacities(p)[0]
        self.assertEqual(
            (row["load"], row["remaining"], row["excess"], row["indicator"]),
            (4, 0, 1, "Overload"),
        )
        self.assertEqual(self.s("cb")._op_capacities({"day": p["day"]})[0]["load"], 4)
        self.s("sp")._op_cancel(dict(id=oid, confirmed=True, reason="Batal"))
        self.assertEqual(s._op_capacities(p)[0]["load"], 0)

    def test_fr13_escalate(self):
        oid, slot = self.slot()
        s = self.s("sb")
        s._op_escalate(
            dict(id=oid, recipient_id=self.users["sb"].id, reason="Oven rusak")
        )
        signal = s._op_issues({"order": oid})[0]
        self.assertEqual(signal["stage"], "wait")
        with self.assertRaises(AccessError):
            self.s("sk")._op_follow(
                dict(id=signal["id"], stage="work", action="Periksa")
            )
        s._op_follow(dict(id=signal["id"], stage="closed", action="Oven pengganti"))
        self.assertEqual(s._op_issues({"order": oid, "stage": "closed"})[0]["follow"], "Oven pengganti")
        s._op_capacity_save(slot)
        service = self.env["rbl.service"].sudo()
        service._escalate_active_orders()
        service._escalate_active_orders()
        automatic = [
            row for row in s._op_issues({"order": oid, "stage": "wait"})
            if row["reason"] == "Kapasitas terlampaui"
        ]
        self.assertEqual(len(automatic), 1)
        self.assertEqual(automatic[0]["recipient"], self.users["sb"].name)
        self.assertEqual(self.s("cp")._op_order({"id": oid})["state"], "new")
