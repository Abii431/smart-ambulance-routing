# Perencanaan Rute Ambulans Darurat Kota (Smart Ambulance Routing)

Proyek Ujian Akhir Semester (UAS) Mata Kuliah **Kecerdasan Buatan** (Fakultas Ilmu Komputer, Universitas Pamulang) untuk **Kategori B: Intelligent Search**. Aplikasi desktop berbasis **Python Tkinter** (*native* `ttk`, tanpa dependensi eksternal) ini memodelkan pencarian rute tercepat bagi unit ambulans darurat (`A`) menuju IGD Rumah Sakit (`H`) di atas jaringan jalan kota grid 2D berbobot berukuran 10x10 hingga 25x25.

## Fitur Utama

- **Empat Algoritma Pencarian (`pathfinder.py`):** A* (`f = g + h`), Dijkstra (`f = g`), Greedy Best-First Search (`f = h`), dan Breadth-First Search (FIFO tanpa membaca bobot kemacetan).
- **Tiga Heuristik & Detektor Admisibilitas:** Manhattan (L1), Euclidean (L2), dan Octile (8-arah), lengkap dengan peringatan otomatis jika Manhattan dipakai pada mode gerak diagonal.
- **Model Kondisi Jalan Berbobot & No Corner-Cutting:** Jalan lancar (`1.0`), macet sedang (`3.0`), macet parah/banjir (`5.0`), dan blok gedung/jalan tutup (`blocked`), dengan aturan gerak 8-arah yang mencegah rute memotong sudut blok gedung.
- **Antarmuka Desktop Tkinter Sederhana (`app_gui.py`):** Gaya *native* Windows `ttk` 3 tab (*Simulasi Rute*, *Perbandingan Algoritma*, *Panduan & Info*), panel pengaturan atas, kuas editor grid & log `g/h/f` di kiri, kanvas rute garis kontinu **biru sirene** & inspektor sel di kanan, animasi langkah (*Jeda* & *+1*), tabel perbandingan 4 algoritma & 3 heuristik, serta ekspor CSV.

## Struktur Direktori

```text
.
├── main.py                                      # Titik masuk (GUI Tkinter atau --uji CLI)
├── pathfinder.py                                # Modul inti AI pencarian jalur kota & validasi
├── app_gui.py                                   # Antarmuka desktop Tkinter native ttk 3-tab
├── peta_kota.json                               # 6 skenario uji jalan kota (TC-01 s.d. TC-06)
├── test_pathfinder.py                           # Suite unittest TC-01 s.d. TC-07 & ekspor CSV
├── requirements.txt                             # Tanpa paket eksternal (Python 3.10+ & Tkinter)
├── UAS_AI_241011401683_MuhamadFebriSetiawan.pdf # Laporan akhir proyek UAS
└── README.md
```

## Cara Menjalankan

Aplikasi hanya memakai pustaka standar Python (`tkinter` sudah tersedia di Python Windows/macOS).

```cmd
python main.py               :: Membuka antarmuka desktop Tkinter
python main.py --uji         :: Menampilkan tabel ringkasan perbandingan skenario di terminal
python -m unittest test_pathfinder.py -v
```

*(Pada Linux tanpa Tkinter: `sudo apt install python3-tk`.)*

## Ringkasan 7 Skenario Pengujian

| Skenario | Ukuran & Mode | A* (Biaya / Simpul) | Dijkstra (Biaya / Simpul) | Greedy (Biaya / Simpul) | BFS (Biaya / Simpul) | Ringkasan |
|---|---|---|---|---|---|---|
| TC-01 Peta Pusat Kota | 15x15 (4-arah) | `28.00` / `113` | `28.00` / `185` | `40.00` / `25` | `40.00` / `183` | A* optimal dan hemat 38.92% simpul dibanding Dijkstra |
| TC-02 Jalan Macet Parah | 15x15 (4-arah) | `18.00` / `26` | `18.00` / `145` | `48.00` / `13` | `48.00` / `112` | A* menghindari macet `5.0`, hemat 82.07% simpul |
| TC-03 Koridor Cekung | 15x15 (4-arah) | `20.00` / `67` | `20.00` / `198` | `40.00` / `20` | `40.00` / `169` | Greedy menerobos zona banjir depan Rumah Sakit |
| TC-04 Simpang Diagonal | 15x15 (8-arah) | `20.49` / `62` | `20.49` / `203` | `26.49` / `29` | `20.49` / `205` | Gerak 8-arah bebas *corner-cutting*, Octile admissible |
| TC-05 Akses Terputus | 12x12 (4-arah) | `N/A` / `110` | `N/A` / `110` | `N/A` / `110` | `N/A` / `110` | Keempat algoritma mendeteksi akses IGD buntu tanpa error |
| TC-06 Kota Skala Besar | 20x20 (4-arah) | `34.00` / `39` | `34.00` / `308` | `42.00` / `35` | `42.00` / `313` | A* hemat 87.34% simpul dibanding Dijkstra (`< 1 ms`) |
| TC-07 Validasi Input | `validate_grid_config` | `ValueError` (5 kasus) | - | - | - | Menolak grid `8x8`/`30x30`, Asal di blokir, `Asal==IGD`, algo invalid |
