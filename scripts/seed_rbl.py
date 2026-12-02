"""Run inside Odoo shell on a LOCAL demonstration database. Safe to re-run."""

import os
from datetime import timedelta
from odoo import fields
from odoo.addons.rbl_access.models.domain import ROLES
from odoo.addons.rbl_orders.models.domain import local

password = os.environ.get("RBL_DEMO_PASSWORD")
if not password or len(password) < 10:
    raise ValueError(
        "Atur RBL_DEMO_PASSWORD (min. 10 karakter) untuk basis data demo lokal."
    )
users = {}
for role, label in ROLES.items():
    login = "demo." + role
    u = (
        env["res.users"]
        .with_context(active_test=False)
        .search([("login", "=", login)], limit=1)
    )
    if u and u.rbl_role != role:
        raise ValueError("Login sudah digunakan oleh akun lain: " + login)
    if not u:
        u = (
            env["res.users"]
            .with_context(no_reset_password=True)
            .create(
                dict(
                    name=label + " Demo",
                    login=login,
                    password=password,
                    tz="Asia/Jakarta",
                    rbl_role=role,
                    groups_id=[(6, 0, [env.ref("rbl_access.g_" + role).id])],
                )
            )
        )
    users[role] = u


def svc(r):
    return env["rbl.service"].with_user(users[r])


items = [
    ("BLN-001", "Bolen Cokelat Keju", "bakery", 5000, 120, 40),
    ("BLN-002", "Bolen Pisang Keju", "bakery", 5000, 85, 30),
    ("RTI-001", "Roti Abon", "bakery", 6000, 12, 20),
    ("KCH-001", "Brownies Panggang", "kitchen", 15000, 0, 15),
    ("BLN-003", "Bolen Pisang Cokelat", "bakery", 6000, 60, 30),
    ("KCH-002", "Pie Susu", "kitchen", 4000, 8, 15),
]
prods = {}
for code, n, s, price, stock, minstock in items:
    pr = (
        env["rbl.product"]
        .with_context(active_test=False)
        .search([("code", "=", code)], limit=1)
    )
    prods[code] = pr.id or svc("admin")._op_product(
        dict(
            code=code,
            name=n,
            section=s,
            unit="pcs",
            category_id=env.ref("rbl_orders.category_" + s).id,
            price=price,
            stock=stock,
            minimum=minstock,
            reason="Saldo awal demo",
        )
    )
if not env["ir.config_parameter"].sudo().get_param("rbl.demo_seeded"):
    now = fields.Datetime.now()
    for i, (name, code, minutes, qty) in enumerate(
        [
            ("Siti Aminah", "BLN-001", -50, 24),
            ("Rina Wulandari", "BLN-002", 25, 12),
            ("Andi Pratama", "KCH-001", 110, 8),
            ("Toko Sinar Jaya", "BLN-001", 210, 15),
            ("Nisa Putri", "RTI-001", 350, 7),
            ("Dewi Lestari", "KCH-002", 480, 6),
        ]
    ):
        sec = "kitchen" if code.startswith("KCH") else "bakery"
        sv = "sk" if sec == "kitchen" else "sb"
        sc = "ck" if sec == "kitchen" else "cb"
        t = local(now + timedelta(minutes=minutes))
        oid = svc("cp")._op_order_save(
            dict(
                customer=name,
                section=sec,
                channel=["store", "wa", "go"][i % 3],
                ordered=local(now - timedelta(hours=4)),
                pickup=t,
                priority="high" if i == 0 else "normal",
                lines=[dict(product_id=prods[code], qty=qty)],
            )
        )
        if i != 4:
            svc("sp")._op_assign(
                dict(
                    id=oid,
                    section=sec,
                    pic_id=users[sc].id,
                    scheduled=t,
                    priority="high" if i == 0 else "normal",
                )
            )
            svc("cp")._op_transition(dict(id=oid, state="confirmed"))
        if i in (0, 1, 5):
            svc(sc)._op_transition(dict(id=oid, state="production"))
        if i in (1, 5):
            svc(sc)._op_transition(dict(id=oid, state="ready"))
        if i == 5:
            svc("cp")._op_transition(dict(id=oid, state="done"))
        svc(sv)._op_capacity_save(
            dict(
                day=t[:10],
                section=sec,
                product_id=prods[code],
                unit="pcs",
                amount=18 if i == 0 else 35,
                validated=True,
                confirmed=True,
            )
        )
    if "rbl.report" in env:
        env["rbl.report"].sudo()._tick()
    else:
        env["rbl.service"].sudo()._escalate_active_orders()
    env["ir.config_parameter"].sudo().set_param("rbl.demo_seeded", "1")
env.cr.commit()
print("Data demo SIP3T-RBL siap. Login: " + ", ".join("demo." + r for r in ROLES))
