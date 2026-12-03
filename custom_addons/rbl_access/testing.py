"""Shared Odoo fixture for the five job packages (test transactions only)."""

from datetime import datetime, timedelta
from odoo.tests.common import TransactionCase
from .models.domain import ROLES


class BusinessCase(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.users = {}
        for r, label in ROLES.items():
            cls.users[r] = (
                cls.env["res.users"]
                .with_context(no_reset_password=True)
                .create(
                    dict(
                        name=label,
                        login="test.rbl." + r,
                        rbl_role=r,
                        groups_id=[(6, 0, [cls.env.ref("rbl_access.g_" + r).id])],
                    )
                )
            )

    def s(self, r):
        return self.env["rbl.service"].with_user(self.users[r])

    def product(self, sec="bakery", code="T01"):
        return self.s("admin")._op_product(
            dict(
                name="Bolen " + code,
                code=code,
                section=sec,
                unit="pcs",
                category_id=self.env.ref("rbl_orders.category_" + sec).id,
                price=5000,
                stock=100,
                minimum=10,
                active=True,
            )
        )

    def params(self, pid, sec="bakery", delta=2):
        t = datetime.utcnow() + timedelta(hours=7)
        return dict(
            customer="Pembeli uji",
            section=sec,
            channel="wa",
            ordered=(t - timedelta(days=1)).isoformat(timespec="minutes"),
            pickup=(t + timedelta(hours=delta)).isoformat(timespec="minutes"),
            lines=[dict(product_id=pid, qty=4)],
        )

    def order(self, sec="bakery", delta=2):
        p = self.params(self.product(sec), sec, delta)
        return self.s("cp")._op_order_save(p), p
