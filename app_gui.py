"""Antarmuka desktop Tkinter native ttk untuk Perencanaan Rute Ambulans Darurat Kota."""

from __future__ import annotations

from pathlib import Path
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Any

from pathfinder import (
    MAX_GRID,
    MIN_GRID,
    TERRAIN_COSTS,
    TERRAIN_LABELS,
    check_admissibility,
    compare_algorithms,
    compare_heuristics,
    export_comparison_csv,
    generate_random_city,
    load_scenarios,
    run_search,
    validate_grid_config,
)

ALGO_OPTIONS = [
    ("astar", "A* (A-Star): f = g + h"),
    ("dijkstra", "Dijkstra: f = g"),
    ("greedy", "Greedy BFS: f = h"),
    ("bfs", "BFS (Tanpa Bobot)"),
]
HEUR_OPTIONS = ["manhattan", "euclidean", "octile"]

BRUSH_ITEMS = [
    ("blocked", "Blokir Jalan"),
    ("road", "Jalan Lancar (1)"),
    ("traffic", "Macet Sedang (3)"),
    ("flood", "Macet Parah (5)"),
    ("start", "Titik Ambulans (A)"),
    ("goal", "IGD RS (H)"),
]

LEGEND_ITEMS = [
    ("#dc2626", "Ambulans (A)"),
    ("#059669", "IGD RS (H)"),
    ("#ffffff", "Lancar (1)"),
    ("#fde68a", "Macet (3)"),
    ("#fecaca", "Parah (5)"),
    ("#334155", "Blokir"),
    ("#e0f2fe", "Dieksplorasi"),
    ("#1d4ed8", "Rute"),
]


class AmbulanceApp:
    """Aplikasi Tkinter 3-tab bergaya native ttk untuk simulasi rute ambulans kota."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        root.title("Perencanaan Rute Ambulans Darurat Kota - Intelligent Search")
        root.geometry("1260x860")
        root.minsize(1160, 780)

        style = ttk.Style()
        try:
            style.theme_use("vista")
        except tk.TclError:
            pass
        style.configure("Treeview", rowheight=22)

        self.scenarios = load_scenarios()
        self.scenario_map = {sc["id"]: sc for sc in self.scenarios}
        self.active_id: str | None = None
        self.rows = 15
        self.cols = 15
        self.cells: list[list[str]] = []
        self.start = [1, 1]
        self.goal = [13, 13]

        self.result: dict[str, Any] | None = None
        self.explored_map: dict[str, dict[str, Any]] = {}
        self.compare_data: dict[str, Any] | None = None
        self.anim_index = 0
        self.is_playing = False
        self.is_paused = False
        self.anim_job: str | None = None

        self.cell_px = 24
        self.pad_px = 18

        self.notebook = ttk.Notebook(root)
        self.notebook.pack(fill="both", expand=True, padx=6, pady=(6, 2))

        self.tab_sim = ttk.Frame(self.notebook, padding=8)
        self.tab_cmp = ttk.Frame(self.notebook, padding=8)
        self.tab_guide = ttk.Frame(self.notebook, padding=8)

        self.notebook.add(self.tab_sim, text="Simulasi Rute")
        self.notebook.add(self.tab_cmp, text="Perbandingan Algoritma")
        self.notebook.add(self.tab_guide, text="Panduan & Info")

        self.var_status_bar = tk.StringVar(value="Siap menjalankan pencarian rute ambulans.")
        status_bar = ttk.Label(root, textvariable=self.var_status_bar, relief="sunken", anchor="w", padding=(8, 3))
        status_bar.pack(fill="x", padx=6, pady=(0, 6))

        self._build_sim_tab()
        self._build_compare_tab()
        self._build_guide_tab()

        if self.scenarios:
            self.load_scenario_by_id(self.scenarios[0]["id"])
        self._update_admissibility_ui()
        self.select_tab(0)

    def select_tab(self, index: int) -> None:
        self.notebook.select(index)

    # ============================================================== TAB 1: SIMULASI
    def _build_sim_tab(self) -> None:
        top = ttk.LabelFrame(self.tab_sim, text="Pengaturan Peta Kota & Pencarian Rute", padding=6)
        top.pack(fill="x", pady=(0, 8))

        row1 = ttk.Frame(top)
        row1.pack(fill="x", pady=(0, 4))

        ttk.Label(row1, text="Skenario:").pack(side="left")
        self.var_preset = tk.StringVar()
        preset_combo = ttk.Combobox(
            row1,
            textvariable=self.var_preset,
            values=[sc["name"] for sc in self.scenarios],
            state="readonly",
            width=36,
        )
        preset_combo.pack(side="left", padx=(4, 12))
        preset_combo.bind("<<ComboboxSelected>>", self._on_preset_selected)

        ttk.Label(row1, text="Baris:").pack(side="left")
        self.var_rows = tk.StringVar(value="15")
        ttk.Entry(row1, textvariable=self.var_rows, width=4).pack(side="left", padx=(4, 8))

        ttk.Label(row1, text="Kolom:").pack(side="left")
        self.var_cols = tk.StringVar(value="15")
        ttk.Entry(row1, textvariable=self.var_cols, width=4).pack(side="left", padx=(4, 8))

        ttk.Button(row1, text="Terapkan", command=self._apply_grid_size).pack(side="left", padx=(0, 6))
        ttk.Button(row1, text="Peta Acak", command=self._random_grid).pack(side="left", padx=(0, 6))
        ttk.Button(row1, text="Kosongkan", command=self._clear_grid).pack(side="left", padx=(0, 6))
        ttk.Button(row1, text="Reset Peta", command=self._reset_active_scenario).pack(side="left")

        row2 = ttk.Frame(top)
        row2.pack(fill="x")

        ttk.Label(row2, text="Algoritma:").pack(side="left")
        self.var_algo_label = tk.StringVar(value=ALGO_OPTIONS[0][1])
        algo_combo = ttk.Combobox(
            row2,
            textvariable=self.var_algo_label,
            values=[lbl for _, lbl in ALGO_OPTIONS],
            state="readonly",
            width=20,
        )
        algo_combo.pack(side="left", padx=(4, 8))
        algo_combo.bind("<<ComboboxSelected>>", lambda _e: self._update_admissibility_ui())

        ttk.Label(row2, text="Heuristik:").pack(side="left")
        self.var_heur = tk.StringVar(value="manhattan")
        heur_combo = ttk.Combobox(row2, textvariable=self.var_heur, values=HEUR_OPTIONS, state="readonly", width=10)
        heur_combo.pack(side="left", padx=(4, 8))
        heur_combo.bind("<<ComboboxSelected>>", lambda _e: self._update_admissibility_ui())

        self.var_diag = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            row2,
            text="8-Arah",
            variable=self.var_diag,
            command=self._update_admissibility_ui,
        ).pack(side="left", padx=(0, 6))

        self.var_anim = tk.BooleanVar(value=True)
        ttk.Checkbutton(row2, text="Animasi", variable=self.var_anim).pack(side="left")
        self.var_speed = tk.IntVar(value=78)
        ttk.Scale(row2, from_=10, to=100, orient="horizontal", variable=self.var_speed, length=58).pack(side="left", padx=(4, 8))

        ttk.Button(row2, text="Jalankan", command=lambda: self.run_single(False), width=9).pack(side="left", padx=(0, 4))
        self.btn_pause = ttk.Button(row2, text="Jeda", command=self._toggle_pause, state="disabled", width=6)
        self.btn_pause.pack(side="left", padx=(0, 4))
        self.btn_step = ttk.Button(row2, text="+1", command=self._step_once, state="disabled", width=4)
        self.btn_step.pack(side="left", padx=(0, 4))
        ttk.Button(row2, text="Hapus Rute", command=self._clear_overlay, width=10).pack(side="left")

        body = ttk.Frame(self.tab_sim)
        body.pack(fill="both", expand=True)

        # Panel Kiri: Kuas Editor + Log Hasil/Penjelasan/Trace g,h,f
        left_panel = ttk.Frame(body, width=400)
        left_panel.pack(side="left", fill="y", padx=(0, 8))
        left_panel.pack_propagate(False)

        brush_box = ttk.LabelFrame(left_panel, text="Kuas Edit Peta Jalan (Klik atau Seret di Kanvas)", padding=6)
        brush_box.pack(fill="x", pady=(0, 8))
        brush_box.columnconfigure((0, 1), weight=1)
        self.var_brush = tk.StringVar(value="blocked")
        for idx, (bkey, blabel) in enumerate(BRUSH_ITEMS):
            ttk.Radiobutton(
                brush_box,
                text=blabel,
                variable=self.var_brush,
                value=bkey,
            ).grid(row=idx // 2, column=idx % 2, sticky="w", padx=4, pady=2)

        res_box = ttk.LabelFrame(left_panel, text="Hasil, Penjelasan & Jejak g(n) / h(n) / f(n)", padding=6)
        res_box.pack(fill="both", expand=True)
        self.txt_result = self._make_readonly_text(res_box, font=("Consolas", 9))

        # Panel Kanan: Deskripsi Skenario + Kanvas Grid + Inspektor Sel + Legenda
        right_panel = ttk.Frame(body)
        right_panel.pack(side="left", fill="both", expand=True)

        self.lbl_sc_title = ttk.Label(right_panel, text="Peta Kota", font=("TkDefaultFont", 10, "bold"))
        self.lbl_sc_title.pack(anchor="w")
        self.lbl_sc_desc = ttk.Label(right_panel, text="", wraplength=780, justify="left")
        self.lbl_sc_desc.pack(anchor="w", pady=(0, 6))

        canvas_frame = ttk.Frame(right_panel, relief="groove", borderwidth=1)
        canvas_frame.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(canvas_frame, bg="#ffffff", highlightthickness=0, cursor="crosshair")
        self.canvas.pack(expand=True, pady=6)
        self.canvas.bind("<Button-1>", self._on_canvas_down)
        self.canvas.bind("<B1-Motion>", self._on_canvas_drag)
        self.canvas.bind("<Motion>", self._on_canvas_hover)
        self.canvas.bind("<Leave>", lambda _e: self._update_inspector(None))

        self.lbl_inspector = ttk.Label(
            right_panel,
            text="Inspektor Sel: arahkan kursor ke persimpangan peta untuk melihat bobot dan g(n), h(n), f(n).",
            relief="sunken",
            anchor="w",
            padding=(6, 3),
            font=("Consolas", 8),
        )
        self.lbl_inspector.pack(fill="x", pady=(6, 4))

        leg_frame = ttk.Frame(right_panel)
        leg_frame.pack(fill="x")
        for color, label in LEGEND_ITEMS:
            item = ttk.Frame(leg_frame)
            item.pack(side="left", padx=(0, 8))
            swatch = tk.Canvas(item, width=12, height=12, highlightthickness=1, highlightbackground="#475569")
            swatch.pack(side="left", padx=(0, 3))
            swatch.create_rectangle(0, 0, 12, 12, fill=color, outline="")
            ttk.Label(item, text=label, font=("TkDefaultFont", 8)).pack(side="left")

    # ============================================================== TAB 2: PERBANDINGAN
    def _build_compare_tab(self) -> None:
        top = ttk.Frame(self.tab_cmp)
        top.pack(fill="x", pady=(0, 8))
        ttk.Button(top, text="Bandingkan Semua Algoritma", command=self.run_comparison).pack(side="left", padx=(0, 6))
        ttk.Button(top, text="Simpan CSV", command=self._export_csv).pack(side="left", padx=(0, 12))
        self.lbl_cmp_info = ttk.Label(top, text="(menggunakan peta kota & mode gerak aktif pada tab Simulasi Rute)")
        self.lbl_cmp_info.pack(side="left")

        algo_frame = ttk.LabelFrame(self.tab_cmp, text="Perbandingan 4 Algoritma pada Peta Aktif", padding=6)
        algo_frame.pack(fill="x", pady=(0, 8))
        cmp_cols = ("algo", "heur", "status", "steps", "cost", "exp", "front", "ms", "opt")
        self.cmp_tree = ttk.Treeview(algo_frame, columns=cmp_cols, show="headings", height=5)
        for cid, cname, cw in [
            ("algo", "Algoritma", 215),
            ("heur", "Heuristik", 95),
            ("status", "Status Rute", 110),
            ("steps", "Langkah", 84),
            ("cost", "Total Biaya", 105),
            ("exp", "Simpul", 84),
            ("front", "Peak Frontier", 118),
            ("ms", "Waktu (ms)", 105),
            ("opt", "Optimal?", 115),
        ]:
            self.cmp_tree.heading(cid, text=cname)
            self.cmp_tree.column(cid, width=cw, stretch=(cid == "algo"), anchor="w" if cid == "algo" else "center")
        self.cmp_tree.pack(fill="x")

        bottom = ttk.Frame(self.tab_cmp)
        bottom.pack(fill="both", expand=True)
        bottom.columnconfigure(0, weight=7, uniform="cmpbot")
        bottom.columnconfigure(1, weight=5, uniform="cmpbot")
        bottom.rowconfigure(0, weight=1)

        heur_frame = ttk.LabelFrame(bottom, text="Perbandingan 3 Heuristik pada A*", padding=6)
        heur_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        heur_cols = ("heur", "admiss", "steps", "cost", "exp", "opt")
        self.heur_tree = ttk.Treeview(heur_frame, columns=heur_cols, show="headings", height=6)
        for cid, cname, cw in [
            ("heur", "Heuristik", 105),
            ("admiss", "Status Admisibilitas", 215),
            ("steps", "Langkah", 82),
            ("cost", "Total Biaya", 102),
            ("exp", "Simpul", 80),
            ("opt", "Optimal?", 102),
        ]:
            self.heur_tree.heading(cid, text=cname)
            self.heur_tree.column(cid, width=cw, stretch=(cid == "admiss"), anchor="w" if cid in ("heur", "admiss") else "center")
        self.heur_tree.pack(fill="both", expand=True)

        summary_frame = ttk.LabelFrame(bottom, text="Ringkasan & Catatan Analisis", padding=6)
        summary_frame.grid(row=0, column=1, sticky="nsew")
        self.txt_cmp_summary = self._make_readonly_text(summary_frame, font=("Consolas", 9))
        self._set_text(
            self.txt_cmp_summary,
            "Klik 'Bandingkan Semua Algoritma' untuk membandingkan A*, Dijkstra, Greedy BFS, dan BFS beserta tiga heuristik.",
        )

    # ============================================================== TAB 3: PANDUAN & INFO
    def _build_guide_tab(self) -> None:
        self.tab_guide.columnconfigure(0, weight=5, uniform="guidecol")
        self.tab_guide.columnconfigure(1, weight=6, uniform="guidecol")
        self.tab_guide.rowconfigure(0, weight=1)

        left_box = ttk.LabelFrame(self.tab_guide, text="Tentang Aplikasi & Cara Menggunakan", padding=6)
        left_box.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        txt_guide = self._make_readonly_text(left_box, font=("Consolas", 9))
        self._set_text(
            txt_guide,
            "PERENCANAAN RUTE AMBULANS DARURAT KOTA\n"
            "Kategori B - Intelligent Search\n\n"
            "Fungsi Aplikasi:\n"
            "Aplikasi menentukan rute tempuh paling efisien bagi unit Ambulans (A) "
            "menuju IGD Rumah Sakit (H) di atas jaringan jalan kota grid 2D berbobot "
            "(10x10 sampai 25x25) menggunakan algoritma A*, Dijkstra, Greedy BFS, dan BFS.\n\n"
            "Cara Menggunakan:\n"
            "1. Buka tab 'Simulasi Rute', pilih skenario uji (TC-01 s.d. TC-06) "
            "atau masukkan ukuran baris serta kolom lalu klik 'Terapkan'.\n"
            "2. Gunakan 'Kuas Edit Peta Jalan' untuk menambah Blok Gedung/Tutup, "
            "Macet Sedang (3), Macet Parah/Banjir (5), atau memindahkan Titik A dan H.\n"
            "3. Pilih algoritma, fungsi heuristik (Manhattan, Euclidean, atau Octile), "
            "dan aktifkan '8-Arah' bila simpang serong diperbolehkan.\n"
            "4. Klik 'Jalankan' untuk memutar animasi pencarian dan melihat rute garis "
            "biru sirene beserta log nilai g(n), h(n), f(n) dan keterbatasan metode.\n"
            "5. Arahkan kursor ke sel peta untuk memeriksa bobot jalan serta nilai g/h/f "
            "simpul pada Inspektor Sel.\n"
            "6. Buka tab 'Perbandingan Algoritma' untuk membandingkan keempat metode "
            "dan tiga heuristik sekaligus serta mengekspor hasilnya ke berkas CSV.\n\n"
            "Keterbatasan Prototipe:\n"
            "- Kondisi lalu lintas dimodelkan statis selama satu kali pencarian.\n"
            "- Simulasi berfokus pada pergerakan satu unit ambulans (single-agent).\n"
            "- Ukuran grid dibatasi 10x10 hingga 25x25 dan mode 8-arah bebas corner-cutting.",
        )

        right_col = ttk.Frame(self.tab_guide)
        right_col.grid(row=0, column=1, sticky="nsew")
        right_col.rowconfigure(0, weight=2)
        right_col.rowconfigure(1, weight=3)
        right_col.columnconfigure(0, weight=1)

        weight_box = ttk.LabelFrame(right_col, text="Model Bobot Waktu Tempuh Jalan Kota", padding=6)
        weight_box.grid(row=0, column=0, sticky="nsew", pady=(0, 8))
        wt_tree = ttk.Treeview(weight_box, columns=("kondisi", "bobot", "arti"), show="headings", height=4)
        for cid, cname, cw in [
            ("kondisi", "Kondisi Jalan", 185),
            ("bobot", "Bobot", 90),
            ("arti", "Arti dalam Studi Kasus", 340),
        ]:
            wt_tree.heading(cid, text=cname)
            wt_tree.column(cid, width=cw, stretch=(cid == "arti"), anchor="center" if cid == "bobot" else "w")
        for row in [
            ("Jalan Lancar", "1.0", "Ruas jalan lengang berkecepatan normal."),
            ("Macet Sedang", "3.0", "Lalu lintas padat; laju ambulans melambat."),
            ("Macet Parah / Banjir", "5.0", "Macet total atau genangan tinggi."),
            ("Blok Gedung / Tutup", "Terblokir", "Blok bangunan atau ruas jalan ditutup penuh."),
        ]:
            wt_tree.insert("", "end", values=row)
        wt_tree.pack(fill="both", expand=True)

        algo_info_box = ttk.LabelFrame(right_col, text="Ringkasan Algoritma & Heuristik", padding=6)
        algo_info_box.grid(row=1, column=0, sticky="nsew")
        txt_algo = self._make_readonly_text(algo_info_box, font=("Consolas", 9))
        self._set_text(
            txt_algo,
            "Algoritma Pencarian:\n"
            "- A*: f(n) = g(n) + h(n). Menjamin biaya waktu tercepat bila h(n) admissible.\n"
            "- Dijkstra: f(n) = g(n) tanpa heuristik. Selalu optimal namun meluas merata.\n"
            "- Greedy BFS: f(n) = h(n). Cepat mengarah ke RS, tetapi rawan menerobos macet parah.\n"
            "- BFS: Antrean FIFO berdasarkan jumlah langkah minimum tanpa membaca bobot macet.\n\n"
            "Fungsi Heuristik h(n):\n"
            "- Manhattan: |dr| + |dc| (admissible khusus gerak 4-arah).\n"
            "- Euclidean: sqrt(dr^2 + dc^2) (admissible pada 4-arah maupun 8-arah).\n"
            "- Octile   : (dr + dc) + (sqrt(2) - 2)*min(dr, dc) (batas bawah ketat di 8-arah).\n\n"
            "Biaya Perpindahan:\n"
            "- Gerak ortogonal: 1.0 x bobot kondisi jalan tujuan.\n"
            "- Gerak diagonal : 1.414 x bobot jalan tujuan (tidak menembus sudut blok gedung).",
        )

    # ============================================================== HELPERS
    def _make_readonly_text(self, parent: tk.Widget, font: tuple) -> tk.Text:
        wrap = ttk.Frame(parent)
        wrap.pack(fill="both", expand=True)
        txt = tk.Text(wrap, wrap="word", font=font, height=8, width=30, state="disabled", relief="flat", borderwidth=0)
        sb = ttk.Scrollbar(wrap, orient="vertical", command=txt.yview)
        txt.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        txt.pack(side="left", fill="both", expand=True)
        return txt

    def _set_text(self, widget: tk.Text, content: str) -> None:
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", content)
        widget.configure(state="disabled")

    def _algo_key(self) -> str:
        sel = self.var_algo_label.get()
        for key, lbl in ALGO_OPTIONS:
            if lbl == sel:
                return key
        return "astar"

    def _on_preset_selected(self, _evt=None) -> None:
        chosen = self.var_preset.get()
        for sc in self.scenarios:
            if sc["name"] == chosen:
                self.load_scenario_by_id(sc["id"])
                return

    def load_scenario_by_id(self, scenario_id: str) -> None:
        sc = self.scenario_map.get(scenario_id)
        if not sc:
            return
        self._load_scenario_dict(sc)
        self.var_preset.set(sc["name"])

    def _load_scenario_dict(self, sc: dict[str, Any]) -> None:
        self._stop_anim()
        self.active_id = sc.get("id")
        self.rows = sc["rows"]
        self.cols = sc["cols"]
        self.cells = [row[:] for row in sc["cells"]]
        self.start = list(sc["start"])
        self.goal = list(sc["goal"])
        self.var_rows.set(str(self.rows))
        self.var_cols.set(str(self.cols))
        self.lbl_sc_title.configure(text=sc.get("name", "Peta Kota"))
        self.lbl_sc_desc.configure(text=sc.get("description", ""))
        self.compare_data = None
        self._clear_overlay()

    def _update_admissibility_ui(self) -> None:
        algo = self._algo_key()
        heur = self.var_heur.get()
        diag = self.var_diag.get()
        if algo == "dijkstra":
            note = "Admisibilitas: Dijkstra (h = 0), selalu optimal."
        elif algo == "bfs":
            note = "Admisibilitas: BFS memakai FIFO tanpa bobot kemacetan."
        elif algo == "greedy":
            note = "Admisibilitas: Greedy BFS memakai h(n) saja (tidak menjamin optimal)."
        else:
            adm = check_admissibility(heur, diag)
            note = f"{adm['status']}: {adm['message']}"
        self._admiss_note = note
        if not self.result:
            self.var_status_bar.set(f"Siap dijalankan. | {note}")

    # ============================================================== CANVAS
    def _draw_grid(self) -> None:
        self.canvas.delete("all")
        if not self.cells:
            return
        max_w, max_h = 740, 420
        self.pad_px = 18
        self.cell_px = max(14, min(29, (max_w - 2 * self.pad_px) // self.cols, (max_h - 2 * self.pad_px) // self.rows))
        w = self.pad_px * 2 + self.cols * self.cell_px
        h = self.pad_px * 2 + self.rows * self.cell_px
        self.canvas.configure(width=w, height=h)

        s = self.cell_px
        axis_font = ("Consolas", 7 if s < 20 else 8)
        for c in range(self.cols):
            self.canvas.create_text(self.pad_px + c * s + s / 2, self.pad_px / 2, text=str(c), font=axis_font, fill="#475569")
        for r in range(self.rows):
            self.canvas.create_text(self.pad_px / 2, self.pad_px + r * s + s / 2, text=str(r), font=axis_font, fill="#475569")

        fills = {"road": "#ffffff", "traffic": "#fde68a", "flood": "#fecaca", "blocked": "#334155"}
        for r in range(self.rows):
            for c in range(self.cols):
                x0 = self.pad_px + c * s
                y0 = self.pad_px + r * s
                x1, y1 = x0 + s, y0 + s
                t = self.cells[r][c]
                self.canvas.create_rectangle(x0, y0, x1, y1, fill=fills[t], outline="#cbd5e1")
                if t == "traffic":
                    self.canvas.create_text((x0 + x1) / 2, (y0 + y1) / 2, text="3", font=("Consolas", max(7, int(s * 0.4)), "bold"), fill="#92400e")
                elif t == "flood":
                    self.canvas.create_text((x0 + x1) / 2, (y0 + y1) / 2, text="5", font=("Consolas", max(7, int(s * 0.4)), "bold"), fill="#991b1b")

        if self.result:
            limit = min(self.anim_index, len(self.result["explored"]))
            for idx in range(limit):
                er, ec = self.result["explored"][idx]["node"]
                if [er, ec] in (self.start, self.goal):
                    continue
                x0 = self.pad_px + ec * s + 2
                y0 = self.pad_px + er * s + 2
                self.canvas.create_rectangle(x0, y0, x0 + s - 4, y0 + s - 4, fill="#e0f2fe", outline="#93c5fd")
                et = self.cells[er][ec]
                if et in ("traffic", "flood"):
                    wt = "3" if et == "traffic" else "5"
                    fg = "#92400e" if et == "traffic" else "#991b1b"
                    self.canvas.create_text(x0 + (s - 4) / 2, y0 + (s - 4) / 2, text=wt, font=("Consolas", max(7, int(s * 0.36)), "bold"), fill=fg)

            if self.result["found"] and limit >= len(self.result["explored"]) and len(self.result["path"]) > 1:
                pts: list[float] = []
                for pr, pc in self.result["path"]:
                    pts.extend([self.pad_px + pc * s + s / 2, self.pad_px + pr * s + s / 2])
                self.canvas.create_line(*pts, fill="#1d4ed8", width=max(3, s * 0.18), capstyle="round", joinstyle="round")
                rad = max(2.2, s * 0.10)
                for pr, pc in self.result["path"]:
                    cx = self.pad_px + pc * s + s / 2
                    cy = self.pad_px + pr * s + s / 2
                    self.canvas.create_oval(cx - rad, cy - rad, cx + rad, cy + rad, fill="#1e3a8a", outline="")

        self._draw_marker(self.start[0], self.start[1], "A", "#dc2626")
        self._draw_marker(self.goal[0], self.goal[1], "H", "#059669")

    def _draw_marker(self, r: int, c: int, label: str, bg: str) -> None:
        s = self.cell_px
        pad = max(2, int(s * 0.10))
        x0 = self.pad_px + c * s + pad
        y0 = self.pad_px + r * s + pad
        self.canvas.create_rectangle(x0, y0, x0 + s - 2 * pad, y0 + s - 2 * pad, fill=bg, outline="")
        self.canvas.create_text(
            self.pad_px + c * s + s / 2,
            self.pad_px + r * s + s / 2,
            text=label,
            fill="#ffffff",
            font=("Segoe UI", max(8, int(s * 0.44)), "bold"),
        )

    def _event_to_cell(self, event) -> list[int] | None:
        c = int((event.x - self.pad_px) // self.cell_px)
        r = int((event.y - self.pad_px) // self.cell_px)
        if 0 <= r < self.rows and 0 <= c < self.cols:
            return [r, c]
        return None

    def _on_canvas_down(self, event) -> None:
        coord = self._event_to_cell(event)
        if coord:
            self._paint_at(coord[0], coord[1])

    def _on_canvas_drag(self, event) -> None:
        if self.var_brush.get() in ("start", "goal"):
            return
        coord = self._event_to_cell(event)
        if coord:
            self._paint_at(coord[0], coord[1])

    def _on_canvas_hover(self, event) -> None:
        self._update_inspector(self._event_to_cell(event))

    def _paint_at(self, r: int, c: int) -> None:
        brush = self.var_brush.get()
        if brush == "start":
            if [r, c] == self.goal:
                messagebox.showwarning("Koordinat Bentrok", "Titik Ambulans (A) dan IGD Rumah Sakit (H) tidak boleh sama.")
                return
            self.start = [r, c]
            if self.cells[r][c] == "blocked":
                self.cells[r][c] = "road"
        elif brush == "goal":
            if [r, c] == self.start:
                messagebox.showwarning("Koordinat Bentrok", "IGD Rumah Sakit (H) dan Titik Ambulans (A) tidak boleh sama.")
                return
            self.goal = [r, c]
            if self.cells[r][c] == "blocked":
                self.cells[r][c] = "road"
        else:
            if ([r, c] == self.start or [r, c] == self.goal) and brush == "blocked":
                messagebox.showwarning("Tidak Diizinkan", "Blok gedung tidak boleh menimpa Titik Ambulans atau Rumah Sakit.")
                return
            self.cells[r][c] = brush
        self._clear_overlay()

    def _update_inspector(self, coord: list[int] | None) -> None:
        if not coord:
            self.lbl_inspector.configure(
                text="Inspektor Sel: arahkan kursor ke persimpangan peta untuk melihat bobot dan g(n), h(n), f(n)."
            )
            return
        r, c = coord
        terrain = self.cells[r][c]
        label = TERRAIN_LABELS.get(terrain, terrain)
        cost = TERRAIN_COSTS.get(terrain)
        cost_txt = f"bobot {cost:.1f}" if cost is not None else "terblokir"
        st = self.explored_map.get(f"{r},{c}")
        if st:
            parent = f"[{st['parent'][0]},{st['parent'][1]}]" if st["parent"] else "-"
            txt = (
                f"Sel [{r},{c}] | {label} ({cost_txt}) | #{st['order']} "
                f"g={st['g']:.2f} h={st['h']:.2f} f={st['f']:.2f} | Parent {parent}"
            )
        else:
            txt = f"Sel [{r},{c}] | {label} ({cost_txt}) | Belum dieksplorasi"
        self.lbl_inspector.configure(text=txt)

    # ============================================================== GRID ACTIONS
    def _apply_grid_size(self) -> None:
        try:
            r = int(self.var_rows.get().strip())
            c = int(self.var_cols.get().strip())
        except ValueError:
            messagebox.showerror("Input Tidak Valid", "Baris dan Kolom harus berupa bilangan bulat.")
            return
        if not (MIN_GRID <= r <= MAX_GRID) or not (MIN_GRID <= c <= MAX_GRID):
            messagebox.showerror("Ukuran Di Luar Batas", f"Ukuran peta harus antara {MIN_GRID}x{MIN_GRID} dan {MAX_GRID}x{MAX_GRID}.")
            return
        self._stop_anim()
        self.active_id = None
        self.rows, self.cols = r, c
        self.cells = [["road" for _ in range(c)] for _ in range(r)]
        self.start = [1, 1]
        self.goal = [r - 2, c - 2]
        self.lbl_sc_title.configure(text=f"Peta Kota Kustom ({r}x{c})")
        self.lbl_sc_desc.configure(text="Peta kustom kosong. Gunakan Kuas Edit Peta Jalan untuk menambahkan hambatan dan kemacetan.")
        self._clear_overlay()

    def _random_grid(self) -> None:
        try:
            r = max(MIN_GRID, min(MAX_GRID, int(self.var_rows.get().strip())))
            c = max(MIN_GRID, min(MAX_GRID, int(self.var_cols.get().strip())))
        except ValueError:
            r, c = self.rows, self.cols
        seed = int(time.time() * 1000) % 100000
        self._load_scenario_dict(generate_random_city(r, c, obstacle_ratio=0.22, seed=seed))

    def _clear_grid(self) -> None:
        self._stop_anim()
        self.cells = [["road" for _ in range(self.cols)] for _ in range(self.rows)]
        self._clear_overlay()

    def _reset_active_scenario(self) -> None:
        if self.active_id and self.active_id in self.scenario_map:
            self.load_scenario_by_id(self.active_id)
        elif self.scenarios:
            self.load_scenario_by_id(self.scenarios[0]["id"])

    def _clear_overlay(self) -> None:
        self._stop_anim()
        self.result = None
        self.explored_map = {}
        self.anim_index = 0
        self.btn_pause.configure(state="disabled", text="Jeda")
        self.btn_step.configure(state="disabled")
        self._set_text(
            self.txt_result,
            "Belum ada hasil pencarian.\n\n"
            "Pilih skenario peta kota, atur algoritma dan heuristik, lalu klik 'Jalankan' untuk melihat ringkasan rute ambulans, "
            "penjelasan penalaran, keterbatasan metode, dan sampel jejak g(n), h(n), f(n).",
        )
        self._update_admissibility_ui()
        self._update_inspector(None)
        self._draw_grid()

    # ============================================================== SEARCH & PLAYBACK
    def _validated_grid(self):
        return validate_grid_config(
            rows=self.rows,
            cols=self.cols,
            cells=self.cells,
            start=self.start,
            goal=self.goal,
            algorithm=self._algo_key(),
            heuristic=self.var_heur.get(),
            allow_diagonal=self.var_diag.get(),
        )

    def _format_result_text(self, res: dict[str, Any]) -> str:
        mode = "8-arah (diagonal)" if res["allow_diagonal"] else "4-arah (ortogonal)"
        heur = res["heuristic"] or "-"
        status = "Rute ditemukan" if res["found"] else "Akses IGD terputus"
        cost = f"{res['total_cost']:.2f}" if res["total_cost"] is not None else "N/A"
        lines = [
            f"Algoritma     : {res['algorithm_label']}",
            f"Heuristik     : {heur} ({res['admissibility']['status']})",
            f"Mode Gerak    : {mode}",
            f"Status        : {status}",
            f"Asal A -> RS H: [{self.start[0]},{self.start[1]}] -> [{self.goal[0]},{self.goal[1]}]",
            f"Jumlah Langkah: {res['path_steps'] if res['found'] else 0}",
            f"Total Biaya   : {cost}",
            f"Simpul Diuji  : {res['expanded_count']}",
            f"Peak Frontier : {res['peak_frontier']}",
            f"Waktu         : {res['runtime_ms']:.2f} ms",
            "",
            "Penjelasan Penalaran:",
            res["explanation"],
            "",
            "Keterbatasan Algoritma:",
            res["limitation"],
            "",
            "Jejak Evaluasi Simpul (# | Simpul | g | h | f | Catatan):",
        ]
        for row in res["trace"]:
            g_s = "-" if row["g"] is None else f"{row['g']:.1f}"
            h_s = "-" if row["h"] is None else f"{row['h']:.1f}"
            f_s = "-" if row["f"] is None else f"{row['f']:.1f}"
            nd = f"[{row['node'][0]},{row['node'][1]}]"
            lines.append(f"  #{row['order']:<3} {nd:<7} g={g_s:<5} h={h_s:<5} f={f_s:<5} {row['note']}")
        return "\n".join(lines)

    def run_single(self, instant: bool = False) -> None:
        self._stop_anim()
        try:
            grid, algo, heur, diag = self._validated_grid()
        except ValueError as exc:
            messagebox.showerror("Konfigurasi Tidak Sah", str(exc))
            return

        res = run_search(grid, algorithm=algo, heuristic=heur, allow_diagonal=diag)
        self.result = res
        self.explored_map = {f"{s['node'][0]},{s['node'][1]}": s for s in res["explored"]}
        self._set_text(self.txt_result, self._format_result_text(res))

        if instant or not self.var_anim.get() or not res["explored"]:
            self._finish_playback()
        else:
            self.anim_index = 0
            self.is_playing = True
            self.is_paused = False
            self.btn_pause.configure(state="normal", text="Jeda")
            self.btn_step.configure(state="disabled")
            self._tick_anim()

    def _tick_anim(self) -> None:
        if not self.result or not self.is_playing or self.is_paused:
            return
        total = len(self.result["explored"])
        if self.anim_index >= total:
            self._finish_playback()
            return
        self.anim_index += 1
        self.var_status_bar.set(f"Memutar animasi: ekspansi simpul {self.anim_index} / {total}...")
        self._draw_grid()
        delay = max(8, int(145 - self.var_speed.get() * 1.3))
        self.anim_job = self.root.after(delay, self._tick_anim)

    def _finish_playback(self) -> None:
        if not self.result:
            return
        self._stop_anim()
        self.anim_index = len(self.result["explored"])
        if self.result["found"]:
            self.var_status_bar.set(
                f"Rute ditemukan: {self.result['path_steps']} langkah, biaya {self.result['total_cost']:.2f}, "
                f"{self.result['expanded_count']} simpul ({self.result['runtime_ms']:.2f} ms) | Status: {self.result['admissibility']['status']}"
            )
        else:
            self.var_status_bar.set(
                f"Jalur buntu: IGD tidak dapat dijangkau setelah {self.result['expanded_count']} simpul | Status: {self.result['admissibility']['status']}"
            )
        self.btn_pause.configure(state="disabled", text="Jeda")
        self.btn_step.configure(state="disabled")
        self._draw_grid()

    def _toggle_pause(self) -> None:
        if not self.is_playing:
            return
        self.is_paused = not self.is_paused
        if self.is_paused:
            if self.anim_job:
                self.root.after_cancel(self.anim_job)
                self.anim_job = None
            self.btn_pause.configure(text="Lanjut")
            self.btn_step.configure(state="normal")
        else:
            self.btn_pause.configure(text="Jeda")
            self.btn_step.configure(state="disabled")
            self._tick_anim()

    def _step_once(self) -> None:
        if not self.result or not self.is_paused:
            return
        total = len(self.result["explored"])
        if self.anim_index < total:
            self.anim_index += 1
            self.var_status_bar.set(f"Langkah jeda: simpul {self.anim_index} / {total}")
            self._draw_grid()
        if self.anim_index >= total:
            self._finish_playback()

    def _stop_anim(self) -> None:
        if self.anim_job:
            self.root.after_cancel(self.anim_job)
            self.anim_job = None
        self.is_playing = False
        self.is_paused = False

    # ============================================================== COMPARISON
    def run_comparison(self) -> None:
        try:
            grid, _, heur, diag = self._validated_grid()
        except ValueError as exc:
            messagebox.showerror("Konfigurasi Tidak Sah", str(exc))
            return

        cmp = compare_algorithms(grid, heuristic=heur, allow_diagonal=diag)
        heurs = compare_heuristics(grid, allow_diagonal=diag)
        self.compare_data = {"comparison": cmp, "heuristics": heurs}

        mode_txt = "8-arah diagonal" if diag else "4-arah ortogonal"
        sc_name = self.lbl_sc_title.cget("text")
        self.lbl_cmp_info.configure(text=f"Peta aktif: {sc_name} | Mode: {mode_txt} | Heuristik utama: {heur}")

        for item in self.cmp_tree.get_children():
            self.cmp_tree.delete(item)
        for row in cmp["algorithms"]:
            opt = "Sesuai (Buntu)" if not row["found"] else ("Optimal" if row["is_optimal"] else "Sub-optimal")
            self.cmp_tree.insert(
                "",
                "end",
                values=(
                    row["algorithm_label"],
                    row["heuristic"],
                    "Ditemukan" if row["found"] else "Terblokir",
                    row["path_steps"] if row["found"] else 0,
                    f"{row['total_cost']:.2f}" if row["total_cost"] is not None else "N/A",
                    row["expanded_count"],
                    row["peak_frontier"],
                    f"{row['runtime_ms']:.2f}",
                    opt,
                ),
            )

        for item in self.heur_tree.get_children():
            self.heur_tree.delete(item)
        for hr in heurs:
            self.heur_tree.insert(
                "",
                "end",
                values=(
                    hr["heuristic"].capitalize(),
                    hr["admissibility"]["status"],
                    hr["path_steps"] if hr["found"] else 0,
                    f"{hr['total_cost']:.2f}" if hr["total_cost"] is not None else "N/A",
                    hr["expanded_count"],
                    "Optimal" if hr["is_optimal"] else "Sub-optimal",
                ),
            )

        self._set_text(
            self.txt_cmp_summary,
            f"Ringkasan Evaluasi ({mode_txt}):\n"
            f"{cmp['summary']}\n\n"
            f"Penghematan Simpul A* vs Dijkstra : {cmp['astar_savings_vs_dijkstra_pct']}%\n"
            f"Penghematan Simpul A* vs BFS      : {cmp['astar_savings_vs_bfs_pct']}%\n\n"
            "Catatan Heuristik:\n"
            "- Pada mode 4-arah, Manhattan adalah batas bawah paling ketat dan admissible.\n"
            "- Pada mode 8-arah, gunakan Octile atau Euclidean; Manhattan berisiko tidak admissible.",
        )
        self.var_status_bar.set(f"Komparasi selesai pada {sc_name} ({mode_txt}).")

    def _export_csv(self) -> None:
        if not self.compare_data:
            self.run_comparison()
        if not self.compare_data:
            return
        dest = filedialog.asksaveasfilename(
            title="Simpan Hasil Perbandingan CSV",
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
            initialfile="hasil_komparasi_ambulans.csv",
        )
        if not dest:
            return
        export_comparison_csv(self.compare_data["comparison"], Path(dest))
        messagebox.showinfo("Berhasil", f"Hasil komparasi disimpan ke:\n{dest}")


def run() -> None:
    root = tk.Tk()
    AmbulanceApp(root)
    root.mainloop()
