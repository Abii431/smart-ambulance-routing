"""Antarmuka desktop Tkinter untuk Simulasi Rute Evakuasi Gedung Kampus saat Gempa."""

from __future__ import annotations

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from algorithms import ALGORITHM_LABELS, HEURISTICS, SearchResult, USES_HEURISTIC, run_algorithm
from evaluator import TABLE_HEADERS, compare_all, conclusion, explain, save_csv, table_rows
from grid import (
    CELL_NAMES,
    CRACK,
    CROWD,
    DEFAULT_START,
    EXIT,
    FLOOR,
    Grid,
    GridError,
    Pos,
    RUBBLE,
    WALL,
)

CELL = 26
PAD = 22

COLORS = {
    FLOOR: "#f8fafc",
    CROWD: "#fde68a",
    CRACK: "#fca5a5",
    WALL: "#334155",
    RUBBLE: "#78350f",
    EXIT: "#16a34a",
}
COLOR_CLOSED_EXIT = "#dc2626"
COLOR_EXPLORED = "#bae6fd"
COLOR_PATH = "#facc15"
COLOR_START = "#1d4ed8"

TOOLS = {
    "Pindahkan titik awal": "start",
    "Reruntuhan (blokir)": RUBBLE,
    "Area padat (biaya 3)": CROWD,
    "Area rawan retak (biaya 5)": CRACK,
    "Lantai normal (hapus)": FLOOR,
    "Dinding": WALL,
    "Tutup/buka pintu keluar": "exit_toggle",
}

INSTRUCTIONS = """\
SIMULASI RUTE EVAKUASI GEDUNG KAMPUS SAAT GEMPA
Kategori B - Intelligent Search (Universitas Pamulang)

Fungsi Aplikasi
Aplikasi ini memodelkan pencarian rute evakuasi teraman dari titik posisi pengguna menuju
salah satu pintu keluar aktif pada denah gedung kampus (20 x 20 petak). Saat gempa terjadi,
reruntuhan dapat menghalangi koridor dan pintu keluar dapat tertutup, sehingga algoritma AI
menghitung ulang rute terbaik menggunakan BFS, DFS, UCS (Dijkstra), Greedy BFS, atau A*.

Langkah Penggunaan
1. Buka tab "Simulasi".
2. Atur titik awal melalui kolom Baris & Kolom lalu klik "Terapkan", atau pilih alat
   "Pindahkan titik awal" lalu klik langsung pada petak denah.
3. Ubah kondisi denah memakai alat edit (reruntuhan, area padat, rawan retak, dinding, atau
   tutup/buka pintu keluar). Tombol "Gempa! (reruntuhan acak)" menjatuhkan 12 reruntuhan acak.
4. Pilih algoritma dan fungsi heuristik (untuk A* atau Greedy), lalu klik "Jalankan Pencarian".
5. Arahkan kursor ke petak denah untuk menginspeksi bobot sel serta nilai g(n), h(n), dan f(n).
6. Buka tab "Perbandingan" untuk membandingkan 7 konfigurasi algoritma sekaligus dan mengekspor CSV.

Model Bobot Medan (Gerakan 4 Arah)
- Lantai / koridor normal (.) : biaya masuk = 1
- Area padat / kerumunan (c)  : biaya masuk = 3
- Area rawan retak (k)        : biaya masuk = 5
- Dinding (#) & reruntuhan (X): terblokir (tidak dapat dilalui)
- Pintu keluar aktif (E)      : tujuan multi-goal (biaya masuk = 1)

Catatan: Prototipe akademik untuk simulasi pencarian cerdas, bukan pengganti prosedur evakuasi resmi.
"""


class EvacuationApp:
    """Aplikasi GUI Tkinter untuk simulasi dan evaluasi algoritma pencarian jalur."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        root.title("Simulasi Rute Evakuasi Gempa - Intelligent Search (Tkinter)")
        root.minsize(1040, 660)

        self.grid_model = Grid.default()
        self.start: Pos = DEFAULT_START
        self.result: SearchResult | None = None
        self.anim_job: str | None = None
        self.rect_ids: dict[Pos, int] = {}
        self.text_ids: dict[Pos, int] = {}
        self.explored_shown: set[Pos] = set()
        self.path_shown: set[Pos] = set()
        self.last_comparison: list[SearchResult] = []

        self.notebook = ttk.Notebook(root)
        self.notebook.pack(fill="both", expand=True, padx=6, pady=6)

        self.tab_home = ttk.Frame(self.notebook)
        self.tab_sim = ttk.Frame(self.notebook)
        self.tab_cmp = ttk.Frame(self.notebook)
        self.notebook.add(self.tab_home, text="Beranda")
        self.notebook.add(self.tab_sim, text="Simulasi")
        self.notebook.add(self.tab_cmp, text="Perbandingan")

        self._build_home()
        self._build_sim()
        self._build_compare()
        self.draw_grid()

    def _build_home(self) -> None:
        text = tk.Text(self.tab_home, wrap="word", width=92, height=24, padx=12, pady=10, font=("Segoe UI", 10))
        text.insert("1.0", INSTRUCTIONS)
        text.configure(state="disabled")
        text.pack(side="top", fill="both", expand=True, padx=10, pady=(10, 6))

        legend = ttk.LabelFrame(self.tab_home, text="Legenda Warna Denah")
        legend.pack(fill="x", padx=10, pady=(0, 10))
        items = [
            (COLORS[FLOOR], "Lantai (1)"),
            (COLORS[CROWD], "Padat (3)"),
            (COLORS[CRACK], "Rawan retak (5)"),
            (COLORS[WALL], "Dinding"),
            (COLORS[RUBBLE], "Reruntuhan (X)"),
            (COLORS[EXIT], "Pintu keluar (E)"),
            (COLOR_CLOSED_EXIT, "Pintu tertutup (X)"),
            (COLOR_START, "Titik awal (S)"),
            (COLOR_EXPLORED, "Simpul dieksplorasi"),
            (COLOR_PATH, "Rute terpilih"),
        ]
        for idx, (color, name) in enumerate(items):
            box = tk.Label(legend, bg=color, width=3, relief="solid", borderwidth=1)
            box.grid(row=idx // 5, column=(idx % 5) * 2, padx=(10, 4), pady=5)
            ttk.Label(legend, text=name).grid(row=idx // 5, column=(idx % 5) * 2 + 1, padx=(0, 12), sticky="w")

    def _build_sim(self) -> None:
        g = self.grid_model
        left = ttk.Frame(self.tab_sim)
        left.pack(side="left", anchor="n", padx=10, pady=8)

        cw = PAD + g.cols * CELL + 4
        ch = PAD + g.rows * CELL + 4
        self.canvas = tk.Canvas(left, width=cw, height=ch, bg="#eef2f6", highlightthickness=1, highlightbackground="#cbd5e1")
        self.canvas.pack()
        self.canvas.bind("<Button-1>", self.on_canvas_click)
        self.canvas.bind("<B1-Motion>", self.on_canvas_click)
        self.canvas.bind("<Motion>", self.on_canvas_hover)
        self.canvas.bind("<Leave>", lambda _e: self.inspector.set("Inspektor sel: arahkan kursor ke petak denah."))

        self.inspector = tk.StringVar(value="Inspektor sel: arahkan kursor ke petak denah.")
        ttk.Label(left, textvariable=self.inspector, wraplength=cw, font=("Consolas", 9)).pack(anchor="w", pady=(6, 2))

        self.status = tk.StringVar(value="Siap. Atur skenario lalu klik Jalankan Pencarian.")
        ttk.Label(left, textvariable=self.status, wraplength=cw, font=("Segoe UI", 9, "bold")).pack(anchor="w")

        mini_leg = ttk.Frame(left)
        mini_leg.pack(anchor="w", pady=(6, 0))
        for color, lbl in [
            (COLOR_START, "S: Awal"),
            (COLORS[EXIT], "E: Keluar"),
            (COLORS[CROWD], "3: Padat"),
            (COLORS[CRACK], "5: Retak"),
            (COLORS[RUBBLE], "X: Runtuh"),
            (COLOR_EXPLORED, "Eksplorasi"),
            (COLOR_PATH, "Rute"),
        ]:
            tk.Label(mini_leg, bg=color, width=2, relief="solid", borderwidth=1).pack(side="left", padx=(0, 3))
            ttk.Label(mini_leg, text=lbl, font=("Segoe UI", 8)).pack(side="left", padx=(0, 8))

        right = ttk.Frame(self.tab_sim)
        right.pack(side="left", fill="both", expand=True, padx=(0, 10), pady=8)

        box_start = ttk.LabelFrame(right, text="Titik Awal (Baris, Kolom)")
        box_start.pack(fill="x")
        self.var_row = tk.StringVar(value=str(self.start[0]))
        self.var_col = tk.StringVar(value=str(self.start[1]))
        ttk.Label(box_start, text="Baris:").grid(row=0, column=0, padx=(6, 2), pady=5)
        ttk.Entry(box_start, textvariable=self.var_row, width=6).grid(row=0, column=1)
        ttk.Label(box_start, text="Kolom:").grid(row=0, column=2, padx=(8, 2))
        ttk.Entry(box_start, textvariable=self.var_col, width=6).grid(row=0, column=3)
        ttk.Button(box_start, text="Terapkan", command=self.apply_start).grid(row=0, column=4, padx=8)

        box_tools = ttk.LabelFrame(right, text="Alat Edit Denah (Klik / Seret pada Denah)")
        box_tools.pack(fill="x", pady=4)
        self.var_tool = tk.StringVar(value=list(TOOLS)[1])
        for idx, name in enumerate(TOOLS):
            ttk.Radiobutton(box_tools, text=name, value=name, variable=self.var_tool).grid(
                row=idx // 2, column=idx % 2, sticky="w", padx=8, pady=1
            )

        box_algo = ttk.LabelFrame(right, text="Konfigurasi Algoritma Pencarian")
        box_algo.pack(fill="x")
        self.var_algo = tk.StringVar(value="A*")
        self.var_heur = tk.StringVar(value="manhattan")
        ttk.Label(box_algo, text="Algoritma").grid(row=0, column=0, padx=6, pady=3, sticky="w")
        self.cmb_algo = ttk.Combobox(
            box_algo, textvariable=self.var_algo, state="readonly", values=list(ALGORITHM_LABELS), width=12
        )
        self.cmb_algo.grid(row=0, column=1, padx=6, sticky="w")
        self.cmb_algo.bind("<<ComboboxSelected>>", self._on_algo_change)

        ttk.Label(box_algo, text="Heuristik").grid(row=1, column=0, padx=6, pady=3, sticky="w")
        self.cmb_heur = ttk.Combobox(
            box_algo, textvariable=self.var_heur, state="readonly", values=list(HEURISTICS), width=12
        )
        self.cmb_heur.grid(row=1, column=1, padx=6, sticky="w")

        self.var_anim = tk.BooleanVar(value=True)
        ttk.Checkbutton(box_algo, text="Animasi pencarian", variable=self.var_anim).grid(
            row=0, column=2, padx=10, sticky="w"
        )
        ttk.Label(box_algo, text="Kecepatan").grid(row=1, column=2, padx=(10, 2), sticky="w")
        self.var_speed = tk.IntVar(value=5)
        ttk.Scale(box_algo, from_=1, to=10, variable=self.var_speed, orient="horizontal", length=110).grid(
            row=1, column=3, padx=(0, 8), sticky="w"
        )

        btns = ttk.Frame(right)
        btns.pack(fill="x", pady=6)
        btns.columnconfigure((0, 1), weight=1)
        ttk.Button(btns, text="Jalankan Pencarian", command=self.run_search).grid(row=0, column=0, padx=2, pady=2, sticky="ew")
        ttk.Button(btns, text="Hapus Rute", command=self.clear_route).grid(row=0, column=1, padx=2, pady=2, sticky="ew")
        ttk.Button(btns, text="Gempa! (reruntuhan acak)", command=self.quake).grid(row=1, column=0, padx=2, pady=2, sticky="ew")
        ttk.Button(btns, text="Reset Denah", command=self.reset_grid).grid(row=1, column=1, padx=2, pady=2, sticky="ew")

        box_res = ttk.LabelFrame(right, text="Hasil & Penjelasan Penalaran AI")
        box_res.pack(fill="both", expand=True)
        self.txt_result = tk.Text(box_res, width=56, height=16, wrap="word", state="disabled", font=("Consolas", 8))
        self.txt_result.pack(fill="both", expand=True, padx=5, pady=4)
        self._on_algo_change()

    def _on_algo_change(self, _event=None) -> None:
        state = "readonly" if self.var_algo.get() in USES_HEURISTIC else "disabled"
        self.cmb_heur.configure(state=state)

    def draw_grid(self) -> None:
        self.canvas.delete("all")
        self.rect_ids.clear()
        self.text_ids.clear()
        g = self.grid_model

        for c in range(g.cols):
            self.canvas.create_text(PAD + c * CELL + CELL // 2, PAD // 2, text=str(c), font=("Consolas", 8), fill="#475569")
        for r in range(g.rows):
            self.canvas.create_text(PAD // 2, PAD + r * CELL + CELL // 2, text=str(r), font=("Consolas", 8), fill="#475569")

        for r in range(g.rows):
            for c in range(g.cols):
                x1, y1 = PAD + c * CELL, PAD + r * CELL
                rid = self.canvas.create_rectangle(x1, y1, x1 + CELL, y1 + CELL, fill="white", outline="#cbd5e1")
                tid = self.canvas.create_text(x1 + CELL // 2, y1 + CELL // 2, text="", font=("Arial", 9, "bold"))
                self.rect_ids[(r, c)] = rid
                self.text_ids[(r, c)] = tid
                self.paint_cell((r, c))

    def paint_cell(self, pos: Pos) -> None:
        g = self.grid_model
        ch = g.cell(pos)
        color = COLORS[ch]
        label = ""
        fg = "#0f172a"

        if ch == EXIT:
            label, fg = ("X", "white") if pos in g.closed_exits else ("E", "white")
            if pos in g.closed_exits:
                color = COLOR_CLOSED_EXIT
        elif ch == RUBBLE:
            label, fg = "X", "white"
        elif ch in (CROWD, CRACK):
            label = str(3 if ch == CROWD else 5)

        if ch not in (WALL, RUBBLE, EXIT):
            if pos in self.path_shown:
                color = COLOR_PATH
            elif pos in self.explored_shown:
                color = COLOR_EXPLORED

        if pos == self.start:
            color, label, fg = COLOR_START, "S", "white"

        self.canvas.itemconfigure(self.rect_ids[pos], fill=color)
        self.canvas.itemconfigure(self.text_ids[pos], text=label, fill=fg)

    def refresh_overlays(self) -> None:
        for pos in self.rect_ids:
            self.paint_cell(pos)

    def set_status(self, msg: str) -> None:
        self.status.set(msg)

    def show_result_text(self, text: str) -> None:
        self.txt_result.configure(state="normal")
        self.txt_result.delete("1.0", "end")
        self.txt_result.insert("1.0", text)
        self.txt_result.configure(state="disabled")

    def on_canvas_hover(self, event) -> None:
        c = (event.x - PAD) // CELL
        r = (event.y - PAD) // CELL
        pos = (r, c)
        g = self.grid_model
        if not g.in_bounds(pos):
            self.inspector.set("Inspektor sel: arahkan kursor ke petak denah.")
            return
        ch = g.cell(pos)
        desc = "Pintu keluar tertutup" if (ch == EXIT and pos in g.closed_exits) else CELL_NAMES[ch]
        info = f"Sel {pos}: {desc}"
        if self.result and pos in self.result.node_metrics:
            g_val, h_val, f_val = self.result.node_metrics[pos]
            info += f" | g={g_val:.0f}, h={h_val:.2f}, f={f_val:.2f}"
        self.inspector.set(info)

    def apply_start(self) -> None:
        try:
            pos = self.grid_model.validate_start((self.var_row.get().strip(), self.var_col.get().strip()))
        except GridError as exc:
            messagebox.showerror("Masukan tidak valid", str(exc))
            self.set_status(f"Kesalahan: {exc}")
            return
        self.move_start(pos)

    def move_start(self, pos: Pos) -> None:
        old = self.start
        self.clear_route(redraw=False)
        self.start = pos
        self.var_row.set(str(pos[0]))
        self.var_col.set(str(pos[1]))
        self.paint_cell(old)
        self.paint_cell(pos)
        self.set_status(f"Titik awal diatur ke {pos}.")

    def on_canvas_click(self, event) -> None:
        pos = ((event.y - PAD) // CELL, (event.x - PAD) // CELL)
        g = self.grid_model
        if not g.in_bounds(pos):
            return

        tool = TOOLS[self.var_tool.get()]
        if tool == "start":
            try:
                self.move_start(g.validate_start(pos))
            except GridError as exc:
                self.set_status(f"Kesalahan: {exc}")
            return

        if tool == "exit_toggle":
            if g.cell(pos) != EXIT:
                self.set_status("Alat ini hanya berlaku pada sel pintu keluar (hijau/merah).")
                return
            if event.type == tk.EventType.Motion:
                return
            closed = g.toggle_exit(pos)
            self.set_status(f"Pintu keluar {pos} {'ditutup' if closed else 'dibuka'}.")
        else:
            if g.cell(pos) == EXIT:
                self.set_status("Pintu keluar tidak bisa ditimpa dengan alat ini.")
                return
            if pos == self.start:
                self.set_status("Titik awal tidak boleh ditimpa; pindahkan titik awal dulu.")
                return
            g.set_cell(pos, tool)

        self.clear_route(redraw=False)
        self.paint_cell(pos)

    def cancel_animation(self) -> None:
        if self.anim_job is not None:
            self.root.after_cancel(self.anim_job)
            self.anim_job = None

    def clear_route(self, redraw: bool = True) -> None:
        self.cancel_animation()
        self.result = None
        self.explored_shown.clear()
        self.path_shown.clear()
        self.refresh_overlays()
        if redraw:
            self.show_result_text("")
            self.set_status("Rute dihapus. Siap dijalankan ulang.")

    def reset_grid(self) -> None:
        self.cancel_animation()
        self.grid_model = Grid.default()
        self.start = DEFAULT_START
        self.var_row.set(str(self.start[0]))
        self.var_col.set(str(self.start[1]))
        self.result = None
        self.explored_shown.clear()
        self.path_shown.clear()
        self.draw_grid()
        self.show_result_text("")
        self.inspector.set("Inspektor sel: arahkan kursor ke petak denah.")
        self.set_status("Denah dikembalikan ke kondisi awal.")

    def quake(self, seed: int | None = None) -> None:
        self.clear_route(redraw=False)
        hit = self.grid_model.random_quake(count=12, seed=seed, protect=self.start)
        for pos in hit:
            self.paint_cell(pos)
        self.set_status(f"Gempa! {len(hit)} sel runtuh. Klik Jalankan Pencarian untuk rute baru.")

    def run_search(self) -> None:
        self.cancel_animation()
        try:
            start = self.grid_model.validate_start((self.var_row.get().strip(), self.var_col.get().strip()))
        except GridError as exc:
            messagebox.showerror("Masukan tidak valid", str(exc))
            self.set_status(f"Kesalahan: {exc}")
            return
        if start != self.start:
            self.move_start(start)

        self.explored_shown.clear()
        self.path_shown.clear()
        self.refresh_overlays()

        result = run_algorithm(self.grid_model, self.start, self.var_algo.get(), self.var_heur.get(), repeats=20)
        self.result = result
        self.show_result_text(explain(self.grid_model, result))

        if self.var_anim.get():
            self._animate(result)
        else:
            self.explored_shown.update(result.explored)
            if result.found:
                self.path_shown.update(result.path)
            self.refresh_overlays()

        if result.found:
            self.set_status(f"Rute ditemukan: {result.steps} langkah, biaya {result.cost} ({result.expanded} node).")
        else:
            self.set_status("Tidak ada rute evakuasi yang tersedia.")

    def _animate(self, result: SearchResult) -> None:
        per_frame = max(1, int(self.var_speed.get()))
        explored = list(result.explored)
        path = list(result.path)
        state = {"i": 0, "j": 0}

        def step() -> None:
            if state["i"] < len(explored):
                for pos in explored[state["i"] : state["i"] + per_frame]:
                    self.explored_shown.add(pos)
                    self.paint_cell(pos)
                state["i"] += per_frame
                self.anim_job = self.root.after(28, step)
                return
            if state["j"] < len(path):
                for pos in path[state["j"] : state["j"] + 2]:
                    self.path_shown.add(pos)
                    self.paint_cell(pos)
                state["j"] += 2
                self.anim_job = self.root.after(36, step)
                return
            self.anim_job = None

        step()

    def _build_compare(self) -> None:
        top = ttk.Frame(self.tab_cmp)
        top.pack(fill="x", padx=10, pady=8)
        ttk.Button(top, text="Bandingkan Semua Algoritma", command=self.run_compare).pack(side="left")
        ttk.Button(top, text="Simpan CSV", command=self.save_comparison).pack(side="left", padx=8)
        ttk.Label(top, text="(menggunakan denah dan titik awal aktif pada tab Simulasi)").pack(side="left")

        self.tree = ttk.Treeview(self.tab_cmp, columns=TABLE_HEADERS, show="headings", height=9)
        for col in TABLE_HEADERS:
            self.tree.heading(col, text=col)
            if col == "Algoritma":
                width = 185
            elif col == "Node dikembangkan":
                width = 160
            else:
                width = 115
            self.tree.column(col, width=width, anchor="w" if col == "Algoritma" else "center")
        self.tree.pack(fill="x", padx=10)

        box_conc = ttk.LabelFrame(self.tab_cmp, text="Ringkasan Kesimpulan Perbandingan")
        box_conc.pack(fill="both", expand=True, padx=10, pady=8)
        self.txt_conclusion = tk.Text(box_conc, height=8, wrap="word", state="disabled", font=("Consolas", 10))
        self.txt_conclusion.pack(fill="both", expand=True, padx=6, pady=6)

    def run_compare(self) -> None:
        try:
            start = self.grid_model.validate_start((self.var_row.get().strip(), self.var_col.get().strip()))
        except GridError as exc:
            messagebox.showerror("Masukan tidak valid", str(exc))
            return

        results = compare_all(self.grid_model, start)
        self.last_comparison = results
        for item in self.tree.get_children():
            self.tree.delete(item)
        for row in table_rows(results):
            self.tree.insert("", "end", values=row)

        self.txt_conclusion.configure(state="normal")
        self.txt_conclusion.delete("1.0", "end")
        self.txt_conclusion.insert("1.0", conclusion(results))
        self.txt_conclusion.configure(state="disabled")

    def save_comparison(self) -> None:
        if not self.last_comparison:
            messagebox.showinfo("Belum ada data", "Jalankan perbandingan terlebih dahulu.")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV", "*.csv")],
            initialfile="perbandingan_algoritma.csv",
        )
        if path:
            save_csv(self.last_comparison, path)
            messagebox.showinfo("Tersimpan", f"Hasil perbandingan disimpan ke:\n{path}")


def run() -> None:
    root = tk.Tk()
    EvacuationApp(root)
    root.mainloop()
