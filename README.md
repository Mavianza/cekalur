# CekAlur

CekAlur membantu mahasiswa memeriksa flowchart sebelum memasukkannya ke laporan atau mengimplementasikan alurnya. Susun simpul dan panah, lihat temuan beserta rute dari titik mulai, perbaiki bagian yang buntu, lalu unduh diagram yang bisa diedit.

![CekAlur menyorot rute menuju putaran buntu pada contoh fiktif](docs/temuan.jpg)

[Tampilan awal](docs/awal.jpg) · [Hasil setelah perbaikan](docs/hasil.jpg) · [Cadangan ditolak](docs/validasi.jpg) · [Viewport ponsel](docs/ponsel.jpg)

## Menjalankan aplikasi

Ekstrak ZIP dan sediakan **Python 3.10+**. Aplikasi memakai pustaka standar Python dan berjalan tanpa internet.

- **Windows** — klik dua kali **Mulai-Windows.bat**. Bila browser tidak terbuka otomatis, buka alamat yang tercetak di jendela terminal.
- **Linux atau macOS** — jalankan `python3 cekalur.py` dari folder hasil ekstraksi. Buka `http://127.0.0.1:8765` bila browser tidak terbuka.
- Biarkan proses berjalan selama aplikasi dipakai. Tekan **Ctrl+C** pada terminal untuk berhenti. Jika port sedang dipakai, jalankan `python3 cekalur.py --port 8766`. Di Windows, `py -3` dapat menggantikan `python3`.

Database default berada di `.cekalur/project.sqlite3` di direktori pengguna. Untuk menyimpan proyek terpisah, jalankan dengan `--db path/ke/proyek.sqlite3`. Server hanya menerima koneksi di loopback `127.0.0.1`.

## Alur penggunaan

1. **Tambah simpul** bertipe *Mulai*, *Proses*, *Keputusan*, atau *Selesai*. Klik nama simpul di daftar atau diagram untuk mengubahnya.
2. **Tambah panah**. Pilih simpul asal dan tujuan. Cabang keputusan memerlukan label berbeda, misalnya **Ya** dan **Tidak**. Lihat pembaruan hasil pemeriksaan setelah menyimpan.
3. Klik temuan untuk menyorot simpul dan rute ke bagian bermasalah. Gunakan daftar untuk membaca judul lengkap atau mengedit dengan keyboard. Diagram ditata otomatis dan bisa digulir.
4. **Unduh draw.io** membuat diagram `.drawio` berisi simpul dan panah yang dapat diedit. Buka lewat **File → Open From → Device** di draw.io. **Simpan JSON** membuat cadangan proyek CekAlur yang bisa dibuka kembali lewat **Buka JSON**.

## Contoh fiktif dan hasil

Klik **Muat contoh fiktif**. Cabang **Tidak** dari **Berkas lengkap?** menuju **Perbaiki berkas**. Panah **Ulangi** kembali ke **Perbaiki berkas** sendiri, sehingga setelah cabang ini dipilih tidak ada cara mencapai **Selesai**. **Arsip lokal** juga tidak terhubung dengan **Mulai**.

Ubah tujuan panah **Ulangi** menjadi **Berkas lengkap?** dan ganti labelnya, misalnya **Periksa lagi**. Hapus simpul **Arsip lokal** bila memang di luar alur. Hasilnya adalah **6 dari 6 terjangkau** dan **6 punya jalur ke Selesai**. Putaran revisi tetap diberi catatan karena bisa berulang. Format ekspor mengikuti [dokumentasi XML draw.io](https://www.drawio.com/docs/reference/file-format/).

## Jaminan perilaku dan batasan

- Jika hasil berstatus **Struktur lolos**, tepat satu simpul **Mulai** dan setidaknya satu simpul **Selesai** tersedia. Semua simpul dapat dicapai dari **Mulai** dan setiap simpul yang terjangkau mempunyai setidaknya satu rute menuju **Selesai**. Sebuah putaran dengan jalan keluar masih dapat berulang. Program membaca struktur panah dan tidak mengevaluasi kondisi bisnis.
- Pencarian melebar (BFS) memberi rute dengan jumlah panah paling sedikit ke simpul yang disorot. Pencarian pada panah terbalik menentukan simpul yang dapat mencapai **Selesai**. Komponen terhubung kuat menemukan putaran. **Selesai** diperlakukan sebagai titik berhenti. Pada keluaran yang sama, urutan simpul dan panah dinormalisasi menurut ID agar hasil dan XML stabil.
- Simpanan adalah satu proyek dalam SQLite, maksimal 32 simpul dan 80 panah. Seluruh dokumen diperiksa sebelum ditulis. Cadangan dengan ID rangkap atau panah tanpa tujuan yang ada ditolak sebelum simpanan diubah. Penulisan bersyarat pada nomor revisi memastikan hanya satu perubahan menang ketika dua tab menyimpan revisi awal yang sama.
- Ekspor mengambil revisi yang sedang ditampilkan. Jika revisi sudah berubah, CekAlur meminta muat ulang. Tampilan otomatis memberi tata letak dasar. Diagram padat mungkin perlu dirapikan di draw.io. Proyek ini mendukung pembukaan cadangan JSON CekAlur.

## Struktur dan tes

| Berkas | Peran |
| --- | --- |
| `cekalur.py` | Server loopback, validasi permintaan, dan endpoint ekspor |
| `src/graph.py` | Skema proyek, penelusuran dan pemeriksaan graf, posisi simpul, penulisan XML |
| `src/store.py` | Database SQLite dengan penulisan bersyarat revisi |
| `src/page.html`, `src/style.css`, `src/app.js`, `src/diagram.js` | Editor browser, umpan balik, dan diagram Canvas |
| `tests/` | Tes algoritma, HTTP dengan server nyata, dan integrasi antarmuka |

```sh
python3 -B -m unittest discover -s tests -p 'test_*.py' -v
node --check src/app.js
node --check src/diagram.js
python3 -m pip install -r requirements-test.txt
python3 -m playwright install chromium
python3 -B tests/browser.py
```

`CEKALUR_CHROMIUM` dapat menunjuk binary Chromium yang tersedia. `CEKALUR_SCREENSHOTS` dapat menunjuk folder keluaran tangkapan layar. Tes memakai database sementara dan data fiktif. Seluruh operasi browser dibatasi pada server loopback saat pengujian.

Pada 6 Desember 2026, pemeriksaan sintaks JavaScript, 10 tes Python termasuk HTTP/SQLite, dan tiga tes Chromium Linux lulus. Tes membuktikan deteksi putaran buntu, perbaikan hingga keenam simpul bisa mencapai akhir, konsistensi revisi pada dua penulis, penolakan JSON cacat tanpa mengganti proyek, dan unduhan XML draw.io dengan simpul serta panah yang sesuai. Pengujian draw.io dilakukan pada XML hasil unduhan. Jendela peluncur Windows belum dijalankan di Windows.
