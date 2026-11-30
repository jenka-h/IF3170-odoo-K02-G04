# -*- coding: utf-8 -*-
{
    "name": "SIP3T RBL - Pengelolaan & Siklus Pesanan",
    "summary": "Modul Siklus Pesanan Rumah Bolen Lilit (FR-06, FR-07, FR-08, FR-09)",
    "description": """
        Modul Sistem Informasi Pengelolaan dan Pemantauan Pesanan Terintegrasi
        Rumah Bolen Lilit (SIP3T-RBL) - Bagian 3: Siklus Pesanan.
        
        Mencakup:
        - FR-06: Pembatalan Pesanan dengan Alasan (Wizard)
        - FR-07: Daftar & Pencarian Pesanan (Tree & Search View)
        - FR-08: Perubahan Status Pesanan & Alur Kerja (Statusbar & Kanban Pemenuhan)
        - FR-09: Penetapan Penanggung Jawab (PIC) Pesanan
    """,
    "version": "17.0.1.0.0",
    "category": "Sales",
    "author": "Kelompok 04 - K02 (IF3141)",
    "license": "LGPL-3",
    "depends": ["base", "mail", "product"],
    "application": True,
    "data": [
        "security/security.xml",
        "security/ir.model.access.csv",
        "data/sequence_data.xml",
        "wizard/pesanan_cancel_wizard_views.xml",
        "views/pesanan_views.xml",
        "views/produksi_views.xml",
        "views/menus.xml",
    ],
    "demo": [
        "demo/demo_data.xml",
    ],
    "installable": True,
    "auto_install": False,
}
