"""Evaluasi, perbandingan, dan penjelasan hasil pencarian rute evakuasi."""

from __future__ import annotations

import csv

from algorithms import ALGORITHM_LABELS, SearchResult, run_algorithm
from grid import CRACK, CROWD, Grid, Pos

CONFIGS = [
    ("BFS", None),
    ("DFS", None),
    ("UCS", None),
    ("Greedy", "manhattan"),
    ("A*", "manhattan"),
    ("A*", "euclidean"),
    ("A*", "chebyshev"),
]

TABLE_HEADERS = [
    "Algoritma",
    "Ditemukan",
    "Langkah",
    "Biaya",
    "Node dikembangkan",
    "Waktu (ms)",
    "Biaya optimal?",
]

DISCLAIMER = (
    "Catatan: aplikasi ini prototipe akademik, bukan pengganti prosedur evakuasi resmi. "
    "Model memakai grid 4 arah, biaya sel statis, dan simulasi satu agen."
)


def compare_all(grid: Grid, start: Pos, repeats: int = 20) -> list[SearchResult]:
    return [run_algorithm(grid, start, algo, heur or "manhattan", repeats=repeats) for algo, heur in CONFIGS]


def optimal_cost(results: list[SearchResult]) -> int | None:
    for res in results:
        if res.algorithm == "UCS" and res.found:
            return res.cost
    return None


def table_rows(results: list[SearchResult]) -> list[list[str]]:
    best = optimal_cost(results)
    rows: list[list[str]] = []
    for res in results:
        if res.found:
            opt = "Ya" if res.cost == best else "Tidak"
            rows.append([res.label, "Ya", str(res.steps), str(res.cost), str(res.expanded), f"{res.time_ms:.3f}", opt])
        else:
            rows.append([res.label, "Tidak", "-", "-", str(res.expanded), f"{res.time_ms:.3f}", "-"])
    return rows


def format_table(results: list[SearchResult]) -> str:
    rows = [TABLE_HEADERS] + table_rows(results)
    widths = [max(len(r[i]) for r in rows) for i in range(len(TABLE_HEADERS))]
    lines: list[str] = []
    for idx, row in enumerate(rows):
        lines.append(" | ".join(cell.ljust(widths[i]) for i, cell in enumerate(row)))
        if idx == 0:
            lines.append("-+-".join("-" * w for w in widths))
    return "\n".join(lines)


def save_csv(results: list[SearchResult], path: str) -> None:
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(TABLE_HEADERS)
        writer.writerows(table_rows(results))


def conclusion(results: list[SearchResult]) -> str:
    found = [r for r in results if r.found]
    if not found:
        return "Tidak ada algoritma yang menemukan rute karena seluruh pintu keluar tertutup atau titik awal terisolasi."

    best = optimal_cost(results)
    optimal = [r.label for r in found if r.cost == best]
    fewest = min(found, key=lambda r: r.expanded)
    lines = [
        f"Biaya minimum = {best}. Algoritma yang mencapainya: {', '.join(optimal)}.",
        f"Node paling sedikit dikembangkan: {fewest.label} ({fewest.expanded} node).",
    ]
    non_opt = [r.label for r in found if r.cost != best]
    if non_opt:
        lines.append(
            "Tidak optimal untuk biaya: " + ", ".join(non_opt)
            + " (mengabaikan bobot biaya sel atau hanya mengejar heuristik)."
        )
    return "\n".join(lines)


def explain(grid: Grid, result: SearchResult) -> str:
    """Menyusun penjelasan transparan mengenai hasil rute dan keterbatasan algoritma."""
    lines = [f"Algoritma : {ALGORITHM_LABELS[result.algorithm]}"]
    if result.heuristic:
        lines.append(f"Heuristik : {result.heuristic}")

    if not result.found:
        lines += [
            "Status    : TIDAK ADA RUTE",
            f"Node dikembangkan : {result.expanded}",
            "",
            result.message,
            "Saran: buka kembali salah satu pintu keluar atau bersihkan reruntuhan pada denah.",
            "",
            DISCLAIMER,
        ]
        return "\n".join(lines)

    crowd = sum(1 for p in result.path[1:] if grid.cell(p) == CROWD)
    crack = sum(1 for p in result.path[1:] if grid.cell(p) == CRACK)
    lines += [
        "Status    : Rute ditemukan",
        f"Titik awal  : {result.path[0]}",
        f"Pintu keluar: {result.goal}",
        f"Jumlah langkah    : {result.steps}",
        f"Total biaya       : {result.cost}",
        f"Node dikembangkan : {result.expanded}",
        f"Waktu eksekusi    : {result.time_ms:.3f} ms",
        f"Sel padat dilewati       : {crowd}",
        f"Sel rawan retak dilewati : {crack}",
        "",
        "Alasan / sifat algoritma:",
    ]

    reasons = {
        "BFS": "BFS meminimalkan jumlah langkah petak tanpa mempertimbangkan bobot biaya sel, sehingga berisiko melewati area padat atau rawan retak.",
        "DFS": "DFS menelusuri satu cabang sedalam mungkin terlebih dahulu; rute cepat ditemukan namun sering memutar jauh dan tidak optimal.",
        "UCS": "UCS selalu memperluas simpul dengan biaya kumulatif g(n) terkecil sehingga menjamin biaya minimum, tetapi menyebar ke segala arah.",
        "Greedy": "Greedy BFS hanya memakai estimasi h(n) menuju pintu keluar terdekat sehingga cepat namun mengabaikan biaya tempuh g(n).",
        "A*": "A* memakai f(n) = g(n) + h(n). Dengan heuristik admissible, rute dijamin berbiaya minimum dengan node lebih sedikit daripada UCS.",
    }
    lines.append("- " + reasons[result.algorithm])
    if crack:
        lines.append("- Rute melintasi area rawan retak; pertimbangkan menutup area tersebut bila berisiko tinggi.")
    lines += ["", DISCLAIMER]
    return "\n".join(lines)
