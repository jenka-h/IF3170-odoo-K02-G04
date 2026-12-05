# SIP3T-RBL

**Sistem Informasi Pengelolaan dan Pemantauan Pesanan Terintegrasi**  
**Perusahaan mitra** Rumah Bolen Lilit Trunojoyo  
**Tim** Kelompok G04, Kelas K02  
**Mata kuliah** IF3141 Sistem Informasi

| Nama anggota | NIM |
| --- | --- |
| Geraldo Artemius | 13524005 |
| Agatha Tatianingseto | 13524008 |
| Raymond Jonathan Dwi Putra J. | 13524059 |
| Jennifer Khang | 13524110 |
| Safira Berlianti | 13524128 |

## Deskripsi sistem

SIP3T-RBL membantu Rumah Bolen Lilit Trunojoyo memusatkan pencatatan pesanan dari gerai, WhatsApp, dan GoFood. Petugas pelayanan memilih kanal asal dan mencatat produk, jumlah, jadwal pengambilan, dan pembayaran. Nomor pesanan yang sama digunakan sepanjang proses, mulai dari pencatatan hingga penyerahan. Bagian produksi dapat melihat pesanan sesuai hak akses, menerima penugasan, dan memperbarui status pengerjaan.

Sistem menyediakan pengingat tenggat, eskalasi pesanan bermasalah, dan perbandingan beban pesanan dengan kapasitas produksi. Kepala Toko dan supervisor dapat memakai dasbor serta laporan sesuai hak aksesnya. Riwayat aktivitas membantu pengguna yang berwenang menelusuri perubahan. Admin Operasional mengelola produk, kategori, kanal, serta data persediaan yang dicatat secara manual.

## Modul kustom Odoo

Kelompok G04 mengembangkan lima *custom add-ons from scratch* di direktori `custom_addons/`. Setup memasang `rbl_monitor` dan Odoo memasang empat modul SIP3T-RBL lainnya melalui rantai dependensi.

| Modul | Cakupan implementasi |
| --- | --- |
| [`rbl_access`](custom_addons/rbl_access/) | Autentikasi, pengelolaan pengguna dan hak akses, profil, serta riwayat aktivitas |
| [`rbl_orders`](custom_addons/rbl_orders/) | Data induk, produk dan persediaan, pencatatan dan perubahan pesanan, serta pembayaran |
| [`rbl_cycle`](custom_addons/rbl_cycle/) | Pembatalan, pencarian dan detail, pembaruan status, serta penugasan penanggung jawab pesanan |
| [`rbl_capacity`](custom_addons/rbl_capacity/) | Kapasitas produksi, perbandingan beban dengan kapasitas, serta eskalasi pesanan bermasalah |
| [`rbl_monitor`](custom_addons/rbl_monitor/) | Pengingat tenggat, dasbor, rekap pesanan, serta ekspor PDF dan Excel |

## Cara menjalankan sistem

Gunakan Docker dengan Docker Compose V2. Jalankan Docker Desktop atau Docker Engine terlebih dahulu, lalu buka terminal di direktori utama repositori yang berisi `docker-compose.yml`. Untuk setup dengan Bash, siapkan OpenSSL agar skrip dapat membuat kata sandi basis data lokal saat `.env` belum tersedia. Docker Compose menjalankan Odoo 17 dan PostgreSQL 16.

### 1. Pasang modul dan siapkan data demo

Pada **macOS, Linux, atau WSL**, jalankan:

```bash
bash scripts/setup_rbl.sh --demo
```

Pada **Windows PowerShell**, jalankan:

```powershell
.\scripts\setup_rbl.ps1 -Demo
```

Skrip membuat `.env` dari `.env.example` jika diperlukan, menjalankan PostgreSQL, memasang modul, membuat akun serta data contoh, lalu menjalankan layanan web Odoo. Setelah muncul pesan **Data demo SIP3T-RBL siap**, pastikan perintah selesai. Untuk melihat status kedua layanan dari direktori proyek, jalankan `docker compose ps`.

### 2. Buka halaman masuk

Buka [halaman masuk SIP3T-RBL](http://localhost:8069/web/login?db=odoo_app). Jika nilai `ODOO_PORT` atau `ODOO_DB_NAME` diubah pada `.env`, sesuaikan port atau parameter `db` di alamat tersebut. Hasil yang diharapkan adalah halaman SIP3T-RBL dengan kolom nama pengguna atau email dan kata sandi.

![Halaman masuk SIP3T-RBL](images/halaman_masuk.png)

### 3. Masuk dan periksa dasbor

Masukkan nama pengguna `demo.sb` dan kata sandi demo **`DemoRBL-17-lokal`**, lalu klik **Masuk**. Akun Supervisor Bakery akan diarahkan ke dasbor operasional. Dasbor menampilkan ringkasan status pesanan dan beban kapasitas sesuai cakupan akses. Angka dan jadwal dapat berbeda karena data demo dibentuk relatif terhadap waktu penyiapan.

![Dasbor SIP3T-RBL untuk Supervisor Bakery](images/halaman_dashboard.png)

### 4. Coba akses sebagai SC Pelayanan

Pilih **Keluar**, lalu masuk sebagai `demo.cp` dengan kata sandi demo yang sama. Dari **Daftar Pesanan**, klik **+ Buat Pesanan Baru**. Formulir akan menampilkan kolom informasi pesanan, jadwal pengambilan, dan rincian produk untuk pencatatan pesanan baru.

![Formulir Buat Pesanan Baru pada akun SC Pelayanan](images/formulir_pesanan.png)

Setelah setup pertama, gunakan `docker compose up -d` untuk menjalankan sistem kembali. Untuk menghentikan layanan dan mempertahankan data lokal, gunakan `docker compose down`.

## Kredensial demo per peran

Kata sandi bawaan seluruh akun di bawah adalah **`DemoRBL-17-lokal`** saat akun dibuat oleh skrip demo. Jika `RBL_DEMO_PASSWORD` ditetapkan sebelum akun dibuat, gunakan nilai tersebut. Skrip mempertahankan kata sandi akun yang sudah ada.

| Peran | Nama pengguna | Contoh yang dapat dicoba |
| --- | --- | --- |
| Kepala Toko | `demo.head` | Dasbor, laporan, dan riwayat aktivitas operasional |
| Supervisor Pelayanan | `demo.sp` | Pencatatan dan pemantauan pesanan serta penugasan penanggung jawab |
| Supervisor Bakery | `demo.sb` | Kapasitas dan pemenuhan pesanan bagian Bakery |
| Supervisor Kitchen | `demo.sk` | Kapasitas dan pemenuhan pesanan bagian Kitchen |
| SC Pelayanan | `demo.cp` | Membuat dan mengubah pesanan serta mencatat pembayaran |
| SC Bakery | `demo.cb` | Melihat dan memperbarui pesanan yang ditugaskan di bagian Bakery |
| SC Kitchen | `demo.ck` | Melihat dan memperbarui pesanan yang ditugaskan di bagian Kitchen |
| Admin Operasional | `demo.admin` | Mengelola produk, kategori, persediaan, kanal, dan status acuan |
| Pengelola Teknis Sistem | `demo.tech` | Mengelola pengguna dan hak akses serta melihat riwayat aktivitas teknis |

Akun dan transaksi demo menggunakan data contoh untuk penilaian lokal. Simpan konfigurasi `.env` dan cadangan basis data di lingkungan lokal.

## Kesimpulan dan saran

SIP3T-RBL menghubungkan pencatatan, pemenuhan, dan pemantauan pesanan melalui satu nomor pesanan. Sebelum digunakan dalam kegiatan operasional, tim menyarankan uji coba bersama petugas pelayanan dan supervisor produksi untuk memvalidasi alur kerja, batas waktu pengingat, dan satuan kapasitas yang digunakan setiap bagian.
