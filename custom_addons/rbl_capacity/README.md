# Bagian 4 · rbl_capacity

Modul ini dimuat di portal SIP3T-RBL melalui dependensi `rbl_cycle`. Dari akar repositori, jalankan salah satu perintah berikut untuk memasang modul dan memuat data demo lokal.

```text
./scripts/setup_rbl.sh --demo
powershell -ExecutionPolicy Bypass -File scripts/setup_rbl.ps1 -Demo
```

Buka http://localhost:8069/web/login. Masuk sebagai `demo.sb` untuk Bakery atau `demo.sk` untuk Kitchen dengan kata sandi demo lokal `DemoRBL-17-lokal` (kecuali `RBL_DEMO_PASSWORD` sudah diatur saat setup).

- **Operasional → Kapasitas Produksi** menampilkan kapasitas harian, beban aktif, sisa, dan kelebihan per satuan. Tombol **Atur Kapasitas** tersedia bagi supervisor produksi.
- **Pesanan → Pesanan Bermasalah** menampilkan kendala dan eskalasi menurut cakupan akses. Pilih **Buka** untuk melihat detail, mengirim eskalasi manual, atau mencatat tindak lanjut.

- **FR-10 / UC-07**. Supervisor Bakery dan Kitchen menetapkan kapasitas per bagian, produk, tanggal, dan satuan. Perubahan jumlah yang tersimpan memerlukan konfirmasi.
- **FR-11 / UC-08**. Sistem membandingkan jumlah dari pesanan aktif dengan kapasitas tervalidasi pada periode dan satuan yang sama.
- **FR-13 / UC-09**. Sistem menyimpan alasan, penerima, status, dan tindak lanjut eskalasi otomatis atau manual, dengan status pemenuhan pesanan tetap berlaku.

Model dan aturan bisnis berada di `models/domain.py`. Aturan akses berada di `security/`. Layar interaktif berada di `static/src/`. Pengujian yang dimiliki bagian ini ada di `tests/test_fr.py`.

Odoo memeriksa pesanan aktif setiap lima menit untuk mencari keterlambatan, pesanan yang mendekati tenggat tanpa PIC, dan kelebihan kapasitas tervalidasi. Saat penjadwal `rbl_monitor` aktif, pemeriksaan dilakukan oleh penjadwal tersebut.

Perintah dari akar repositori (gunakan basis data uji terpisah):

```bash
docker compose run --rm -T web odoo -d rbl_test_4 -i rbl_capacity --without-demo=all --test-tags /rbl_capacity --test-enable --stop-after-init
```
