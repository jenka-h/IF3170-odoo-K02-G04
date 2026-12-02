from odoo.tests import tagged
from odoo.exceptions import AccessError
from odoo.addons.rbl_access.testing import BusinessCase


@tagged("post_install", "-at_install", "rbl")
class TestMonitor(BusinessCase):
    def test_fr12_scheduled(self):
        oid, p = self.order(delta=-1)
        self.s("sb")._op_assign(
            dict(id=oid, pic_id=self.users["cb"].id, scheduled=p["pickup"])
        )
        job = self.env["rbl.report"]
        job._tick()
        job._tick()
        ns = self.env["rbl.signal"].search(
            [("order_id", "=", oid), ("kind", "=", "reminder")]
        )
        self.assertEqual(len(ns), 1)
        self.assertEqual(ns.recipient_id, self.users["cb"])
        self.assertTrue(self.s("sb")._op_issues({"order": oid}))

    def test_fr14_dashboard(self):
        self.order(delta=-1)
        r = self.s("sb")._op_dashboard({"q": "Pembeli uji"})
        self.assertEqual((r["active"], r["late"]), (1, 1))
        self.assertEqual(self.s("sk")._op_dashboard({"q": "Pembeli uji"})["active"], 0)

    def test_fr16_report(self):
        self.order()
        self.assertEqual(
            self.s("sb")._op_report({"q": "Pembeli uji", "channel": "wa"})["total"],
            20000,
        )
        self.assertEqual(self.s("sk")._op_report({"q": "Pembeli uji"})["count"], 0)
        with self.assertRaises(AccessError):
            self.s("cb")._op_report({})
