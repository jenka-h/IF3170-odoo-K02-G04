from datetime import datetime, timedelta
from math import isfinite
from odoo import api, fields, models
from odoo.exceptions import ValidationError, AccessError
from odoo.addons.rbl_access.models.domain import OPS, PART

SECTIONS = [("bakery", "Bakery"), ("kitchen", "Kitchen")]
CHANNEL = [("store", "Gerai"), ("wa", "WhatsApp"), ("go", "GoFood")]
STATE = [
    ("new", "Pesanan Baru"),
    ("confirmed", "Dikonfirmasi"),
    ("production", "Dalam Produksi"),
    ("ready", "Siap Diserahkan"),
    ("done", "Selesai"),
    ("cancel", "Dibatalkan"),
]
PRIORITY = [("normal", "Normal"), ("high", "Tinggi")]


def ensure(ok, msg):
    if not ok:
        raise ValidationError(msg)


def num(x):
    v = float(x)
    ensure(isfinite(v) and v >= 0, "Nilai harus berupa angka positif atau nol.")
    return v


def dt(x):
    if not x:
        return False
    # From datetime-local, interpreted throughout the app as Asia/Jakarta.
    return datetime.fromisoformat(x[:19]) - timedelta(hours=7)


def local(x):
    return (x + timedelta(hours=7)).strftime("%Y-%m-%dT%H:%M") if x else ""


class Category(models.Model):
    _name = "rbl.category"
    _description = "Kategori produk"
    name = fields.Char(required=True)
    active = fields.Boolean(default=True)
    _sql_constraints = [("unique_name", "unique(name)", "Kategori sudah ada.")]


class Product(models.Model):
    _name = "rbl.product"
    _description = "Produk dan persediaan manual"
    name = fields.Char(required=True)
    code = fields.Char(required=True, index=True)
    category_id = fields.Many2one("rbl.category", required=True, ondelete="restrict")
    section = fields.Selection(SECTIONS, required=True)
    unit = fields.Char(required=True, default="pcs")
    price = fields.Float(required=True)
    stock = fields.Float(default=0)
    minimum = fields.Float(default=0)
    active = fields.Boolean(default=True)
    _sql_constraints = [("code_unique", "unique(code)", "Kode produk sudah digunakan.")]


class Customer(models.Model):
    _name = "rbl.customer"
    _description = "Pelanggan pesanan"
    name = fields.Char(required=True)
    phone = fields.Char()
    order_ids = fields.One2many("rbl.pesanan", "customer_id")


class Order(models.Model):
    _name = "rbl.pesanan"
    _description = "Pesanan pelanggan"
    _order = "pickup asc,id desc"
    name = fields.Char(required=True, index=True)
    customer_id = fields.Many2one("rbl.customer")
    channel = fields.Char(required=True, index=True)
    kind = fields.Selection(
        [("regular", "Reguler"), ("big", "Big Order")], default="regular"
    )
    section = fields.Selection(SECTIONS, required=True, index=True)
    ordered = fields.Datetime(required=True, default=fields.Datetime.now)
    pickup = fields.Datetime(required=True, index=True)
    scheduled = fields.Datetime()
    priority = fields.Selection(PRIORITY, default="normal")
    state = fields.Selection(STATE, default="new", required=True, index=True)
    note = fields.Text()
    cancel_reason = fields.Text()
    pic_id = fields.Many2one("res.users")
    finished = fields.Datetime()
    line_ids = fields.One2many("rbl.line", "order_id")
    payment_ids = fields.One2many("rbl.payment", "order_id")
    total = fields.Float(compute="_total", store=True)
    _sql_constraints = [("number_unique", "unique(name)", "Nomor pesanan harus unik.")]

    @api.depends("line_ids.qty", "line_ids.price")
    def _total(self):
        for o in self:
            o.total = sum(l.qty * l.price for l in o.line_ids)


class Line(models.Model):
    _name = "rbl.line"
    _description = "Rincian pesanan"
    order_id = fields.Many2one(
        "rbl.pesanan", required=True, ondelete="cascade", index=True
    )
    product_id = fields.Many2one("rbl.product", required=True, ondelete="restrict")
    price = fields.Float(required=True)
    unit = fields.Char(required=True)
    qty = fields.Float(required=True)


class Payment(models.Model):
    _name = "rbl.payment"
    _description = "Riwayat pembayaran"
    order_id = fields.Many2one(
        "rbl.pesanan", required=True, ondelete="cascade", index=True
    )
    amount = fields.Float(required=True)
    method = fields.Selection(
        [("cash", "Tunai"), ("transfer", "Transfer"), ("qris", "QRIS")], required=True
    )
    ref = fields.Char()
    received_by = fields.Many2one("res.users", required=True)


class OrdersService(models.AbstractModel):
    _inherit = "rbl.service"

    def _op_catalog(self, p):
        self._allow(OPS)
        ps = (
            self.env["rbl.product"]
            .with_context(active_test=False)
            .search_read(
                [],
                [
                    "name",
                    "code",
                    "category_id",
                    "section",
                    "unit",
                    "price",
                    "stock",
                    "minimum",
                    "active",
                ],
                order="code",
            )
        )
        cats = (
            self.env["rbl.category"]
            .with_context(active_test=False)
            .search_read([], ["name", "active"], order="name")
        )
        return dict(products=ps, categories=cats)

    def _op_category(self, p):
        self._allow({"admin"})
        name = p.get("name", "").strip()
        ensure(name, "Nama kategori wajib diisi.")
        c = self.env["rbl.category"].sudo()
        vals = dict(name=name, active=bool(p.get("active", True)))
        old = None
        if p.get("id"):
            c = self._record("rbl.category", p["id"]).sudo()
            old = c.read(["name", "active"])[0]
            c.write(vals)
        else:
            c = c.create(vals)
        self._audit("Kelola kategori", "Produk", name, "operasional", old, vals)
        return c.id

    def _op_product(self, p):
        self._allow({"admin"})
        vals = {
            k: p[k]
            for k in ("name", "code", "section", "unit", "category_id", "active")
            if k in p
        }
        for k in ["price", "minimum", "stock"]:
            vals[k] = num(p[k])
        ensure(
            all(str(vals.get(k, "")).strip() for k in ["name", "code", "unit"]),
            "Nama, kode, dan satuan wajib diisi.",
        )
        cat = self._record("rbl.category", vals["category_id"])
        ensure(cat.active, "Kategori nonaktif.")
        vals["category_id"] = cat.id
        prod = self.env["rbl.product"].sudo()
        old = None
        if p.get("id"):
            prod = self._record("rbl.product", p["id"]).sudo()
            old = prod.read(list(vals))[0]
            prod.write(vals)
        else:
            prod = prod.create(vals)
        self._audit(
            "Kelola produk dan stok",
            "Produk",
            prod.code,
            prod.section,
            old,
            dict(vals, catatan=p.get("reason", "")),
        )
        return prod.id

    def _op_order_save(self, p):
        self._allow({"sp", "cp"})
        order = self._record("rbl.pesanan", p["id"]) if p.get("id") else False
        pickup = dt(p["pickup"])
        ordered = dt(p["ordered"])
        ensure(
            ordered and pickup and pickup >= ordered,
            "Jadwal pengambilan tidak boleh mendahului pemesanan.",
        )
        ensure(p.get("lines"), "Pilih sedikitnya satu produk.")
        ensure(p["section"] in dict(SECTIONS), "Bagian tidak valid.")
        cmds = []
        for l in p["lines"]:
            pr = self._record("rbl.product", l["product_id"])
            q = num(l["qty"])
            ensure(
                pr.active and pr.category_id.active and q > 0,
                "Produk harus aktif dan jumlah harus lebih dari nol.",
            )
            prev = (
                order.line_ids.filtered(lambda x: x.product_id == pr)[:1]
                if order
                else False
            )
            cmds.append(
                (
                    0,
                    0,
                    dict(
                        product_id=pr.id,
                        qty=q,
                        price=prev.price if prev else pr.price,
                        unit=prev.unit if prev else pr.unit,
                    ),
                )
            )
        vals = dict(
            channel=p["channel"],
            priority=p.get("priority", "normal"),
            kind=p.get("kind", "regular"),
            note=p.get("note", ""),
            ordered=ordered,
            pickup=pickup,
            section=p["section"],
        )
        if not order or p["channel"] != order.channel:
            self._check_ref("channel", p["channel"])
        if not order:
            self._check_ref("state", "new")
        if order:
            ensure(order.state not in ("done", "cancel"), "Pesanan sudah ditutup.")
            ensure(
                not order.pic_id or order.section == vals["section"],
                "Ubah bagian melalui penugasan supervisor.",
            )
            ensure(
                pickup == order.pickup or p.get("confirmed") is True,
                "Perubahan jadwal pengambilan perlu dikonfirmasi.",
            )
            before = self._order_detail(order)
            vals["line_ids"] = [(5, 0, 0)] + cmds
        else:
            before = None
            vals.update(
                name=self.env["ir.sequence"].sudo().next_by_code("rbl.pesanan"),
                line_ids=cmds,
            )
        nm = (p.get("customer") or "").strip()
        phone = (p.get("phone") or "").strip()
        cs = self.env["rbl.customer"].sudo()
        vals["customer_id"] = (
            (
                cs.search([("name", "=", nm), ("phone", "=", phone or False)], limit=1)
                or cs.create({"name": nm, "phone": phone})
            ).id
            if nm
            else False
        )
        if order:
            order.sudo().write(vals)
        else:
            order = self.env["rbl.pesanan"].sudo().create(vals)
        self._audit(
            "Ubah pesanan" if before else "Catat pesanan",
            "Pesanan",
            order.name,
            order.section,
            before,
            self._order_detail(order),
        )
        return order.id

    def _order_detail(self, o):
        v = self._summary(o)
        v.update(
            phone=o.customer_id.phone or "",
            note=o.note or "",
            cancel_reason=o.cancel_reason or "",
            scheduled=local(o.scheduled),
            lines=[
                dict(
                    product_id=l.product_id.id,
                    name=l.product_id.name,
                    qty=l.qty,
                    price=l.price,
                    unit=l.unit,
                )
                for l in o.line_ids
            ],
            payments=[
                dict(
                    amount=x.amount,
                    method=x.method,
                    ref=x.ref or "",
                    by=x.received_by.name,
                    date=local(x.create_date),
                )
                for x in o.payment_ids
            ],
        )
        return v

    def _summary(self, o):
        return dict(
            id=o.id,
            name=o.name,
            customer=o.customer_id.name or "",
            channel=o.channel,
            kind=o.kind,
            priority=o.priority,
            section=o.section,
            ordered=local(o.ordered),
            pickup=local(o.pickup),
            state=o.state,
            total=o.total,
            pic=o.pic_id.name or "",
            pic_id=o.pic_id.id,
            finished=local(o.finished),
        )

    def _op_order(self, p):
        self._allow(OPS)
        o = self._record("rbl.pesanan", p["id"])
        v = self._order_detail(o)
        v["history"] = (
            self.env["rbl.audit"]
            .sudo()
            .search_read(
                [
                    ("reference", "=", o.name),
                    (
                        "module",
                        "in",
                        ["Pesanan", "Pemenuhan", "Eskalasi", "Pembayaran"],
                    ),
                ],
                ["actor_id", "action", "create_date", "before", "after"],
                limit=40,
            )
        )
        return v

    def _domain(self, p):
        dom = []
        for k in ("channel", "section", "state", "priority", "kind", "pic_id"):
            if p.get(k):
                dom.append((k, "=", int(p[k]) if k == "pic_id" else p[k]))
        if p.get("q"):
            dom += [
                "|",
                ("name", "ilike", p["q"]),
                ("customer_id.name", "ilike", p["q"]),
            ]
        for key, op in [("since", ">="), ("until", "<")]:
            if p.get(key):
                dom.append(
                    ("ordered", op, dt(p[key]) + timedelta(days=int(key == "until")))
                )
        return dom

    def _op_orders(self, p):
        self._allow(OPS)
        model = self.env["rbl.pesanan"]
        d = self._domain(p)
        page = max(0, int(p.get("page", 0)))
        return dict(
            rows=[
                self._summary(o) for o in model.search(d, offset=page * 50, limit=50)
            ],
            count=model.search_count(d),
        )

    def _op_payment(self, p):
        self._allow({"cp", "sp"})
        o = self._record("rbl.pesanan", p["id"])
        self.env.cr.execute(
            "SELECT id FROM rbl_pesanan WHERE id=%s FOR UPDATE", (o.id,)
        )
        amount = num(p["amount"])
        ensure(
            o.state != "cancel"
            and 0 < amount <= o.total - sum(o.payment_ids.mapped("amount")),
            "Jumlah pembayaran tidak sesuai sisa tagihan.",
        )
        self.env["rbl.payment"].sudo().create(
            dict(
                order_id=o.id,
                amount=amount,
                method=p["method"],
                ref=p.get("ref"),
                received_by=self.env.uid,
            )
        )
        self._audit(
            "Catat pembayaran",
            "Pembayaran",
            o.name,
            o.section,
            None,
            dict(jumlah=amount, metode=p["method"]),
        )
        return True

    def _op_stock_history(self, p):
        self._allow(OPS)
        prod = self._record("rbl.product", p["id"])
        return (
            self.env["rbl.audit"]
            .sudo()
            .search_read(
                [("module", "=", "Produk"), ("reference", "=", prod.code)],
                ["actor_id", "create_date", "action", "before", "after"],
                limit=40,
            )
        )


class ProductionArea(models.Model):
    _name = "rbl.area"
    _description = "Bagian produksi Rumah Bolen Lilit"
    code = fields.Selection(SECTIONS, required=True)
    name = fields.Char(required=True)
    active = fields.Boolean(default=True)
    _sql_constraints = [("area_unique", "unique(code)", "Bagian sudah terdaftar.")]


class Reference(models.Model):
    _name = "rbl.reference"
    _description = "Data acuan kanal dan status"
    family = fields.Selection(
        [("channel", "Kanal pesanan"), ("state", "Status pesanan")], required=True
    )
    code = fields.Char(required=True)
    name = fields.Char(required=True)
    active = fields.Boolean(default=True)
    _sql_constraints = [
        ("ref_unique", "unique(family,code)", "Kode acuan sudah digunakan.")
    ]


class References(models.AbstractModel):
    _inherit = "rbl.service"

    def _op_refs(self, p):
        self._allow(OPS)
        return (
            self.env["rbl.reference"]
            .with_context(active_test=False)
            .search_read([], ["family", "code", "name", "active"], order="id")
        )

    def _op_ref_save(self, p):
        import re

        self._allow({"admin"})
        name = p.get("name", "").strip()
        family = p["family"]
        code = p["code"]
        ensure(
            name and re.fullmatch("[a-z][a-z0-9_]{0,30}", code),
            "Nama dan kode acuan tidak sesuai.",
        )
        ensure(family in ("channel", "state"), "Jenis acuan tidak dikenal.")
        model = self.env["rbl.reference"].sudo().with_context(active_test=False)
        ref = model.search([("family", "=", family), ("code", "=", code)], limit=1)
        ensure(
            family != "state" or ref,
            "Tahap baru memerlukan transisi pemenuhan yang ditetapkan.",
        )
        vals = dict(name=name, active=p.get("active") is True)
        old = ref.read(["name", "active"])[0] if ref else None
        if ref:
            ref.write(vals)
        else:
            ref = model.create(dict(vals, family=family, code=code))
        self._audit("Kelola data acuan", "Data Induk", code, "operasional", old, vals)
        return ref.id

    def _check_ref(self, family, code):
        ensure(
            self.env["rbl.reference"]
            .sudo()
            .search_count([("family", "=", family), ("code", "=", code)]),
            "Kanal atau status tidak aktif.",
        )
