# Simulasi Rute Evakuasi Gedung Kampus saat Gempa

Proyek Ujian Akhir Semester (UAS) Mata Kuliah **Kecerdasan Buatan** (Fakultas Ilmu Komputer, Universitas Pamulang) pada **Kategori B: Intelligent Search**. Aplikasi Python berbasis **Tkinter** dan antarmuka teks (**CLI**) ini memodelkan pencarian rute evakuasi teraman dari posisi pengguna menuju salah satu pintu keluar aktif pada denah gedung kampus 20 x 20.

> Catatan: Aplikasi ini merupakan prototipe akademik untuk simulasi algoritma pencarian jalur, bukan pengganti prosedur evakuasi resmi.

## Cara Menjalankan

Membutuhkan Python 3.9+ tanpa instalasi pustaka eksternal (`tkinter` sudah termasuk bawaan Python standar).

```powershell
python main.py                                   # menjalankan antarmuka grafis Tkinter
python main.py --cli                             # menjalankan perbandingan di terminal (CLI)
python main.py --cli --quake 10 --seed 7 --row 2 --col 2
python run_pengujian.py                          # mengekspor tabel 7 skenario ke hasil_pengujian/
python -m unittest test_scenarios.py -v          # menjalankan unit test otomatis
```

*(Pada sistem Linux tanpa Tkinter terpasang: `sudo apt install python3-tk`.)*

## Struktur Berkas

| Berkas / Folder | Peran |
|---|---|
| `main.py` | Titik masuk aplikasi (mode GUI Tkinter dan `--cli`) |
| `grid.py` | Model denah grid 20x20, bobot risiko sel, 5 pintu keluar, validasi, dan simulasi gempa |
| `algorithms.py` | Modul inti AI: BFS, DFS, UCS (Dijkstra), Greedy BFS, dan A* multi-goal |
| `evaluator.py` | Pembanding 7 konfigurasi algoritma, penjelasan hasil rute, dan ekspor CSV |
| `scenarios.py` | 7 skenario uji terstruktur dengan pembanding independen Bellman-Ford |
| `gui.py` | Antarmuka desktop Tkinter (Beranda, Simulasi + Inspektor Sel, Perbandingan) |
| `run_pengujian.py` | Eksekutor ekspor bukti pengujian ke `hasil_pengujian/` (CSV & Markdown) |
| `test_scenarios.py` | Suite `unittest` untuk skenario dan optimalitas algoritma |
| `UAS_AI_241011401683_MuhamadFebriSetiawan.pdf` | Laporan akhir proyek UAS |

## Formulasi Masalah Pencarian

- **State:** Koordinat `(baris, kolom)` pada denah 20 x 20.
- **Aksi:** Pergerakan 4 arah (atas, kanan, bawah, kiri) ke sel yang dapat dilalui.
- **Goal (Multi-Goal):** Mencapai salah satu dari 5 pintu keluar (`E`) yang masih terbuka.
- **Biaya Masuk Sel:** Lantai normal = `1`, area padat = `3`, area rawan retak = `5`; dinding (`#`) dan reruntuhan (`X`) tidak dapat dilalui.
- **Heuristik Multi-Goal `h(n)`:** Jarak minimum ke seluruh pintu keluar aktif memakai Manhattan (`|dr| + |dc|`), Euclidean (`sqrt(dr^2 + dc^2)`), atau Chebyshev (`max(|dr|, |dc|)`), yang ketiganya bersifat *admissible* pada gerak 4 arah.

## Ringkasan 7 Skenario Pengujian

1. **S1 - Denah normal tanpa hambatan:** A* dan UCS mencapai biaya minimum sama dengan acuan Bellman-Ford, dengan A* mengembangkan simpul lebih sedikit.
2. **S2 - Koridor tertutup reruntuhan:** Reruntuhan di `(8, 1)` otomatis dihindari dan rute dialihkan ke jalur alternatif.
3. **S3 - Pintu keluar terdekat tertutup:** Penutupan pintu `(0, 9)` mengalihkan rute otomatis menuju pintu keluar aktif lain.
4. **S4 - Semua pintu keluar tertutup:** Ketujuh konfigurasi melaporkan tidak ada rute tanpa crash maupun *infinite loop*.
5. **S5 - Rute terpendek vs termurah:** Pada grid 10 x 10 berisi 6 sel rawan retak (biaya 5), BFS memilih jalur lurus pendek berbiaya tinggi, sedangkan A* dan UCS memutar dengan biaya minimum.
6. **S6 - Perbandingan heuristik A\*:** Manhattan, Euclidean, dan Chebyshev semuanya optimal dan mempersempit ekspansi simpul dibanding UCS.
7. **S7 - Validasi masukan titik awal:** Koordinat dinding, luar grid, non-angka, dan titik pintu keluar ditolak dengan `GridError`.
