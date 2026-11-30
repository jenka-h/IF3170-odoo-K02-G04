# -*- coding: utf-8 -*-
from odoo import models, fields


class RblProduksi(models.Model):
    """
    Kelas yang merepresentasikan bagian produksi Rumah Bolen Lilit (D-09).
    Contoh: Bagian Bakery, Bagian Kitchen.
    """
    _name = "rbl.produksi"
    _description = "Bagian Produksi"

    nama_bagian = fields.Char(string="Nama Bagian", required=True)
    status_aktif = fields.Boolean(string="Aktif", default=True)

    _sql_constraints = [
        ("nama_bagian_uniq", "unique(nama_bagian)", "Nama bagian produksi harus unik!")
    ]
