# Bagian 1 · rbl_access

Salin folder ini ke `custom_addons/rbl_access` pada fork tim. Dependensi langsung: `web`. Untuk demonstrasi seluruh alur gunakan paket integrasi.

| FR | UC | Tugas |
|---|---|---|
| FR-01 | UC-01 | Periksa status akun, buka sesi, reset hitung gagal. Lima kegagalan berturut-turut mengunci akun selama 15 menit. Sesi yang tidak aktif juga berakhir setelah 15 menit. |
| FR-02 | UC-02 | Pengelola Teknis mencatat akun, mengonfirmasi penetapan peran yang disetujui, dan mengonfirmasi penonaktifan. |
| FR-15 | UC-11 | Catat pengguna, waktu, modul, nomor objek, keadaan sebelum/sesudah. Supervisor hanya melihat audit dalam cakupan. |

Model dan aturan bisnis berada di `models/domain.py`. Aturan akses berada di `security/`. Layar interaktif berada di `static/src/`. Pengujian yang dimiliki bagian ini ada di `tests/test_fr.py`.

Perintah dari akar repositori (gunakan basis data uji terpisah):

```bash
docker compose run --rm -T web odoo -d rbl_test_1 -i rbl_access --without-demo=all --test-tags /rbl_access --test-enable --stop-after-init
```
