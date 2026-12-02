# Bagian 5 · rbl_monitor

Salin folder ini ke `custom_addons/rbl_monitor` pada fork tim. Dependensi langsung: `rbl_capacity`. Untuk demonstrasi seluruh alur gunakan paket integrasi.

| FR | UC | Tugas |
|---|---|---|
| FR-12 | UC-09 | Cron memeriksa pesanan aktif dan mengirim pengingat kepada PIC. Jika belum ditugaskan, supervisor bagian menerima pengingat. |
| FR-14 | UC-10 | Tampilkan jumlah pesanan aktif, selesai, mendekati tenggat, terlambat, beban, dan kapasitas sesuai cakupan. |
| FR-16 | UC-11 | Saring rentang tanggal pemesanan, kanal, status dan bagian. Unduh PDF dan XLSX berisi data yang sama dengan hasil filter. |

Model dan aturan bisnis berada di `models/domain.py`. Aturan akses berada di `security/`. Layar interaktif berada di `static/src/`. Pengujian yang dimiliki bagian ini ada di `tests/test_fr.py`.

Perintah dari akar repositori (gunakan basis data uji terpisah):

```bash
docker compose run --rm -T web odoo -d rbl_test_5 -i rbl_monitor --without-demo=all --test-tags /rbl_monitor --test-enable --stop-after-init
```
