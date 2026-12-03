from odoo.tests import tagged
from odoo.exceptions import AccessError, ValidationError
from ..testing import BusinessCase


@tagged("post_install", "-at_install", "rbl")
class TestAccess(BusinessCase):
    def test_fr01_roles(self):
        for r in self.users:
            self.assertEqual(self.s(r)._op_boot({})["role"], r)
        with self.assertRaises(AccessError):
            self.env["rbl.service"].with_user(
                self.env.ref("base.public_user")
            )._op_boot({})

    def test_fr02_lifecycle(self):
        p = dict(
            name="Petugas",
            login="rbl.fixture",
            role="cb",
            password="test-only-abc",
            approved=True,
        )
        with self.assertRaises(AccessError):
            self.s("admin")._op_user_save(p)
        n = self.s("tech")._op_user_save(p)
        p.update(id=n, role="ck", active=False)
        with self.assertRaises(ValidationError):
            self.s("tech")._op_user_save(p)
        self.s("tech")._op_user_save(dict(p, confirmed=True))
        u = self.env["res.users"].browse(n)
        self.assertFalse(u.active)
        self.assertFalse(u.has_group("rbl_access.g_cb"))
        self.assertTrue(u.has_group("rbl_access.g_ck"))

    def test_fr15_history(self):
        self.s("admin")._audit("Koreksi", "Produk", "UJI", "bakery", 10, 20)
        rows = self.s("sb")._op_logs({"q": "UJI"})
        self.assertEqual((rows[0]["before"], rows[0]["after"]), ("10", "20"))
        self.assertFalse(self.s("sk")._op_logs({"q": "UJI"}))
        with self.assertRaises(AccessError):
            self.s("cb")._op_logs({})
