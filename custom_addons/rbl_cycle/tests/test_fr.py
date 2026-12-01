from odoo.tests import tagged
from odoo.exceptions import AccessError, ValidationError
from odoo.addons.rbl_access.testing import BusinessCase


@tagged("post_install", "-at_install", "rbl")
class TestCycle(BusinessCase):
    def test_fr06_cancel(self):
        oid, _ = self.order()
        p = dict(id=oid, reason="Permintaan pelanggan")
        with self.assertRaises(ValidationError):
            self.s("head")._op_cancel(p)
        self.s("head")._op_cancel(dict(p, confirmed=True))
        self.assertEqual(self.s("head")._op_order({"id": oid})["state"], "cancel")

    def test_fr07_scope(self):
        oid, _ = self.order()
        self.assertEqual(
            self.s("sb")._op_orders({"q": "Pembeli uji", "channel": "wa"})["count"], 1
        )
        self.assertEqual(self.s("ck")._op_orders({"q": "Pembeli uji"})["count"], 0)
        with self.assertRaises(AccessError):
            self.s("ck")._op_order({"id": oid})

    def test_fr08_fulfil(self):
        oid, _ = self.order()
        with self.assertRaises(ValidationError):
            self.s("sp")._op_transition({"id": oid, "state": "done"})
        self.s("sp")._op_transition({"id": oid, "state": "confirmed"})
        with self.assertRaises(ValidationError):
            self.s("cb")._op_transition({"id": oid, "state": "production"})
        self.s("sb")._op_transition(
            {"id": oid, "state": "production", "issue": "Oven diperiksa"}
        )
        self.assertTrue(self.s("sb")._op_inbox({}))
        self.s("sb")._op_transition({"id": oid, "state": "ready"})
        self.s("cp")._op_transition({"id": oid, "state": "done"})
        self.assertEqual(self.s("sp")._op_order({"id": oid})["state"], "done")

    def test_fr09_assignment(self):
        oid, p = self.order()
        data = dict(id=oid, section="bakery", scheduled=p["pickup"], priority="high")
        with self.assertRaises(ValidationError):
            self.s("sb")._op_assign(dict(data, pic_id=self.users["ck"].id))
        self.s("sb")._op_assign(dict(data, pic_id=self.users["cb"].id))
        self.assertEqual(self.s("cb")._op_inbox({})[0]["kind"], "assignment")
