"""Antarmuka desktop Tkinter orisinal untuk Navigator Robot Gudang Logistik (AGV)."""

from __future__ import annotations

import ctypes
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Any

from pathfinder import (
    TERRAIN_LABELS,
    check_admissibility,
    compare_algorithms,
    compare_heuristics,
    export_comparison_csv,
    generate_random_warehouse,
    load_scenarios,
    run_search,
    validate_grid_config,
)

# Palet warna modern bertema industri logistik
BG_APP = "#f1f5f9"
BG_CARD = "#ffffff"
BG_SOFT = "#f8fafc"
BG_HEADER = "#1e293b"
BORDER = "#cbd5e1"
TEXT_DARK = "#0f172a"
TEXT_MUTED = "#475569"
ACCENT = "#0f766e"
ACCENT_HOVER = "#115e59"
ORANGE_PATH = "#ea580c"

BRUSHES = [
    ("wall", "Rak / Dinding", "#334155", "#ffffff"),
    ("empty", "Lorong (1)", "#ffffff", "#0f172a"),
    ("busy", "Padat (3)", "#fde68a", "#78350f"),
    ("slow", "Bongkar (5)", "#fecaca", "#7f1d1d"),
    ("start", "Titik Asal (A)", "#059669", "#ffffff"),
    ("goal", "Tujuan (T)", "#2563eb", "#ffffff"),
]

ALGO_OPTIONS = [
    ("astar", "A* (A-Star): f = g + h"),
    ("dijkstra", "Dijkstra: f = g"),
    ("greedy", "Greedy BFS: f = h"),
    ("bfs", "BFS (Tanpa Bobot)"),
]
HEUR_OPTIONS = ["manhattan", "euclidean", "octile"]


class WarehouseApp:
    """Workbench Tkinter 3-tampilan untuk simulasi dan evaluasi rute AGV gudang."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        root.title("Navigator Robot Gudang Logistik (AGV) - Intelligent Search")
        root.configure(bg=BG_APP)
        root.geometry("1280x960")
        root.minsize(1160, 860)

        self._setup_style()

        self.scenarios = load_scenarios()
        self.scenario_map = {sc["id"]: sc for sc in self.scenarios}
        self.active_id: str | None = None
        self.rows = 15
        self.cols = 15
        self.cells: list[list[str]] = []
        self.start = [1, 1]
        self.goal = [13, 13]
        self.brush = "wall"

        self.result: dict[str, Any] | None = None
        self.explored_map: dict[str, dict[str, Any]] = {}
        self.compare_data: dict[str, Any] | None = None
        self.anim_index = 0
        self.is_playing = False
        self.is_paused = False
        self.anim_job: str | None = None

        self.cell_px = 24
        self.pad_px = 20

        self._build_header()
        self.content_wrap = tk.Frame(root, bg=BG_APP)
        self.content_wrap.pack(fill="both", expand=True, padx=12, pady=(8, 10))

        self.views: dict[str, tk.Frame] = {}
        self._build_sim_view()
        self._build_compare_view()
        self._build_guide_view()

        if self.scenarios:
            self.load_scenario_by_id(self.scenarios[0]["id"])
        self._update_admissibility_ui()
        self.show_view("sim")

    def _setup_style(self) -> None:
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("Treeview", font=("Segoe UI", 9), rowheight=22, background="#ffffff", fieldbackground="#ffffff")
        style.configure("Treeview.Heading", font=("Segoe UI", 9, "bold"), background="#e2e8f0", foreground=TEXT_DARK)
        style.configure("Trace.Treeview", font=("Segoe UI", 8), rowheight=20, background="#ffffff", fieldbackground="#ffffff")
        style.configure("Trace.Treeview.Heading", font=("Segoe UI", 8, "bold"), background="#e2e8f0", foreground=TEXT_DARK)
        style.configure("TCombobox", font=("Segoe UI", 9))

    # ============================================================== HEADER
    def _build_header(self) -> None:
        bar = tk.Frame(self.root, bg=BG_HEADER, height=66)
        bar.pack(fill="x")
        bar.pack_propagate(False)

        left = tk.Frame(bar, bg=BG_HEADER)
        left.pack(side="left", padx=14, pady=6)

        badge = tk.Label(left, text="AGV", bg=ACCENT, fg="#ffffff", font=("Consolas", 10, "bold"), padx=8, pady=4)
        badge.pack(side="left", padx=(0, 10))

        titles = tk.Frame(left, bg=BG_HEADER)
        titles.pack(side="left")
        tk.Label(
            titles,
            text="Navigator Robot Gudang Logistik (AGV)",
            bg=BG_HEADER,
            fg="#ffffff",
            font=("Segoe UI", 12, "bold"),
        ).pack(anchor="w")
        tk.Label(
            titles,
            text="Pencarian Jalur Berbobot: A*, Dijkstra, Greedy BFS, dan BFS (4-Arah & 8-Arah)",
            bg=BG_HEADER,
            fg="#94a3b8",
            font=("Segoe UI", 8),
        ).pack(anchor="w")

        nav = tk.Frame(bar, bg=BG_HEADER)
        nav.pack(side="right", padx=14)
        self.nav_btns: dict[str, tk.Button] = {}
        for key, label in [
            ("sim", "Peta & Simulasi"),
            ("compare", "Komparasi & Grafik"),
            ("guide", "Panduan"),
        ]:
            btn = tk.Button(
                nav,
                text=label,
                command=lambda k=key: self.show_view(k),
                bd=0,
                padx=12,
                pady=6,
                cursor="hand2",
                font=("Segoe UI", 9, "bold"),
            )
            btn.pack(side="left", padx=4)
            self.nav_btns[key] = btn

    def show_view(self, key: str) -> None:
        for k, frame in self.views.items():
            if k == key:
                frame.pack(fill="both", expand=True)
            else:
                frame.pack_forget()
        for k, btn in self.nav_btns.items():
            active = k == key
            btn.configure(
                bg=ACCENT if active else "#334155",
                fg="#ffffff" if active else "#e2e8f0",
                activebackground=ACCENT_HOVER if active else "#475569",
                activeforeground="#ffffff",
            )
        if key == "compare" and self.compare_data is not None:
            self.root.after(40, self._redraw_compare_charts)

    # ============================================================== VIEW 1: SIMULASI
    def _build_sim_view(self) -> None:
        view = tk.Frame(self.content_wrap, bg=BG_APP)
        self.views["sim"] = view

        # Sidebar Kiri (Kontrol)
        sidebar = tk.Frame(view, bg=BG_CARD, width=320, highlightbackground=BORDER, highlightthickness=1)
        sidebar.pack(side="left", fill="y", padx=(0, 10))
        sidebar.pack_propagate(False)

        pad = tk.Frame(sidebar, bg=BG_CARD)
        pad.pack(fill="both", expand=True, padx=12, pady=10)

        self._section_label(pad, "1. Skenario & Ukuran Gudang")
        self.var_preset = tk.StringVar()
        preset_names = [sc["name"] for sc in self.scenarios]
        self.cmb_preset = ttk.Combobox(pad, textvariable=self.var_preset, values=preset_names, state="readonly")
        self.cmb_preset.pack(fill="x", pady=(2, 6))
        self.cmb_preset.bind("<<ComboboxSelected>>", self._on_preset_selected)

        dim_row = tk.Frame(pad, bg=BG_CARD)
        dim_row.pack(fill="x", pady=(0, 6))
        tk.Label(dim_row, text="Baris:", bg=BG_CARD, fg=TEXT_DARK, font=("Segoe UI", 8)).pack(side="left")
        self.var_rows = tk.StringVar(value="15")
        tk.Entry(dim_row, textvariable=self.var_rows, width=4, relief="solid", bd=1, justify="center").pack(side="left", padx=(3, 8))
        tk.Label(dim_row, text="Kolom:", bg=BG_CARD, fg=TEXT_DARK, font=("Segoe UI", 8)).pack(side="left")
        self.var_cols = tk.StringVar(value="15")
        tk.Entry(dim_row, textvariable=self.var_cols, width=4, relief="solid", bd=1, justify="center").pack(side="left", padx=(3, 8))
        self._flat_btn(dim_row, "Ubah", self._apply_resize, bg="#e2e8f0", fg=TEXT_DARK, padx=8, pady=2).pack(side="left")

        map_btns = tk.Frame(pad, bg=BG_CARD)
        map_btns.pack(fill="x", pady=(0, 8))
        self._flat_btn(map_btns, "Peta Acak", self._create_random_map, bg="#e2e8f0", fg=TEXT_DARK).pack(side="left", expand=True, fill="x", padx=(0, 3))
        self._flat_btn(map_btns, "Kosongkan", self._clear_walls, bg="#e2e8f0", fg=TEXT_DARK).pack(side="left", expand=True, fill="x", padx=(3, 0))

        self._section_label(pad, "2. Kuas Editor Peta")
        brush_grid = tk.Frame(pad, bg=BG_CARD)
        brush_grid.pack(fill="x", pady=(2, 8))
        brush_grid.columnconfigure((0, 1), weight=1)
        self.brush_btns: dict[str, tk.Button] = {}
        for idx, (bkey, blabel, bbg, bfg) in enumerate(BRUSHES):
            btn = tk.Button(
                brush_grid,
                text=blabel,
                command=lambda k=bkey: self._select_brush(k),
                bg=bbg,
                fg=bfg,
                font=("Segoe UI", 8, "bold"),
                relief="solid",
                bd=1,
                pady=4,
                cursor="hand2",
            )
            btn.grid(row=idx // 2, column=idx % 2, sticky="ew", padx=2, pady=2)
            self.brush_btns[bkey] = btn
        self._select_brush("wall")

        self._section_label(pad, "3. Metode Penalaran AI")
        tk.Label(pad, text="Algoritma Pencarian", bg=BG_CARD, fg=TEXT_MUTED, font=("Segoe UI", 8)).pack(anchor="w")
        self.var_algo_label = tk.StringVar(value=ALGO_OPTIONS[0][1])
        self.cmb_algo = ttk.Combobox(
            pad,
            textvariable=self.var_algo_label,
            values=[lbl for _, lbl in ALGO_OPTIONS],
            state="readonly",
        )
        self.cmb_algo.pack(fill="x", pady=(1, 6))
        self.cmb_algo.bind("<<ComboboxSelected>>", lambda _e: self._update_admissibility_ui())

        tk.Label(pad, text="Fungsi Heuristik h(n)", bg=BG_CARD, fg=TEXT_MUTED, font=("Segoe UI", 8)).pack(anchor="w")
        self.var_heur = tk.StringVar(value="manhattan")
        self.cmb_heur = ttk.Combobox(pad, textvariable=self.var_heur, values=HEUR_OPTIONS, state="readonly")
        self.cmb_heur.pack(fill="x", pady=(1, 6))
        self.cmb_heur.bind("<<ComboboxSelected>>", lambda _e: self._update_admissibility_ui())

        self.var_diag = tk.BooleanVar(value=False)
        tk.Checkbutton(
            pad,
            text="Izinkan gerak 8-arah (diagonal)",
            variable=self.var_diag,
            command=self._update_admissibility_ui,
            bg=BG_CARD,
            fg=TEXT_DARK,
            activebackground=BG_CARD,
            font=("Segoe UI", 8, "bold"),
        ).pack(anchor="w", pady=(0, 6))

        self.lbl_admiss = tk.Label(
            pad,
            text="",
            wraplength=284,
            justify="left",
            font=("Segoe UI", 8),
            padx=8,
            pady=6,
            relief="solid",
            bd=1,
        )
        self.lbl_admiss.pack(fill="x", pady=(0, 8))

        self._section_label(pad, "4. Pemutaran Animasi")
        anim_row = tk.Frame(pad, bg=BG_CARD)
        anim_row.pack(fill="x")
        self.var_anim = tk.BooleanVar(value=True)
        tk.Checkbutton(
            anim_row,
            text="Animasi",
            variable=self.var_anim,
            bg=BG_CARD,
            fg=TEXT_DARK,
            activebackground=BG_CARD,
            font=("Segoe UI", 8),
        ).pack(side="left")
        self.var_speed = tk.IntVar(value=78)
        tk.Scale(
            anim_row,
            from_=10,
            to=100,
            orient="horizontal",
            variable=self.var_speed,
            showvalue=False,
            bg=BG_CARD,
            highlightthickness=0,
            length=135,
        ).pack(side="left", padx=6)
        self.lbl_speed = tk.Label(anim_row, text="78%", bg=BG_CARD, fg=TEXT_MUTED, font=("Consolas", 8))
        self.lbl_speed.pack(side="left")
        self.var_speed.trace_add("write", lambda *_: self.lbl_speed.configure(text=f"{self.var_speed.get()}%"))

        # Area Kanan (Peta + KPI + Penjelasan & Trace)
        main_col = tk.Frame(view, bg=BG_APP)
        main_col.pack(side="left", fill="both", expand=True)

        # Card Atas: Peta & Kontrol Pemutaran
        map_card = tk.Frame(main_col, bg=BG_CARD, highlightbackground=BORDER, highlightthickness=1)
        map_card.pack(fill="x", pady=(0, 6))

        top_head = tk.Frame(map_card, bg=BG_CARD)
        top_head.pack(fill="x", padx=12, pady=(8, 4))
        self.lbl_sc_title = tk.Label(top_head, text="Peta Gudang", bg=BG_CARD, fg=TEXT_DARK, font=("Segoe UI", 11, "bold"))
        self.lbl_sc_title.pack(side="left")
        self.lbl_status = tk.Label(top_head, text="Siap dijalankan", bg="#e2e8f0", fg=TEXT_DARK, font=("Consolas", 8, "bold"), padx=8, pady=3)
        self.lbl_status.pack(side="right")

        self.lbl_sc_desc = tk.Label(
            map_card,
            text="",
            bg=BG_CARD,
            fg=TEXT_MUTED,
            font=("Segoe UI", 8),
            anchor="w",
            justify="left",
            wraplength=880,
        )
        self.lbl_sc_desc.pack(fill="x", padx=12)

        toolbar = tk.Frame(map_card, bg=BG_CARD)
        toolbar.pack(fill="x", padx=12, pady=6)
        self._flat_btn(toolbar, "Jalankan", lambda: self.run_single(False), bg=ACCENT, fg="#ffffff").pack(side="left", padx=(0, 4))
        self._flat_btn(toolbar, "Bandingkan Semua", self._jump_compare, bg="#1e293b", fg="#ffffff").pack(side="left", padx=(0, 4))
        self.btn_pause = self._flat_btn(toolbar, "Jeda", self._toggle_pause, bg="#e2e8f0", fg=TEXT_DARK)
        self.btn_pause.configure(state="disabled")
        self.btn_pause.pack(side="left", padx=(0, 4))
        self.btn_step = self._flat_btn(toolbar, "Langkah +1", self._step_once, bg="#e2e8f0", fg=TEXT_DARK)
        self.btn_step.configure(state="disabled")
        self.btn_step.pack(side="left", padx=(0, 4))
        self._flat_btn(toolbar, "Bersihkan Jalur", self._clear_overlay, bg="#e2e8f0", fg=TEXT_DARK).pack(side="left", padx=(0, 4))
        self._flat_btn(toolbar, "Reset Peta", self._reset_active_scenario, bg="#fee2e2", fg="#991b1b").pack(side="left")

        canvas_wrap = tk.Frame(map_card, bg=BG_SOFT, highlightbackground=BORDER, highlightthickness=1)
        canvas_wrap.pack(fill="x", padx=12)
        self.canvas = tk.Canvas(canvas_wrap, bg=BG_SOFT, highlightthickness=0, width=520, height=320, cursor="crosshair")
        self.canvas.pack(anchor="center", pady=4)
        self.canvas.bind("<Button-1>", self._on_canvas_down)
        self.canvas.bind("<B1-Motion>", self._on_canvas_drag)
        self.canvas.bind("<Motion>", self._on_canvas_hover)
        self.canvas.bind("<Leave>", lambda _e: self._update_inspector(None))

        leg = tk.Frame(map_card, bg=BG_CARD)
        leg.pack(fill="x", padx=12, pady=(4, 2))
        for col, lbl in [
            ("#059669", "Asal (A)"),
            ("#2563eb", "Tujuan (T)"),
            ("#ffffff", "Lorong (1)"),
            ("#fde68a", "Padat (3)"),
            ("#fecaca", "Bongkar (5)"),
            ("#334155", "Rak/Dinding"),
            ("#bae6fd", "Dieksplorasi"),
            (ORANGE_PATH, "Rute"),
        ]:
            tk.Label(leg, bg=col, width=2, relief="solid", bd=1).pack(side="left", padx=(0, 3))
            tk.Label(leg, text=lbl, bg=BG_CARD, fg=TEXT_MUTED, font=("Segoe UI", 8)).pack(side="left", padx=(0, 8))

        self.lbl_inspector = tk.Label(
            map_card,
            text="Inspektor Sel: arahkan kursor ke petak peta untuk melihat bobot medan dan nilai g(n), h(n), f(n).",
            bg=BG_SOFT,
            fg=TEXT_DARK,
            font=("Consolas", 8),
            anchor="w",
            padx=8,
            pady=4,
            relief="solid",
            bd=1,
        )
        self.lbl_inspector.pack(fill="x", padx=12, pady=(2, 8))

        # Card Bawah: KPI + Penjelasan + Trace
        bottom_card = tk.Frame(main_col, bg=BG_CARD, highlightbackground=BORDER, highlightthickness=1)
        bottom_card.pack(fill="both", expand=True)

        kpi_row = tk.Frame(bottom_card, bg=BG_CARD)
        kpi_row.pack(fill="x", padx=12, pady=(8, 6))
        kpi_row.columnconfigure((0, 1, 2, 3), weight=1)
        self.kpi_vars: dict[str, tk.StringVar] = {}
        for idx, (k, title) in enumerate([
            ("cost", "Total Biaya Medan"),
            ("steps", "Jumlah Langkah"),
            ("expanded", "Simpul Dieksplorasi"),
            ("runtime", "Waktu Komputasi"),
        ]):
            tile = tk.Frame(kpi_row, bg=BG_SOFT, highlightbackground=BORDER, highlightthickness=1)
            tile.grid(row=0, column=idx, sticky="ew", padx=(0 if idx == 0 else 4, 0 if idx == 3 else 4))
            tk.Label(tile, text=title, bg=BG_SOFT, fg=TEXT_MUTED, font=("Segoe UI", 8)).pack(anchor="w", padx=8, pady=(4, 0))
            var = tk.StringVar(value="-")
            tk.Label(tile, textvariable=var, bg=BG_SOFT, fg=TEXT_DARK, font=("Consolas", 12, "bold")).pack(anchor="w", padx=8, pady=(0, 4))
            self.kpi_vars[k] = var

        split = tk.Frame(bottom_card, bg=BG_CARD)
        split.pack(fill="both", expand=True, padx=12, pady=(0, 8))
        split.columnconfigure(0, weight=5, uniform="simbot")
        split.columnconfigure(1, weight=6, uniform="simbot")
        split.rowconfigure(0, weight=1)

        left_exp = tk.Frame(split, bg=BG_SOFT, highlightbackground=BORDER, highlightthickness=1)
        left_exp.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        tk.Label(left_exp, text="Penjelasan & Keterbatasan Algoritma", bg=BG_SOFT, fg=TEXT_DARK, font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=8, pady=(4, 2))
        self.lbl_explain = tk.Label(
            left_exp,
            text="Pilih skenario dan klik Jalankan untuk melihat penjelasan penalaran jalur.",
            bg=BG_SOFT,
            fg=TEXT_MUTED,
            font=("Segoe UI", 8),
            justify="left",
            wraplength=365,
            anchor="nw",
        )
        self.lbl_explain.pack(fill="both", expand=True, padx=8, pady=(0, 6))

        right_trace = tk.Frame(split, bg=BG_CARD)
        right_trace.grid(row=0, column=1, sticky="nsew")
        cols = ("order", "node", "g", "h", "f", "note")
        self.trace_tree = ttk.Treeview(right_trace, columns=cols, show="headings", height=9, style="Trace.Treeview")
        for cid, cname, cw in [
            ("order", "#", 38),
            ("node", "Simpul", 64),
            ("g", "g(n)", 56),
            ("h", "h(n)", 56),
            ("f", "f(n)", 56),
            ("note", "Catatan", 210),
        ]:
            self.trace_tree.heading(cid, text=cname)
            self.trace_tree.column(cid, width=cw, stretch=(cid == "note"), anchor="w" if cid == "note" else "center")
        self.trace_tree.pack(fill="both", expand=True)

    # ============================================================== VIEW 2: KOMPARASI
    def _build_compare_view(self) -> None:
        view = tk.Frame(self.content_wrap, bg=BG_APP)
        self.views["compare"] = view

        card = tk.Frame(view, bg=BG_CARD, highlightbackground=BORDER, highlightthickness=1)
        card.pack(fill="both", expand=True)

        top = tk.Frame(card, bg=BG_CARD)
        top.pack(fill="x", padx=14, pady=(10, 6))
        titles = tk.Frame(top, bg=BG_CARD)
        titles.pack(side="left")
        tk.Label(titles, text="Perbandingan Kinerja Empat Algoritma & Variasi Heuristik", bg=BG_CARD, fg=TEXT_DARK, font=("Segoe UI", 11, "bold")).pack(anchor="w")
        tk.Label(titles, text="Menguji A*, Dijkstra, Greedy BFS, dan BFS pada peta aktif secara bersamaan.", bg=BG_CARD, fg=TEXT_MUTED, font=("Segoe UI", 8)).pack(anchor="w")

        btns = tk.Frame(top, bg=BG_CARD)
        btns.pack(side="right")
        self._flat_btn(btns, "Jalankan Komparasi", self.run_comparison, bg=ACCENT, fg="#ffffff").pack(side="left", padx=(0, 6))
        self._flat_btn(btns, "Ekspor CSV", self._export_csv, bg="#e2e8f0", fg=TEXT_DARK).pack(side="left")

        self.lbl_cmp_summary = tk.Label(
            card,
            text="Klik 'Jalankan Komparasi' untuk mengevaluasi keempat algoritma dan tiga heuristik.",
            bg="#eff6ff",
            fg="#1e3a8a",
            font=("Segoe UI", 9),
            justify="left",
            wraplength=1180,
            anchor="w",
            padx=10,
            pady=6,
            relief="solid",
            bd=1,
        )
        self.lbl_cmp_summary.pack(fill="x", padx=14, pady=(0, 8))

        cmp_cols = ("algo", "heur", "status", "steps", "cost", "exp", "front", "ms", "opt")
        self.cmp_tree = ttk.Treeview(card, columns=cmp_cols, show="headings", height=5)
        for cid, cname, cw in [
            ("algo", "Algoritma", 215),
            ("heur", "Heuristik", 95),
            ("status", "Status Rute", 100),
            ("steps", "Langkah", 80),
            ("cost", "Total Biaya", 100),
            ("exp", "Simpul Dieksplorasi", 168),
            ("front", "Peak Frontier", 112),
            ("ms", "Waktu (ms)", 95),
            ("opt", "Optimalitas", 145),
        ]:
            self.cmp_tree.heading(cid, text=cname)
            self.cmp_tree.column(cid, width=cw, anchor="w" if cid == "algo" else "center")
        self.cmp_tree.pack(fill="x", padx=14, pady=(0, 10))

        charts_row = tk.Frame(card, bg=BG_CARD)
        charts_row.pack(fill="both", expand=True, padx=14, pady=(0, 10))
        charts_row.columnconfigure((0, 1), weight=1)

        left_box = tk.Frame(charts_row, bg=BG_SOFT, highlightbackground=BORDER, highlightthickness=1)
        left_box.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        tk.Label(left_box, text="Grafik Jumlah Simpul Dieksplorasi (Lebih Rendah Lebih Terarah)", bg=BG_SOFT, fg=TEXT_DARK, font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=10, pady=(6, 2))
        self.chart_exp = tk.Canvas(left_box, bg=BG_SOFT, height=175, highlightthickness=0)
        self.chart_exp.pack(fill="both", expand=True, padx=8, pady=(0, 6))

        right_box = tk.Frame(charts_row, bg=BG_SOFT, highlightbackground=BORDER, highlightthickness=1)
        right_box.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        tk.Label(right_box, text="Grafik Total Biaya Medan (Hijau = Optimal, Merah = Sub-Optimal)", bg=BG_SOFT, fg=TEXT_DARK, font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=10, pady=(6, 2))
        self.chart_cost = tk.Canvas(right_box, bg=BG_SOFT, height=175, highlightthickness=0)
        self.chart_cost.pack(fill="both", expand=True, padx=8, pady=(0, 6))

        tk.Label(card, text="Perbandingan Tiga Fungsi Heuristik pada Algoritma A*", bg=BG_CARD, fg=TEXT_DARK, font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=14, pady=(0, 4))
        heur_cols = ("heur", "admiss", "status", "steps", "cost", "exp", "ms", "opt")
        self.heur_tree = ttk.Treeview(card, columns=heur_cols, show="headings", height=4)
        for cid, cname, cw in [
            ("heur", "Heuristik", 120),
            ("admiss", "Status Admisibilitas", 180),
            ("status", "Status Rute", 110),
            ("steps", "Langkah", 85),
            ("cost", "Total Biaya", 105),
            ("exp", "Simpul Dieksplorasi", 150),
            ("ms", "Waktu (ms)", 100),
            ("opt", "Optimalitas", 130),
        ]:
            self.heur_tree.heading(cid, text=cname)
            self.heur_tree.column(cid, width=cw, anchor="w" if cid in ("heur", "admiss") else "center")
        self.heur_tree.pack(fill="x", padx=14, pady=(0, 12))

    # ============================================================== VIEW 3: PANDUAN
    def _build_guide_view(self) -> None:
        view = tk.Frame(self.content_wrap, bg=BG_APP)
        self.views["guide"] = view
        view.columnconfigure((0, 1), weight=1, uniform="guide")
        view.rowconfigure(0, weight=1)

        left = tk.Frame(view, bg=BG_CARD, highlightbackground=BORDER, highlightthickness=1)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        lp = tk.Frame(left, bg=BG_CARD)
        lp.pack(fill="both", expand=True, padx=16, pady=14)

        tk.Label(lp, text="Tentang Studi Kasus AGV Gudang Logistik", bg=BG_CARD, fg=TEXT_DARK, font=("Segoe UI", 11, "bold"), anchor="w").pack(fill="x", anchor="w", pady=(0, 6))
        tk.Label(
            lp,
            text=(
                "Aplikasi ini mensimulasikan perencanaan lintasan robot pengangkut otomatis (Automated Guided Vehicle) "
                "di dalam gudang logistik berbasis grid 2D berbobot (10x10 hingga 25x25). Setiap petak memiliki jenis medan "
                "dan biaya energi lintasan berbeda sehingga robot harus mencari jalur terbaik dari Titik Asal (A) menuju Titik Tujuan (T)."
            ),
            bg=BG_CARD,
            fg=TEXT_MUTED,
            font=("Segoe UI", 9),
            justify="left",
            anchor="w",
            wraplength=510,
        ).pack(fill="x", anchor="w", pady=(0, 12))

        tk.Label(lp, text="Langkah Penggunaan Aplikasi", bg=BG_CARD, fg=TEXT_DARK, font=("Segoe UI", 10, "bold"), anchor="w").pack(fill="x", anchor="w", pady=(0, 6))
        for step in [
            "1. Pilih salah satu dari 6 skenario uji (TC-01 s.d. TC-06) atau ubah ukuran grid (10x10 sampai 25x25) dan gambar rintangan secara langsung.",
            "2. Pilih metode pencarian (A*, Dijkstra, Greedy BFS, atau BFS), fungsi heuristik (Manhattan, Euclidean, Octile), dan mode 4-arah atau 8-arah.",
            "3. Klik Jalankan untuk melihat animasi ekspansi simpul serta rute kontinu berwarna oranye dari A ke T.",
            "4. Arahkan kursor ke sel peta untuk memeriksa bobot medan, urutan ekspansi, g(n), h(n), f(n), dan parent pada Inspektor Sel.",
            "5. Buka menu Komparasi & Grafik untuk menguji keempat algoritma sekaligus dan mengekspor tabel CSV.",
        ]:
            tk.Label(lp, text=step, bg=BG_CARD, fg=TEXT_DARK, font=("Segoe UI", 9), justify="left", anchor="w", wraplength=510).pack(fill="x", anchor="w", pady=3)

        tk.Label(lp, text="Catatan Prototipe Akademik", bg=BG_CARD, fg=TEXT_DARK, font=("Segoe UI", 10, "bold"), anchor="w").pack(fill="x", anchor="w", pady=(14, 4))
        tk.Label(
            lp,
            text="Sistem memodelkan satu robot pada peta statis dengan gerakan 4-arah maupun 8-arah bebas corner-cutting (tidak menembus sudut rak).",
            bg=BG_CARD,
            fg=TEXT_MUTED,
            font=("Segoe UI", 9),
            justify="left",
            anchor="w",
            wraplength=510,
        ).pack(fill="x", anchor="w")

        right = tk.Frame(view, bg=BG_CARD, highlightbackground=BORDER, highlightthickness=1)
        right.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        rp = tk.Frame(right, bg=BG_CARD)
        rp.pack(fill="both", expand=True, padx=16, pady=14)

        tk.Label(rp, text="Model Bobot Biaya Medan Gudang", bg=BG_CARD, fg=TEXT_DARK, font=("Segoe UI", 11, "bold"), anchor="w").pack(fill="x", anchor="w", pady=(0, 8))
        tbl = tk.Frame(rp, bg=BORDER)
        tbl.pack(fill="x", pady=(0, 14))
        tbl.columnconfigure(0, weight=2)
        tbl.columnconfigure(1, weight=1)
        tbl.columnconfigure(2, weight=4)

        for col_i, htxt in enumerate(["Jenis Medan", "Bobot", "Arti dalam Studi Kasus"]):
            tk.Label(tbl, text=htxt, bg="#e2e8f0", fg=TEXT_DARK, font=("Segoe UI", 9, "bold"), anchor="w" if col_i != 1 else "center", padx=8, pady=5).grid(
                row=0, column=col_i, sticky="nsew", padx=1, pady=1
            )
        for row_i, (m, w, desc) in enumerate([
            ("Lorong Normal", "1.0", "Jalur kosong bebas hambatan untuk pergerakan cepat."),
            ("Zona Padat", "3.0", "Area lalu lintas forklift padat atau lantai licin."),
            ("Bongkar Muat", "5.0", "Zona antrean palet dengan biaya energi tertinggi."),
            ("Rak / Dinding", "Terblokir", "Rintangan permanen yang tidak dapat dilalui robot."),
        ], start=1):
            tk.Label(tbl, text=m, bg="#ffffff", fg=TEXT_DARK, font=("Segoe UI", 9), anchor="w", padx=8, pady=5).grid(row=row_i, column=0, sticky="nsew", padx=1, pady=1)
            tk.Label(tbl, text=w, bg="#ffffff", fg=TEXT_DARK, font=("Consolas", 9, "bold"), padx=8, pady=5).grid(row=row_i, column=1, sticky="nsew", padx=1, pady=1)
            tk.Label(tbl, text=desc, bg="#ffffff", fg=TEXT_MUTED, font=("Segoe UI", 9), anchor="w", justify="left", wraplength=245, padx=8, pady=5).grid(row=row_i, column=2, sticky="nsew", padx=1, pady=1)

        tk.Label(rp, text="Ringkasan Algoritma & Heuristik", bg=BG_CARD, fg=TEXT_DARK, font=("Segoe UI", 10, "bold"), anchor="w").pack(fill="x", anchor="w", pady=(0, 6))
        for item in [
            "• A*: f(n) = g(n) + h(n). Optimal secara biaya jika h(n) bersifat admissible.",
            "• Dijkstra: f(n) = g(n) tanpa heuristik (h = 0). Selalu optimal namun meluas ke segala arah.",
            "• Greedy BFS: f(n) = h(n). Cepat mengarah ke Tujuan, tetapi mudah masuk jalur mahal.",
            "• BFS: antrean FIFO berdasarkan jumlah langkah terpendek tanpa membaca bobot medan.",
            "• Heuristik: Manhattan |dr| + |dc| (4-arah), Euclidean sqrt(dr^2 + dc^2), Octile (dr + dc) + (sqrt(2) - 2)*min(dr, dc) untuk 8-arah.",
        ]:
            tk.Label(rp, text=item, bg=BG_CARD, fg=TEXT_DARK, font=("Segoe UI", 9), justify="left", anchor="w", wraplength=510).pack(fill="x", anchor="w", pady=3)

    # ============================================================== HELPERS
    def _section_label(self, parent: tk.Widget, text: str) -> None:
        tk.Label(parent, text=text, bg=BG_CARD, fg=TEXT_DARK, font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(2, 2))

    def _flat_btn(self, parent: tk.Widget, text: str, cmd, bg: str, fg: str, padx: int = 10, pady: int = 4) -> tk.Button:
        return tk.Button(
            parent,
            text=text,
            command=cmd,
            bg=bg,
            fg=fg,
            relief="flat",
            bd=0,
            padx=padx,
            pady=pady,
            font=("Segoe UI", 8, "bold"),
            cursor="hand2",
        )

    def _algo_key(self) -> str:
        sel = self.var_algo_label.get()
        for key, lbl in ALGO_OPTIONS:
            if lbl == sel:
                return key
        return "astar"

    def _select_brush(self, key: str) -> None:
        self.brush = key
        for k, btn in self.brush_btns.items():
            btn.configure(relief="sunken" if k == key else "flat", bd=2 if k == key else 1)

    def _on_preset_selected(self, _evt=None) -> None:
        chosen_name = self.var_preset.get()
        for sc in self.scenarios:
            if sc["name"] == chosen_name:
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
        self.lbl_sc_title.configure(text=sc.get("name", "Peta Kustom"))
        self.lbl_sc_desc.configure(text=sc.get("description", ""))
        self.compare_data = None
        self._clear_overlay()

    def _update_admissibility_ui(self) -> None:
        algo = self._algo_key()
        heur = self.var_heur.get()
        diag = self.var_diag.get()
        uses_h = algo in ("astar", "greedy")
        self.cmb_heur.configure(state="readonly" if uses_h else "disabled")

        if algo == "dijkstra":
            bg, fg, txt = "#eff6ff", "#1e3a8a", "Dijkstra memakai biaya kumulatif g(n) tanpa heuristik (selalu optimal)."
        elif algo == "bfs":
            bg, fg, txt = "#fef3c7", "#92400e", "BFS memakai antrean FIFO tanpa membaca bobot medan (hanya langkah minimal)."
        elif algo == "greedy":
            bg, fg, txt = "#fef3c7", "#92400e", "Greedy BFS hanya memakai h(n) dan mengabaikan g(n) (tidak menjamin optimal)."
        else:
            adm = check_admissibility(heur, diag)
            if adm["admissible"]:
                bg, fg, txt = "#dcfce7", "#166534", adm["message"]
            else:
                bg, fg, txt = "#fef3c7", "#92400e", adm["message"]
        self.lbl_admiss.configure(bg=bg, fg=fg, text=txt)

    # ============================================================== CANVAS RENDER
    def _draw_grid(self) -> None:
        self.canvas.delete("all")
        if not self.cells:
            return
        max_w, max_h = 760, 304
        self.pad_px = 18
        self.cell_px = max(13, min(28, (max_w - 2 * self.pad_px) // self.cols, (max_h - 2 * self.pad_px) // self.rows))
        w = self.pad_px * 2 + self.cols * self.cell_px
        h = self.pad_px * 2 + self.rows * self.cell_px
        self.canvas.configure(width=w, height=h)

        s = self.cell_px
        axis_font = ("Consolas", 7 if s < 20 else 8)
        for c in range(self.cols):
            self.canvas.create_text(self.pad_px + c * s + s / 2, self.pad_px / 2, text=str(c), font=axis_font, fill=TEXT_MUTED)
        for r in range(self.rows):
            self.canvas.create_text(self.pad_px / 2, self.pad_px + r * s + s / 2, text=str(r), font=axis_font, fill=TEXT_MUTED)

        fills = {"empty": "#ffffff", "busy": "#fde68a", "slow": "#fecaca", "wall": "#334155"}
        for r in range(self.rows):
            for c in range(self.cols):
                x0 = self.pad_px + c * s
                y0 = self.pad_px + r * s
                x1, y1 = x0 + s, y0 + s
                t = self.cells[r][c]
                self.canvas.create_rectangle(x0, y0, x1, y1, fill=fills[t], outline="#cbd5e1")
                if t == "busy":
                    self.canvas.create_line(x0 + 3, y1 - 3, x1 - 3, y0 + 3, fill="#d97706", width=1)
                elif t == "slow":
                    self.canvas.create_line(x0 + 3, y0 + 3, x1 - 3, y1 - 3, fill="#dc2626", width=1)
                    self.canvas.create_line(x0 + 3, y1 - 3, x1 - 3, y0 + 3, fill="#dc2626", width=1)
                elif t == "wall":
                    self.canvas.create_line(x0 + 3, y0 + s * 0.36, x1 - 3, y0 + s * 0.36, fill="#475569", width=1)
                    self.canvas.create_line(x0 + 3, y0 + s * 0.68, x1 - 3, y0 + s * 0.68, fill="#475569", width=1)

        res = self.result
        if res and res.get("explored") and self.anim_index > 0:
            limit = min(self.anim_index, len(res["explored"]))
            for idx in range(limit):
                er, ec = res["explored"][idx]["node"]
                x0 = self.pad_px + ec * s + 1
                y0 = self.pad_px + er * s + 1
                col = "#f59e0b" if (idx == limit - 1 and limit < len(res["explored"])) else "#bae6fd"
                self.canvas.create_rectangle(x0, y0, x0 + s - 2, y0 + s - 2, fill=col, outline="")

            if res["found"] and limit >= len(res["explored"]) and len(res["path"]) > 1:
                pts: list[float] = []
                for pr, pc in res["path"]:
                    pts.extend([self.pad_px + pc * s + s / 2, self.pad_px + pr * s + s / 2])
                self.canvas.create_line(*pts, fill=ORANGE_PATH, width=max(3, s * 0.20), capstyle="round", joinstyle="round")
                rad = max(2.2, s * 0.11)
                for pr, pc in res["path"]:
                    cx = self.pad_px + pc * s + s / 2
                    cy = self.pad_px + pr * s + s / 2
                    self.canvas.create_oval(cx - rad, cy - rad, cx + rad, cy + rad, fill="#7c2d12", outline="")

        self._draw_marker(self.start[0], self.start[1], "A", "#059669")
        self._draw_marker(self.goal[0], self.goal[1], "T", "#2563eb")

    def _draw_marker(self, r: int, c: int, label: str, bg: str) -> None:
        s = self.cell_px
        pad = max(2, int(s * 0.12))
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
        if self.brush in ("start", "goal"):
            return
        coord = self._event_to_cell(event)
        if coord:
            self._paint_at(coord[0], coord[1])

    def _on_canvas_hover(self, event) -> None:
        self._update_inspector(self._event_to_cell(event))

    def _paint_at(self, r: int, c: int) -> None:
        if self.brush == "start":
            if [r, c] == self.goal:
                messagebox.showwarning("Koordinat Bentrok", "Titik Asal (A) dan Tujuan (T) tidak boleh sama.")
                return
            self.start = [r, c]
            if self.cells[r][c] == "wall":
                self.cells[r][c] = "empty"
        elif self.brush == "goal":
            if [r, c] == self.start:
                messagebox.showwarning("Koordinat Bentrok", "Titik Tujuan (T) dan Asal (A) tidak boleh sama.")
                return
            self.goal = [r, c]
            if self.cells[r][c] == "wall":
                self.cells[r][c] = "empty"
        else:
            if ([r, c] == self.start or [r, c] == self.goal) and self.brush == "wall":
                messagebox.showwarning("Tidak Diizinkan", "Rak/dinding tidak boleh menimpa Titik Asal atau Tujuan.")
                return
            self.cells[r][c] = self.brush
        self._clear_overlay()

    def _update_inspector(self, coord: list[int] | None) -> None:
        if not coord:
            self.lbl_inspector.configure(
                text="Inspektor Sel: arahkan kursor ke petak peta untuk melihat bobot medan dan nilai g(n), h(n), f(n)."
            )
            return
        r, c = coord
        t = self.cells[r][c]
        cost_map = {"empty": "1.0", "busy": "3.0", "slow": "5.0", "wall": "Terblokir"}
        role = " (Asal)" if [r, c] == self.start else (" (Tujuan)" if [r, c] == self.goal else "")
        step = self.explored_map.get(f"{r},{c}")
        if step:
            par = f"[{step['parent'][0]}, {step['parent'][1]}]" if step["parent"] else "-"
            txt = (
                f"Sel [{r}, {c}]{role} | {TERRAIN_LABELS[t]} (bobot {cost_map[t]}) | "
                f"Urutan #{step['order']} | g={step['g']:.2f}, h={step['h']:.2f}, f={step['f']:.2f} | Parent {par}"
            )
        else:
            txt = f"Sel [{r}, {c}]{role} | {TERRAIN_LABELS[t]} (bobot {cost_map[t]})"
        self.lbl_inspector.configure(text=txt)

    # ============================================================== ACTIONS
    def _stop_anim(self) -> None:
        if self.anim_job is not None:
            self.root.after_cancel(self.anim_job)
            self.anim_job = None
        self.is_playing = False
        self.is_paused = False
        self.btn_pause.configure(state="disabled", text="Jeda")
        self.btn_step.configure(state="disabled")

    def _clear_overlay(self) -> None:
        self._stop_anim()
        self.result = None
        self.explored_map.clear()
        self.anim_index = 0
        self.lbl_status.configure(text="Siap dijalankan", bg="#e2e8f0", fg=TEXT_DARK)
        for v in self.kpi_vars.values():
            v.set("-")
        self.lbl_explain.configure(text="Pilih metode dan klik Jalankan untuk melihat hasil pencarian.")
        for item in self.trace_tree.get_children():
            self.trace_tree.delete(item)
        self._draw_grid()

    def _reset_active_scenario(self) -> None:
        if self.active_id and self.active_id in self.scenario_map:
            self.load_scenario_by_id(self.active_id)
        elif self.scenarios:
            self.load_scenario_by_id(self.scenarios[0]["id"])

    def _apply_resize(self) -> None:
        try:
            nr = int(self.var_rows.get().strip())
            nc = int(self.var_cols.get().strip())
            if not (10 <= nr <= 25 and 10 <= nc <= 25):
                raise ValueError
        except ValueError:
            messagebox.showerror("Ukuran Tidak Valid", "Jumlah baris dan kolom harus bilangan bulat antara 10 dan 25.")
            return

        new_cells = [
            [self.cells[r][c] if (r < self.rows and c < self.cols) else "empty" for c in range(nc)]
            for r in range(nr)
        ]
        self.rows, self.cols, self.cells = nr, nc, new_cells
        self.start = [min(self.start[0], nr - 1), min(self.start[1], nc - 1)]
        self.goal = [min(self.goal[0], nr - 1), min(self.goal[1], nc - 1)]
        if self.start == self.goal:
            self.start, self.goal = [1, 1], [nr - 2, nc - 2]
        self.cells[self.start[0]][self.start[1]] = "empty"
        self.cells[self.goal[0]][self.goal[1]] = "empty"
        self.lbl_sc_title.configure(text=f"Peta Gudang Kustom ({nr}x{nc})")
        self.lbl_sc_desc.configure(text="Ukuran peta diperbarui. Gambar medan atau jalankan pencarian.")
        self._clear_overlay()

    def _clear_walls(self) -> None:
        self.cells = [["empty" for _ in range(self.cols)] for _ in range(self.rows)]
        self._clear_overlay()

    def _create_random_map(self) -> None:
        try:
            nr = int(self.var_rows.get().strip())
            nc = int(self.var_cols.get().strip())
            sc = generate_random_warehouse(nr, nc, 0.22)
        except ValueError as exc:
            messagebox.showerror("Masukan Tidak Valid", str(exc))
            return
        self._load_scenario_dict(sc)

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

        self.kpi_vars["cost"].set(f"{res['total_cost']:.2f}" if res["total_cost"] is not None else "N/A")
        self.kpi_vars["steps"].set(str(res["path_steps"]) if res["found"] else "0")
        self.kpi_vars["expanded"].set(str(res["expanded_count"]))
        self.kpi_vars["runtime"].set(f"{res['runtime_ms']:.2f} ms")
        self.lbl_explain.configure(text=f"{res['explanation']}\n\nKeterbatasan: {res['limitation']}")

        for item in self.trace_tree.get_children():
            self.trace_tree.delete(item)
        for row in res["trace"]:
            fmt = lambda v: "-" if v is None else f"{v:.2f}"
            self.trace_tree.insert(
                "",
                "end",
                values=(row["order"], f"[{row['node'][0]},{row['node'][1]}]", fmt(row["g"]), fmt(row["h"]), fmt(row["f"]), row["note"]),
            )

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
        self.lbl_status.configure(text=f"Ekspansi {self.anim_index} / {total}", bg="#fef3c7", fg="#92400e")
        self._draw_grid()
        delay = max(8, int(145 - self.var_speed.get() * 1.3))
        self.anim_job = self.root.after(delay, self._tick_anim)

    def _finish_playback(self) -> None:
        if not self.result:
            return
        self._stop_anim()
        self.anim_index = len(self.result["explored"])
        if self.result["found"]:
            self.lbl_status.configure(
                text=f"Rute Ditemukan ({self.result['path_steps']} langkah, biaya {self.result['total_cost']:.2f})",
                bg="#dcfce7",
                fg="#166534",
            )
        else:
            self.lbl_status.configure(text="Rute Tidak Ditemukan (Terblokir)", bg="#fee2e2", fg="#991b1b")
        self._draw_grid()

    def _toggle_pause(self) -> None:
        if not self.is_playing or not self.result:
            return
        self.is_paused = not self.is_paused
        self.btn_pause.configure(text="Lanjut" if self.is_paused else "Jeda")
        self.btn_step.configure(state="normal" if self.is_paused else "disabled")
        if self.is_paused:
            if self.anim_job is not None:
                self.root.after_cancel(self.anim_job)
                self.anim_job = None
            self.lbl_status.configure(text=f"Dijeda: {self.anim_index} / {len(self.result['explored'])}")
        else:
            self._tick_anim()

    def _step_once(self) -> None:
        if not self.result or not self.is_paused:
            return
        total = len(self.result["explored"])
        if self.anim_index < total:
            self.anim_index += 1
            step = self.result["explored"][self.anim_index - 1]
            self._update_inspector(step["node"])
            self._draw_grid()
            if self.anim_index >= total:
                self._finish_playback()
            else:
                self.lbl_status.configure(text=f"Langkah manual: {self.anim_index} / {total}")

    # ============================================================== COMPARISON VIEW
    def _jump_compare(self) -> None:
        self.show_view("compare")
        self.run_comparison()

    def run_comparison(self) -> None:
        try:
            grid, _, heur, diag = self._validated_grid()
        except ValueError as exc:
            messagebox.showerror("Konfigurasi Tidak Sah", str(exc))
            return

        cmp_res = compare_algorithms(grid, heuristic=heur, allow_diagonal=diag)
        heur_res = compare_heuristics(grid, allow_diagonal=diag)
        self.compare_data = {"comparison": cmp_res, "heuristics": heur_res}

        self.lbl_cmp_summary.configure(text=cmp_res["summary"])

        for item in self.cmp_tree.get_children():
            self.cmp_tree.delete(item)
        for row in cmp_res["algorithms"]:
            opt = "Sesuai (Buntu)" if not row["found"] else ("Optimal" if row["is_optimal"] else "Sub-optimal")
            cost_s = f"{row['total_cost']:.2f}" if row["total_cost"] is not None else "N/A"
            self.cmp_tree.insert(
                "",
                "end",
                values=(
                    row["algorithm_label"],
                    row["heuristic"],
                    "Ditemukan" if row["found"] else "Terblokir",
                    row["path_steps"],
                    cost_s,
                    row["expanded_count"],
                    row["peak_frontier"],
                    f"{row['runtime_ms']:.2f}",
                    opt,
                ),
            )

        for item in self.heur_tree.get_children():
            self.heur_tree.delete(item)
        for row in heur_res:
            cost_s = f"{row['total_cost']:.2f}" if row["total_cost"] is not None else "N/A"
            self.heur_tree.insert(
                "",
                "end",
                values=(
                    row["heuristic"].capitalize(),
                    row["admissibility"]["status"],
                    "Ditemukan" if row["found"] else "Terblokir",
                    row["path_steps"],
                    cost_s,
                    row["expanded_count"],
                    f"{row['runtime_ms']:.2f}",
                    "Optimal" if row["is_optimal"] else "Tidak Optimal",
                ),
            )

        self.root.update_idletasks()
        self._redraw_compare_charts()

    def _redraw_compare_charts(self) -> None:
        if not self.compare_data:
            return
        algos = self.compare_data["comparison"]["algorithms"]
        self._draw_bar_chart(
            self.chart_exp,
            algos,
            "expanded_count",
            lambda r: ACCENT if r["algorithm"] == "astar" else "#64748b",
        )
        self._draw_bar_chart(
            self.chart_cost,
            algos,
            "total_cost",
            lambda r: "#059669" if r["is_optimal"] else "#dc2626",
        )

    def _draw_bar_chart(self, canvas: tk.Canvas, rows: list[dict[str, Any]], key: str, color_fn) -> None:
        canvas.delete("all")
        w = max(440, canvas.winfo_width())
        h = max(160, canvas.winfo_height())
        vals = [0.0 if row[key] is None else float(row[key]) for row in rows]
        max_val = max(1.0, max(vals))

        left_x, right_pad, top_y = 85, 62, 16
        track_w = max(100, w - left_x - right_pad)
        slot_h = (h - top_y - 10) / max(1, len(rows))
        bar_h = min(22, slot_h * 0.58)

        for idx, row in enumerate(rows):
            cy = top_y + idx * slot_h + slot_h / 2
            y0, y1 = cy - bar_h / 2, cy + bar_h / 2
            canvas.create_text(left_x - 8, cy, text=row["algorithm"].upper(), anchor="e", font=("Consolas", 9, "bold"), fill=TEXT_DARK)
            canvas.create_rectangle(left_x, y0, left_x + track_w, y1, fill="#e2e8f0", outline="")

            raw = row[key]
            if raw is None:
                canvas.create_text(left_x + 6, cy, text="N/A", anchor="w", font=("Consolas", 9, "bold"), fill="#991b1b")
            else:
                bw = max(6, (float(raw) / max_val) * track_w)
                canvas.create_rectangle(left_x, y0, left_x + bw, y1, fill=color_fn(row), outline="")
                val_txt = str(int(raw)) if isinstance(raw, int) else f"{float(raw):.2f}"
                canvas.create_text(left_x + track_w + 8, cy, text=val_txt, anchor="w", font=("Consolas", 9, "bold"), fill=TEXT_DARK)

    def _export_csv(self) -> None:
        if not self.compare_data:
            messagebox.showinfo("Belum Ada Data", "Jalankan komparasi terlebih dahulu sebelum mengekspor CSV.")
            return
        dest = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV", "*.csv")],
            initialfile="komparasi_agv.csv",
        )
        if dest:
            export_comparison_csv(self.compare_data["comparison"], dest)
            messagebox.showinfo("Berhasil Disimpan", f"Hasil komparasi disimpan ke:\n{dest}")


def run() -> None:
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        pass
    root = tk.Tk()
    WarehouseApp(root)
    root.mainloop()
