# Bagian 3 · rbl_cycle

Salin folder ini ke `custom_addons/rbl_cycle` pada fork tim. Dependensi langsung: `rbl_orders`. Untuk demonstrasi seluruh alur gunakan paket integrasi.

| FR | UC | Tugas |
|---|---|---|
| FR-06 | UC-04 | Kepala Toko, supervisor terkait atau SC Pelayanan mengisi alasan dan mengonfirmasi pembatalan. Pesanan terminal tidak dapat dibatalkan. |
| FR-07 | UC-05 | Cari nomor dan pelanggan, saring tanggal, kanal, prioritas, status, PIC atau bagian. Daftar dan detail mengikuti cakupan akses. |
| FR-08 | UC-06 | Validasi transisi serta bagian dan penugasan. Kendala memicu notifikasi supervisor. Pelayanan mencatat penyerahan menjadi Selesai. |
| FR-09 | UC-06 | Supervisor memilih bagian, PIC yang sesuai, prioritas, dan jadwal. Sistem menyimpan dan mengirim notifikasi tugas. |

Model dan aturan bisnis berada di `models/domain.py`. Aturan akses berada di `security/`. Layar interaktif berada di `static/src/`. Pengujian yang dimiliki bagian ini ada di `tests/test_fr.py`.

Perintah dari akar repositori (gunakan basis data uji terpisah):

```bash
docker compose run --rm -T web odoo -d rbl_test_3 -i rbl_cycle --without-demo=all --test-tags /rbl_cycle --test-enable --stop-after-init
```
