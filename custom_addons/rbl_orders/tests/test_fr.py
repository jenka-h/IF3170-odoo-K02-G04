from datetime import datetime, timedelta
from odoo.tests import tagged
from odoo.exceptions import AccessError, ValidationError
from odoo.addons.rbl_access.testing import BusinessCase


@tagged("post_install", "-at_install", "rbl")
class TestOrders(BusinessCase):
    def test_fr03_inactive(self):
        pid = self.product()
        self.env["rbl.product"].browse(pid).active = False
        with self.assertRaises(ValidationError):
            self.s("cp")._op_order_save(self.params(pid))
        with self.assertRaises(AccessError):
            self.env["rbl.product"].with_user(self.users["cb"]).browse(pid).write(
                {"stock": 25}
            )

    def test_fr04_create_payment(self):
        oid, p = self.order()
        o = self.s("sp")._op_order({"id": oid})
        self.assertTrue(o["name"].startswith("ORD/"))
        self.assertEqual((o["state"], o["total"]), ("new", 20000))
        self.s("cp")._op_payment(dict(id=oid, amount=5000, method="qris"))
        self.assertEqual(
            self.s("sp")._op_order({"id": oid})["payments"][0]["amount"], 5000
        )
        self.assertEqual(
            self.env["rbl.product"].browse(p["lines"][0]["product_id"]).stock, 100
        )
        with self.assertRaises(ValidationError):
            self.s("sp")._op_order_save(dict(p, lines=[]))

    def test_fr05_update(self):
        oid, p = self.order()
        p.update(
            id=oid,
            pickup=(datetime.fromisoformat(p["pickup"]) + timedelta(hours=1)).isoformat(
                timespec="minutes"
            ),
        )
        with self.assertRaises(ValidationError):
            self.s("cp")._op_order_save(p)
        self.s("sp")._op_order_save(dict(p, confirmed=True, note="Jadwal baru"))
        self.assertEqual(self.s("sp")._op_order({"id": oid})["note"], "Jadwal baru")
