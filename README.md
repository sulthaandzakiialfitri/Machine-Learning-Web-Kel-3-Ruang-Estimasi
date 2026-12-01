# Website Prediksi Harga Rumah Kota Padang

Prototipe akademik Flask untuk memperkirakan **harga penawaran listing** rumah di Kota Padang. Hasil bukan harga transaksi, penilaian properti resmi, atau jaminan harga pasar.

## Empat halaman

| Halaman | Alamat | Fungsi |
| --- | --- | --- |
| Dashboard | `/` | Status model, lima fitur, ringkasan data pelatihan, distribusi harga, dan metrik data uji. |
| Dataset | `/dataset` | Unggah satu `.xlsx` untuk pemeriksaan, pratinjau, dan pelatihan ulang model. |
| Prediksi Harga Rumah | `/prediksi` | Isi lima fitur dan hitung estimasi. Peta membantu memilih kecamatan. |
| Tentang Kami | `/tentang-kami` | Tujuan akademik dan anggota kelompok. |

## Instalasi dan menjalankan

Gunakan Python 3.13 dan Node.js. Jalankan dari folder `Website` di PowerShell:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
npm ci
npm run build
.\.venv\Scripts\python.exe app.py
```

Buka [http://127.0.0.1:5000](http://127.0.0.1:5000). Hentikan server dengan `Ctrl+C`. CSS Tailwind **4.3.5** dibangun dari `static/source.css` menjadi `static/site.css`; Leaflet **1.9.4** disalin dari paket npm ke `static/vendor/leaflet/`. Sumber, `package-lock.json`, dan hasil build sudah disertakan. Node.js hanya diperlukan saat membangun ulang aset atau menjalankan tes JavaScript.

Jika browser masih menampilkan tampilan lama tanpa tombol **Mode gelap**, hentikan proses Flask lama, jalankan ulang `npm run build` dan `app.py`, lalu muat ulang halaman. Server Flask yang sudah berjalan dapat menyimpan template lama di memori.

## Tampilan dan aksesibilitas

Tampilan memakai biru laut untuk aksi utama, teal untuk data dan pilihan peta, serta amber untuk peringatan. Warna, teks, dan peta menyesuaikan mode terang atau gelap. Tombol tema di kanan atas menyimpan pilihan pada browser; bila belum dipilih, website mengikuti pengaturan sistem. Font Manrope disimpan lokal di `static/fonts/` dan disalin dari paket npm saat `npm run build`.

Animasi masuk pada bagian halaman, grafik, serta respons tombol dan kartu membantu menunjukkan perubahan. Jika perangkat mengaktifkan **kurangi gerakan** (`prefers-reduced-motion`), animasi tersebut dinonaktifkan. Navigasi, formulir, pilihan kecamatan, dan tombol tema dapat digunakan dengan keyboard; peta tetap memiliki dropdown kecamatan sebagai alternatif.

## Model dan estimasi

File `models/model_prediksi_harga_rumah_padang.pkl` ialah model aktif. Versi scikit-learn harus **1.6.1**, sesuai artefak. Pipeline model mengodekan kecamatan dan website memanggil `model_berganda.predict()` tanpa encoding ulang. Muat hanya file `.pkl` dari proyek tepercaya karena format pickle dapat menjalankan kode saat dibaca. Jika model hilang, rusak, atau tidak cocok, halaman tetap terbuka dengan status **Model belum tersedia** dan `POST /api/predict` mengembalikan HTTP 503.

Isi luas bangunan dan luas tanah dalam m² dengan angka positif; isi kamar tidur dan kamar mandi dengan bilangan bulat tidak negatif; pilih satu kecamatan. Hasil ditampilkan dalam rupiah. Spesifikasi di luar rentang data latih tetap dihitung, disertai peringatan. Nama perumahan dan koordinat rumah bukan input atau keluaran.

`POST /api/predict` menerima JSON berisi `luas_bangunan`, `luas_tanah`, `kamar_tidur`, `kamar_mandi`, dan `kecamatan`. Respons sukses berisi `prediksi_rupiah`, `peringatan`, dan `keterangan: "Estimasi harga penawaran"`. Input salah menghasilkan HTTP 422 dan kesalahan per field. Hasil model negatif atau tidak finite tidak ditampilkan sebagai harga.

## Dataset dan statistik

Halaman Dataset menerima satu file `.xlsx` maksimal **10 MB** dengan sheet `Data`. Kolom wajib: `LB (m²)`, `LT (m²)`, `KT`, `KM`, `Kecamatan`, dan `Harga Jual (Rp)`. Pemeriksaan menghapus baris tidak lengkap, menolak nilai angka yang tidak masuk akal, lalu menghapus duplikat berdasarkan kelima fitur dan harga. Halaman menampilkan jumlah baris tiap tahap serta paling banyak 10 baris bersih. Pilih file lalu tekan **Periksa dataset** untuk memeriksa saja atau **Latih ulang model** untuk melatih dari file itu. Jika file sudah diperiksa dan browser memuat ulang halaman, pilih ulang file sebelum melatih. Pelatihan memerlukan minimal 30 baris bersih; pembagian uji 80:20 memisahkan kombinasi lima fitur yang identik, lalu model produksi dilatih ulang dari semua baris bersih. Metrik MAE, MSE, RMSE, dan R² dihitung pada pembagian data uji yang sama.

Jika pelatihan berhasil, model berganda baru menggantikan file `.pkl` aktif secara atomik dan langsung dipakai oleh API prediksi. Ringkasan data, distribusi harga, dan metrik baru ditampilkan pada dashboard serta bertahan setelah aplikasi dimulai ulang. Jika file tidak valid, data terlalu sedikit, pelatihan gagal, atau penyimpanan bermasalah, model aktif tetap digunakan. File Excel hanya diproses dalam memori dan tidak disimpan. File terlalu besar menghasilkan HTTP 413.

Jika belum pernah melatih ulang, dashboard menampilkan metadata model notebook: **311** baris awal, **72** duplikat, **239** baris bersih, **191** data latih, **48** data uji, dan **11** kecamatan. Setelah pelatihan ulang, statistik dan grafik mengikuti dataset model aktif. MAE dan RMSE lebih kecil berarti kesalahan lebih kecil pada **data uji tersebut**; MSE memakai satuan Rp²; R² lebih besar berarti variasi harga lebih banyak terjelaskan. Metrik tidak menjamin ketepatan untuk rumah tertentu.

Data listing tidak menyertakan tanggal, URL, kondisi bangunan, atau harga transaksi akhir. Gunakan hasil sebagai perkiraan kasar untuk pembelajaran.

## Peta kecamatan

Peta memakai Leaflet **1.9.4**, tile [OpenStreetMap](https://www.openstreetmap.org/copyright) dengan atribusi terlihat, dan GeoJSON lokal `static/data/padang_kecamatan.geojson`. Peta menampilkan 11 marker bernomor dengan daftar nama yang cocok; marker, daftar, batas wilayah, dan dropdown memilih kecamatan yang sama. Titik marker adalah titik representatif di dalam area kecamatan, **bukan** lokasi rumah atau alamat. Dropdown dan daftar tetap dapat dipakai jika peta dasar gagal. Ikuti [aturan penggunaan tile OSM](https://operations.osmfoundation.org/policies/tiles/) jika aplikasi kelak dipakai lebih luas. Batas wilayah berasal dari [cahyadsn/wilayah_boundaries, commit `2c0d8c7`](https://github.com/cahyadsn/wilayah_boundaries/blob/2c0d8c791af7ca55ee06d17b8f34813e8e6bf1b1/db/kec/wilayah_boundaries_kec_13.sql), berlisensi [MIT](https://github.com/cahyadsn/wilayah_boundaries/blob/2c0d8c791af7ca55ee06d17b8f34813e8e6bf1b1/LICENSE). Skrip `scripts/build_map.py` mengambil 11 kode kecamatan `13.71.*`, menukar urutan koordinat sumber lintang–bujur menjadi GeoJSON bujur–lintang, menghitung satu titik representatif per kecamatan, lalu mencocokkan nama dengan model. Jalankan ulang skrip hanya jika perlu meregenerasi berkas lokal:

```powershell
.\.venv\Scripts\python.exe scripts\build_map.py
```

Peta hanya memilih kecamatan; tidak mengirim koordinat rumah. Dropdown tetap berfungsi bila peta atau tile gagal dimuat. `design/` berisi referensi visual abstrak, **bukan** data geografis.

## Pengujian

```powershell
.\.venv\Scripts\python.exe -m pytest -q
npm test
npm run build
```

Tes mencakup empat halaman, kontrak API, validasi input, pembersihan dataset, split grup, pelatihan ulang, aktivasi model yang aman, pemulihan metadata setelah restart, model hilang atau rusak, serta sinkronisasi peta dengan dropdown. Aplikasi dirancang untuk pemakaian lokal; belum ada akun, database, atau deployment.
