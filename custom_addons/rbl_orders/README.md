# Bagian 2 · rbl_orders

| FR | UC | Tugas |
|---|---|---|
| FR-03 | UC-03 | Admin Operasional mengelola produk, kategori, kanal, nama/status aktif tahap baku, harga dan stok manual. |
| FR-04 | UC-04 | SC/Supervisor Pelayanan mencatat pesanan gerai, WhatsApp atau GoFood, produk, jumlah dan jadwal. Nomor unik dan status Pesanan Baru otomatis. |
| FR-05 | UC-04 | Validasi perubahan dan konfirmasi jika waktu pengambilan berubah. Simpan audit sebelum dan sesudah. Pembayaran parsial dapat dicatat di detail. |

Model dan aturan bisnis berada di `models/domain.py`. Aturan akses berada di `security/`. Layar interaktif berada di `static/src/`. Pengujian yang dimiliki bagian ini ada di `tests/test_fr.py`.

Perintah dari akar repositori:

```bash
docker compose run --rm -T web odoo -d rbl_test_2 -i rbl_orders --without-demo=all --test-tags /rbl_orders --test-enable --stop-after-init
```
