import json, time
from psycopg2 import IntegrityError
from odoo import http
from odoo.http import request
from odoo.exceptions import AccessDenied, AccessError, UserError
from odoo.addons.web.controllers.home import Home


class Login(Home):
    def _login_redirect(self, uid, redirect=None):
        if request.session.uid and request.env["res.users"].sudo().browse(uid).rbl_role:
            request.session["rbl_touch"] = time.time()
            redirect = redirect or "/rbl"
        return super()._login_redirect(uid, redirect)


class App(http.Controller):
    @http.route("/rbl", type="http", auth="user", methods=["GET"])
    def app(self, **kw):
        svc = request.env["rbl.service"]
        b = svc._op_boot({})
        request.session["rbl_touch"] = time.time()
        return request.render(
            "rbl_access.app",
            {"mods": b["modules"]},
            headers=[("Cache-Control", "no-store")],
        )

    @http.route("/rbl/api/<op>", type="http", auth="user", methods=["POST"], csrf=True)
    def call(self, op, payload="{}", **kw):
        svc = request.env["rbl.service"]
        handler = getattr(svc, "_op_" + op, None) if op.isidentifier() else None
        if not handler and op != "touch":
            return request.not_found()
        request.session["rbl_touch"] = time.time()
        try:
            with request.env.cr.savepoint():
                svc._role()
                p = json.loads(payload)
                if not isinstance(p, dict):
                    raise ValueError()
                v = handler(p) if handler else True
        except (AccessDenied, AccessError):
            return request.make_json_response(
                {"error": "Akses ditolak untuk akun atau bagian ini."}, status=403
            )
        except (UserError, ValueError, TypeError, KeyError, IntegrityError) as ex:
            msg = (
                str(ex)
                if isinstance(ex, UserError)
                else "Data tidak lengkap, tidak sesuai, atau sudah tercatat."
            )
            return request.make_json_response({"error": msg}, status=400)
        return request.make_json_response(
            {"result": v}, headers=[("Cache-Control", "no-store")]
        )


class BrandedLogin(Login):
    @http.route()
    def web_login(self, redirect=None, **kw):
        result = super().web_login(redirect=redirect, **kw)
        if getattr(result, "template", None) == "web.login":
            result.template = "rbl_access.login"
        return result
