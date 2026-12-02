"""Shared authorization and audit. All business writes go through private, scoped services."""

import json
import time
from datetime import timedelta
from odoo import models, fields, api, SUPERUSER_ID, http
from odoo.exceptions import AccessError, AccessDenied, ValidationError

ROLES = dict(
    head="Kepala Toko",
    sp="Supervisor Pelayanan",
    sb="Supervisor Bakery",
    sk="Supervisor Kitchen",
    cp="SC Pelayanan",
    cb="SC Bakery",
    ck="SC Kitchen",
    admin="Admin Operasional",
    tech="Pengelola Teknis Sistem",
)
OPS = set(ROLES) - {"tech"}
SUP = {"sb", "sk", "sp"}
PART = {"sb": "bakery", "cb": "bakery", "sk": "kitchen", "ck": "kitchen"}
REPORT = SUP | {"head", "admin"}
AUDIT = SUP | {"head", "tech"}


class Users(models.Model):
    _inherit = "res.users"
    rbl_role = fields.Selection(
        list(ROLES.items()), groups="base.group_system", copy=False
    )

    @classmethod
    def _login(cls, db, login, password, user_agent_env):
        # Keep attempts even if Odoo rolls back its failed authentication transaction.
        # Serialize only this account; do not lock res_users across the core login.
        with cls.pool.cursor() as cr:
            cr.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
            cr.execute(
                "SELECT id FROM res_users WHERE login=%s AND active AND rbl_role IS NOT NULL",
                (login,),
            )
            row = cr.fetchone()
            if not row:
                return super()._login(db, login, password, user_agent_env)
            uid = row[0]
            cr.execute("SELECT pg_advisory_xact_lock(74173,%s)", (uid,))
            env = api.Environment(cr, SUPERUSER_ID, {})
            guards = env["rbl.attempt"]
            guard = guards.search([("user_id", "=", uid)], limit=1) or guards.create(
                {"user_id": uid}
            )
            now = fields.Datetime.now()
            if guard.until and guard.until > now:
                raise AccessDenied()
            n = 0 if guard.until else guard.failures
            try:
                result = super()._login(db, login, password, user_agent_env)
            except AccessDenied:
                n += 1
                guard.write(
                    {
                        "failures": n,
                        "until": now + timedelta(minutes=15) if n >= 5 else False,
                    }
                )
                cr.commit()
                raise
            guard.write({"failures": 0, "until": False})
            env["rbl.audit"].create(
                dict(
                    actor_id=uid,
                    action="Masuk",
                    module="Akses",
                    reference=login,
                    section="teknis",
                )
            )
            return result


class Attempt(models.Model):
    _name = "rbl.attempt"
    _description = "Pembatasan autentikasi"
    user_id = fields.Many2one("res.users", required=True, ondelete="cascade")
    failures = fields.Integer()
    until = fields.Datetime()
    _sql_constraints = [("account_unique", "unique(user_id)", "Akun harus unik.")]


class Http(models.AbstractModel):
    _inherit = "ir.http"

    @classmethod
    def _authenticate(cls, endpoint):
        sess = http.request.session
        if (
            sess.uid
            and sess.get("rbl_touch")
            and time.time() - sess["rbl_touch"] >= 900
        ):
            sess.logout(keep_db=True)
            http.request.env = api.Environment(http.request.env.cr, None, sess.context)
        res = super()._authenticate(endpoint)
        if (
            sess.uid
            and not sess.get("rbl_touch")
            and http.request.env["res.users"].sudo().browse(sess.uid).rbl_role
        ):
            sess["rbl_touch"] = time.time()
        return res


class Audit(models.Model):
    _name = "rbl.audit"
    _description = "Riwayat aktivitas"
    _order = "id desc"
    actor_id = fields.Many2one("res.users", required=True)
    action = fields.Char(required=True)
    module = fields.Char()
    reference = fields.Char(index=True)
    section = fields.Char(index=True)
    before = fields.Text()
    after = fields.Text()


class Service(models.AbstractModel):
    _name = "rbl.service"
    _description = "Layanan SIP3T-RBL"

    def _role(self):
        user = self.env.user
        role = user.sudo().rbl_role
        if role not in ROLES or not user.has_group("rbl_access.g_" + role):
            raise AccessError("Akun tidak memiliki peran SIP3T-RBL.")
        return role

    def _allow(self, roles):
        r = self._role()
        if r not in roles:
            raise AccessError("Tindakan di luar kewenangan Anda.")
        return r

    def _section(self, section, roles):
        r = self._allow(roles)
        if PART.get(r, section) != section:
            raise AccessError("Bagian berada di luar cakupan akses.")
        return r

    def _audit(self, action, module, ref, section="", before=None, after=None):
        def dump(v):
            return (
                json.dumps(v, ensure_ascii=False, default=str) if v is not None else ""
            )

        self.env["rbl.audit"].sudo().create(
            dict(
                actor_id=self.env.uid,
                action=action,
                module=module,
                reference=str(ref),
                section=section,
                before=dump(before),
                after=dump(after),
            )
        )

    def _record(self, model, key):
        rec = self.env[model].browse(int(key)).exists()
        if not rec:
            raise ValidationError("Data tidak ditemukan.")
        rec.check_access_rights("read")
        rec.check_access_rule("read")
        return rec

    def _op_boot(self, p):
        r = self._role()
        u = self.env.user
        return dict(
            role=r,
            roles=ROLES,
            name=u.name,
            login=u.login,
            email=u.email or "",
            id=u.id,
            section=PART.get(r, ""),
            modules=[
                m
                for m in ("orders", "cycle", "capacity", "monitor")
                if "rbl."
                + dict(
                    orders="pesanan",
                    cycle="signal",
                    capacity="capacity",
                    monitor="report",
                )[m]
                in self.env
            ],
        )

    def _op_profile(self, p):
        self._role()
        if not p.get("name", "").strip():
            raise ValidationError("Nama wajib diisi.")
        self.env.user.write(
            {"name": p["name"].strip(), "email": p.get("email") or False}
        )
        return True

    def _op_password(self, p):
        self._role()
        if len(p.get("new", "")) < 8:
            raise ValidationError("Gunakan sedikitnya delapan karakter.")
        self.env.user.change_password(p.get("old", ""), p["new"])
        return True

    def _op_users(self, p):
        self._allow({"tech"})
        return (
            self.env["res.users"]
            .sudo()
            .with_context(active_test=False)
            .search_read(
                [("rbl_role", "!=", False)],
                ["name", "login", "email", "active", "rbl_role", "login_date"],
                order="name",
            )
        )

    def _op_user_save(self, p):
        self._allow({"tech"})
        r = p.get("role")
        if r not in ROLES or not (
            p.get("name", "").strip() and p.get("login", "").strip()
        ):
            raise ValidationError("Nama, akun, dan peran wajib diisi.")
        group = self.env.ref("rbl_access.g_" + r)
        users = (
            self.env["res.users"]
            .sudo()
            .with_context(active_test=False, no_reset_password=True)
        )
        vals = dict(
            name=p["name"].strip(),
            login=p["login"].strip(),
            email=p.get("email", ""),
            rbl_role=r,
            tz="Asia/Jakarta",
        )
        if p.get("password"):
            if len(p["password"]) < 8:
                raise ValidationError("Kata sandi minimal delapan karakter.")
            vals["password"] = p["password"]
        before = {}
        if p.get("id"):
            u = users.browse(int(p["id"])).exists()
            if (
                not u
                or not u.rbl_role
                or u.has_group("base.group_system")
                or u == users.browse(self.env.uid)
            ):
                raise AccessError("Akun ini tidak dapat dikelola di sini.")
            if u.rbl_role != r and p.get("approved") is not True:
                raise ValidationError("Persetujuan perubahan peran diperlukan.")
            before = {"nama": u.name, "peran": u.rbl_role, "aktif": u.active}
            if u.active and not p.get("active", True) and not p.get("confirmed"):
                raise ValidationError("Konfirmasi penonaktifan akun diperlukan.")
            vals.update(
                active=bool(p.get("active", True)),
                groups_id=[
                    (3, self.env.ref("rbl_access.g_" + old).id)
                    for old in ROLES
                    if old != r
                ]
                + [(4, group.id)],
            )
            u.write(vals)
        else:
            if p.get("approved") is not True:
                raise ValidationError("Persetujuan pemberian peran diperlukan.")
            if "password" not in vals:
                raise ValidationError("Kata sandi awal wajib diisi.")
            u = users.create(dict(vals, groups_id=[(6, 0, [group.id])]))
        self._audit(
            "Kelola pengguna",
            "Akses",
            u.login,
            "teknis",
            before,
            {"nama": u.name, "peran": r, "aktif": u.active},
        )
        return u.id

    def _op_logs(self, p):
        self._allow(AUDIT)
        dom = []
        for key, op, f in [
            ("q", "ilike", "reference"),
            ("module", "=", "module"),
            ("actor", "ilike", "actor_id.name"),
            ("since", ">=", "create_date"),
            ("until", "<=", "create_date"),
        ]:
            if p.get(key):
                dom.append((f, op, p[key] + (" 23:59:59" if key == "until" else "")))
        return self.env["rbl.audit"].search_read(
            dom,
            [
                "create_date",
                "actor_id",
                "action",
                "module",
                "reference",
                "before",
                "after",
            ],
            limit=250,
        )
