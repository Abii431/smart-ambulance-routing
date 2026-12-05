# Simulasi Navigasi Robot Gudang Logistik

Proyek Ujian Akhir Semester (UAS) Mata Kuliah **Kecerdasan Buatan** (Fakultas Ilmu Komputer, Universitas Pamulang) untuk **Kategori B: Intelligent Search**. Aplikasi web berbasis Python Flask dan HTML5 Canvas ini memodelkan pencarian jalur robot pengangkut otomatis (*Automated Guided Vehicle*) pada gudang grid 2D berbobot berukuran 10x10 hingga 25x25.

## Fitur Utama

- **Empat Algoritma Pencarian (`search_ai.py`):** A* (`f = g + h`), Dijkstra (`f = g`), Greedy Best-First Search (`f = h`), dan Breadth-First Search (FIFO tanpa bobot).
- **Tiga Heuristik & Pemeriksaan Admisibilitas:** Manhattan (L1), Euclidean (L2), dan Octile (8-arah), lengkap dengan peringatan otomatis jika Manhattan dipakai pada mode diagonal.
- **Lingkungan Gudang Berbobot:** Lorong normal (`1.0`), zona padat (`3.0`), zona bongkar muat (`5.0`), dan rak/dinding (`wall`), dengan aturan *no corner-cutting* pada langkah diagonal.
- **Antarmuka Web Interaktif (`templates/index.html`, `static/`):** Editor grid klik-seret, pemutar animasi ekspansi simpul (*Jeda*, *Langkah +1*, slider kecepatan), Inspektor Sel (`g`, `h`, `f`, *parent*), serta tab **Perbandingan** untuk mengevaluasi keempat algoritma dan tiga heuristik sekaligus.

## Struktur Direktori

```text
.
├── data/
│   └── scenarios.json                         # 6 skenario uji (TC-01 s.d. TC-06)
├── static/
│   ├── script.js                              # Logika kanvas interaktif & fetch API
│   └── style.css                              # Tata letak dan gaya antarmuka web
├── templates/
│   └── index.html                             # Halaman utama (Simulasi, Perbandingan, Panduan)
├── app.py                                     # Server Flask dan endpoint REST API
├── search_ai.py                               # Modul inti algoritma pencarian & validasi
├── test_scenarios.py                          # Suite unittest TC-01 s.d. TC-07 & API
├── requirements.txt                           # Dependensi Python (Flask>=3.0.0)
├── UAS_AI_241011401683_MuhamadFebriSetiawan.pdf
└── README.md
```

## Cara Menjalankan Aplikasi

1. Buat dan aktifkan *virtual environment* Python, lalu pasang dependensi:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
2. Jalankan server Flask:
   ```powershell
   .\.venv\Scripts\python.exe app.py
   ```
3. Buka browser ke `http://127.0.0.1:5000`.

## Pengujian Otomatis

Jalankan seluruh pengujian skenario **TC-01 s.d. TC-07** serta endpoint web dengan perintah:

```powershell
.\.venv\Scripts\python.exe -m unittest test_scenarios.py -v
```

| Skenario | Ukuran & Mode | A* (Biaya / Simpul) | Dijkstra (Biaya / Simpul) | Greedy (Biaya / Simpul) | BFS (Biaya / Simpul) | Ringkasan |
|---|---|---|---|---|---|---|
| TC-01 Gudang Standar | 15x15 (4-arah) | `28.00` / `113` | `28.00` / `185` | `40.00` / `25` | `40.00` / `183` | A* optimal, hemat 38.92% simpul dibanding Dijkstra |
| TC-02 Medan Berbobot | 15x15 (4-arah) | `18.00` / `26` | `18.00` / `145` | `48.00` / `13` | `48.00` / `112` | A* menghindari zona `5.0`, hemat 82.07% simpul |
| TC-03 Jebakan Cekung | 15x15 (4-arah) | `20.00` / `67` | `20.00` / `198` | `40.00` / `20` | `40.00` / `169` | Greedy terjebak arah Goal dan masuk zona mahal |
| TC-04 Hub Diagonal | 15x15 (8-arah) | `20.49` / `62` | `20.49` / `203` | `26.49` / `29` | `20.49` / `205` | Octile optimal dan bebas *corner-cutting* |
| TC-05 Zona Terblokir | 12x12 (4-arah) | `N/A` / `110` | `N/A` / `110` | `N/A` / `110` | `N/A` / `110` | Keempat algoritma mendeteksi rute tertutup |
| TC-06 Gudang Besar | 20x20 (4-arah) | `34.00` / `39` | `34.00` / `308` | `42.00` / `35` | `42.00` / `313` | A* hemat 87.34% simpul dibanding Dijkstra (`< 1 ms`) |
| TC-07 Validasi Input | API `/api/solve` | HTTP `400` (5 kasus) | - | - | - | Menolak grid `8x8`/`30x30`, Start di dinding, `Start==Goal`, algo invalid |
