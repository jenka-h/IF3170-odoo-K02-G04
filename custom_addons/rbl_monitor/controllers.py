import io
import xlsxwriter
from odoo import http
from odoo.http import request, content_disposition
from odoo.addons.rbl_orders.models.domain import STATE, CHANNEL


class Exports(http.Controller):
    @http.route("/rbl/export/<fmt>", auth="user", type="http", methods=["GET"])
    def export(self, fmt, **filters):
        if fmt not in ("pdf", "xlsx"):
            return request.not_found()
        svc = request.env["rbl.service"]
        data = svc._op_report(filters)
        titles = [
            "Nomor",
            "Pelanggan",
            "Pemesanan (WIB)",
            "Pengambilan (WIB)",
            "Status",
            "Kanal",
            "Bagian",
            "PIC",
            "Terlambat",
            "Total (Rp)",
        ]
        refs = svc._op_refs({})
        channel_names = {r["code"]: r["name"] for r in refs if r["family"] == "channel"}
        state_names = {r["code"]: r["name"] for r in refs if r["family"] == "state"}
        rows = [
            [
                o["name"],
                o["customer"],
                o["ordered"].replace("T", " "),
                o["pickup"].replace("T", " "),
                state_names.get(o["state"], o["state"]),
                channel_names.get(o["channel"], o["channel"]),
                o["section"].title(),
                o["pic"],
                "Ya" if o["late"] else "Tidak",
                o["total"],
            ]
            for o in data["rows"]
        ]
        if fmt == "xlsx":
            out = io.BytesIO()
            with xlsxwriter.Workbook(
                out,
                {
                    "in_memory": True,
                    "strings_to_formulas": False,
                    "strings_to_urls": False,
                },
            ) as wb:
                sh = wb.add_worksheet("Rekap pesanan")
                head = wb.add_format(
                    {"bold": True, "bg_color": "#6357c9", "font_color": "#ffffff"}
                )
                sh.write_row(0, 0, titles, head)
                for i, row in enumerate(rows, 1):
                    sh.write_row(i, 0, row)
                sh.set_column(0, 9, 22)
                sh.freeze_panes(1, 0)
                sh.autofilter(0, 0, len(rows), 9)
                s = wb.add_worksheet("Ringkasan")
                for i, k in enumerate(["count", "total", "done", "cancel", "late"]):
                    s.write_row(
                        i,
                        0,
                        [
                            [
                                "Jumlah",
                                "Nilai (Rp)",
                                "Selesai",
                                "Dibatalkan",
                                "Terlambat",
                            ][i],
                            data[k],
                        ],
                    )
            payload = out.getvalue()
            mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        else:
            markup = request.env["ir.ui.view"]._render_template(
                "rbl_monitor.rekap",
                dict(cols=titles, rows=rows, summary=data, filters=filters),
            )
            report = request.env["ir.actions.report"].sudo()
            if report.get_wkhtmltopdf_state() in ("ok", "upgrade", "workers"):
                payload = report._run_wkhtmltopdf([str(markup)], landscape=True)
            else:
                from reportlab.lib import colors
                from reportlab.lib.pagesizes import A4, landscape
                from reportlab.platypus import (
                    SimpleDocTemplate,
                    Table,
                    TableStyle,
                    Paragraph,
                    Spacer,
                )
                from reportlab.lib.styles import getSampleStyleSheet
                from xml.sax.saxutils import escape

                out = io.BytesIO()
                sty = getSampleStyleSheet()
                sty["BodyText"].fontSize = 7
                table = Table(
                    [
                        [Paragraph(escape(str(v)), sty["BodyText"]) for v in line]
                        for line in [titles] + rows
                    ],
                    colWidths=[83, 90, 75, 75, 77, 55, 53, 67, 45, 70],
                    repeatRows=1,
                )
                table.setStyle(
                    TableStyle(
                        [
                            ("BACKGROUND", (0, 0), (-1, 0), colors.lavender),
                            ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ]
                    )
                )
                SimpleDocTemplate(
                    out, pagesize=landscape(A4), leftMargin=22, rightMargin=22
                ).build(
                    [
                        Paragraph("SIP3T-RBL | Rekap pesanan", sty["Title"]),
                        Paragraph(
                            "Jumlah: %s | Total Rp %s" % (data["count"], data["total"]),
                            sty["BodyText"],
                        ),
                        Spacer(1, 12),
                        table,
                    ]
                )
                payload = out.getvalue()
            mime = "application/pdf"
        svc._audit(
            "Unduh rekap " + fmt.upper(),
            "Laporan",
            "Rekap",
            svc._op_boot({})["section"] or "pelayanan",
            None,
            filters,
        )
        return request.make_response(
            payload,
            [
                ("Content-Type", mime),
                ("Content-Disposition", content_disposition("Rekap-SIP3T-RBL." + fmt)),
                ("Cache-Control", "no-store"),
            ],
        )
