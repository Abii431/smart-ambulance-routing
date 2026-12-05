# Navigator Robot Gudang Logistik (AGV) - Tkinter

Proyek Ujian Akhir Semester (UAS) Mata Kuliah **Kecerdasan Buatan** (Fakultas Ilmu Komputer, Universitas Pamulang) untuk **Kategori B: Intelligent Search**. Aplikasi desktop berbasis **Python Tkinter** (tanpa dependensi eksternal) ini memodelkan pencarian jalur robot pengangkut otomatis (*Automated Guided Vehicle*) pada peta gudang grid 2D berbobot berukuran 10x10 hingga 25x25.

## Fitur Utama

- **Empat Algoritma Pencarian (`pathfinder.py`):** A* (`f = g + h`), Dijkstra (`f = g`), Greedy Best-First Search (`f = h`), dan Breadth-First Search (FIFO tanpa membaca bobot medan).
- **Tiga Heuristik & Detektor Admisibilitas:** Manhattan (L1), Euclidean (L2), dan Octile (8-arah), lengkap dengan peringatan otomatis jika Manhattan dipakai pada mode gerak diagonal.
- **Lingkungan Gudang Berbobot & Aturan No Corner-Cutting:** Lorong normal (`1.0`), zona padat (`3.0`), zona bongkar muat (`5.0`), dan rak/dinding (`wall`), dengan aturan gerak 8-arah yang melarang pemotongan sudut rak.
- **Antarmuka Desktop Tkinter Orisinal (`app_gui.py`):** Header navigasi 3 tampilan (*Peta & Simulasi*, *Komparasi & Grafik*, *Panduan*), palet kuas editor grid, animasi langkah demi langkah (*Jeda* & *Langkah +1*), rute garis kontinu berwarna oranye, inspektor sel (`g`, `h`, `f`, *parent*), kartu KPI, tabel jejak inferensi, serta grafik batang komparasi pada Canvas + ekspor CSV.

## Struktur Direktori

```text
.
├── main.py                                      # Titik masuk (GUI Tkinter atau --uji CLI)
├── pathfinder.py                                # Modul inti AI pencarian jalur & validasi
├── app_gui.py                                   # Antarmuka desktop Tkinter modern
├── peta_gudang.json                             # 6 skenario uji terstruktur (TC-01 s.d. TC-06)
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
| TC-01 Gudang Standar | 15x15 (4-arah) | `28.00` / `113` | `28.00` / `185` | `40.00` / `25` | `40.00` / `183` | A* optimal dan hemat 38.92% simpul dibanding Dijkstra |
| TC-02 Medan Berbobot | 15x15 (4-arah) | `18.00` / `26` | `18.00` / `145` | `48.00` / `13` | `48.00` / `112` | A* menghindari zona `5.0`, hemat 82.07% simpul |
| TC-03 Jebakan Cekung | 15x15 (4-arah) | `20.00` / `67` | `20.00` / `198` | `40.00` / `20` | `40.00` / `169` | Greedy masuk zona mahal depan Tujuan |
| TC-04 Hub Diagonal | 15x15 (8-arah) | `20.49` / `62` | `20.49` / `203` | `26.49` / `29` | `20.49` / `205` | Gerak 8-arah bebas *corner-cutting*, Octile admissible |
| TC-05 Zona Terblokir | 12x12 (4-arah) | `N/A` / `110` | `N/A` / `110` | `N/A` / `110` | `N/A` / `110` | Keempat algoritma mendeteksi jalur tertutup tanpa error |
| TC-06 Gudang Besar | 20x20 (4-arah) | `34.00` / `39` | `34.00` / `308` | `42.00` / `35` | `42.00` / `313` | A* hemat 87.34% simpul dibanding Dijkstra (`< 1 ms`) |
| TC-07 Validasi Input | `validate_grid_config` | `ValueError` (5 kasus) | - | - | - | Menolak grid `8x8`/`30x30`, Asal di dinding, `Asal==Tujuan`, algo invalid |
