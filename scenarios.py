"""Skenario pengujian otomatis dengan pembanding independen Bellman-Ford."""

from __future__ import annotations

from algorithms import SearchResult, run_algorithm
from evaluator import compare_all
from grid import DEFAULT_START, DIRECTIONS, Grid, GridError, Pos, RUBBLE


def reference_min_cost(grid: Grid, start: Pos) -> int | None:
    """Biaya minimum ke pintu keluar aktif menggunakan relaksasi Bellman-Ford independen."""
    dist: dict[Pos, int] = {start: 0}
    changed = True
    while changed:
        changed = False
        for (r, c), d in list(dist.items()):
            for dr, dc in DIRECTIONS:
                nb = (r + dr, c + dc)
                if not grid.is_passable(nb):
                    continue
                nd = d + grid.cost(nb)
                if nd < dist.get(nb, 10**9):
                    dist[nb] = nd
                    changed = True
    costs = [dist[g] for g in grid.active_exits() if g in dist]
    return min(costs) if costs else None


def _by(results: list[SearchResult], algo: str, heur: str | None = None) -> SearchResult:
    for r in results:
        if r.algorithm == algo and (heur is None or r.heuristic == heur):
            return r
    raise KeyError((algo, heur))


def _row(sid: int, nama: str, inp: str, expected: str, actual: str, ok: bool, analisis: str) -> dict:
    return {
        "id": sid,
        "nama": nama,
        "input": inp,
        "diharapkan": expected,
        "aktual": actual,
        "sesuai": bool(ok),
        "analisis": analisis,
    }


def s1_denah_normal() -> dict:
    g, s = Grid.default(), DEFAULT_START
    ref = reference_min_cost(g, s)
    res = compare_all(g, s, repeats=1)
    a, u, b = _by(res, "A*", "manhattan"), _by(res, "UCS"), _by(res, "BFS")
    ok = a.found and u.found and a.cost == ref and u.cost == ref
    return _row(
        1,
        "Denah normal tanpa hambatan",
        f"Denah bawaan 20x20, awal {s}, 5 pintu keluar aktif",
        f"A* dan UCS menemukan rute dengan biaya minimum = {ref}",
        f"A* biaya {a.cost} ({a.expanded} node), UCS biaya {u.cost} ({u.expanded} node), BFS biaya {b.cost}",
        ok,
        "A* dan UCS optimal; A* mengembangkan node lebih sedikit berkat heuristik. BFS hanya menjamin langkah terpendek.",
    )


def s2_koridor_tertutup() -> dict:
    g, s = Grid.default(), (2, 2)
    base = reference_min_cost(g, s)
    block = (8, 1)
    g.set_cell(block, RUBBLE)
    ref = reference_min_cost(g, s)
    a = run_algorithm(g, s, "A*", "manhattan")
    ok = a.found and a.cost == ref and block not in a.path and base is not None and ref is not None and ref >= base
    return _row(
        2,
        "Koridor sisi kiri tertutup reruntuhan",
        f"Awal {s}; reruntuhan di {block}",
        f"Rute menghindari {block}; biaya minimum {ref} (sebelumnya {base})",
        f"A* biaya {a.cost}, langkah {a.steps}, melewati {block}: {block in a.path}",
        ok,
        "Rute dihitung ulang otomatis lewat jalur alternatif dengan biaya sesuai acuan Bellman-Ford.",
    )


def s3_exit_terdekat_tertutup() -> dict:
    g, s = Grid.default(), (1, 9)
    a0 = run_algorithm(g, s, "A*", "manhattan")
    g.toggle_exit((0, 9))
    ref = reference_min_cost(g, s)
    a1 = run_algorithm(g, s, "A*", "manhattan")
    ok = (
        a0.goal == (0, 9)
        and a0.cost == 1
        and a1.found
        and a1.goal != (0, 9)
        and a1.cost == ref
        and a1.cost > a0.cost
    )
    return _row(
        3,
        "Pintu keluar terdekat tertutup",
        f"Awal {s} di bawah pintu (0,9); pintu (0,9) lalu ditutup",
        f"Sebelum: biaya 1 ke (0,9). Sesudah: alihkan ke pintu lain, biaya {ref}",
        f"Sebelum: biaya {a0.cost} ke {a0.goal}. Sesudah: biaya {a1.cost} ke {a1.goal}",
        ok,
        "Multi-goal bekerja: heuristik menghitung jarak ke pintu keluar aktif terdekat sehingga rute otomatis dialihkan.",
    )


def s4_semua_exit_tertutup() -> dict:
    g, s = Grid.default(), DEFAULT_START
    g.close_all_exits()
    res = compare_all(g, s, repeats=1)
    ok = all(not r.found for r in res) and reference_min_cost(g, s) is None
    return _row(
        4,
        "Semua pintu keluar tertutup",
        f"Awal {s}; seluruh pintu keluar ditutup",
        "Semua algoritma melaporkan 'tidak ada rute' tanpa error atau loop",
        "Ditemukan: " + ", ".join(f"{r.label}={r.found}" for r in res),
        ok,
        "Kasus tanpa solusi ditangani aman setelah seluruh sel yang terjangkau selesai dieksplorasi.",
    )


def s5_biaya_medan() -> dict:
    layout = [list("#" * 10)] + [list("#" + "." * 8 + "#") for _ in range(8)] + [list("#" * 10)]
    for c in range(2, 8):
        layout[5][c] = "k"
    layout[5][9] = "E"
    g = Grid(layout)
    s = (5, 1)
    ref = reference_min_cost(g, s)
    b = run_algorithm(g, s, "BFS")
    a = run_algorithm(g, s, "A*", "manhattan")
    u = run_algorithm(g, s, "UCS")
    ok = ref is not None and a.cost == ref and u.cost == ref and b.cost > ref and b.steps < a.steps
    return _row(
        5,
        "Rute terpendek vs rute termurah (area rawan retak)",
        f"Grid 10x10, awal {s}, pintu (5,9); 6 sel rawan retak (biaya 5) di jalur lurus",
        f"A*/UCS biaya minimum {ref} lewat jalur memutar; BFS memilih jalur lurus lebih mahal",
        f"BFS: {b.steps} langkah, biaya {b.cost}; A*: {a.steps} langkah, biaya {a.cost}; UCS: {u.steps} langkah, biaya {u.cost}",
        ok,
        "Membuktikan rute terpendek secara jumlah langkah belum tentu termurah pada medan berbobot.",
    )


def s6_perbandingan_heuristik() -> dict:
    g, s = Grid.default(), (2, 2)
    ref = reference_min_cost(g, s)
    res = compare_all(g, s, repeats=1)
    m = _by(res, "A*", "manhattan")
    e = _by(res, "A*", "euclidean")
    c = _by(res, "A*", "chebyshev")
    u = _by(res, "UCS")
    ok = m.cost == e.cost == c.cost == ref and m.expanded <= u.expanded and e.expanded <= u.expanded and c.expanded <= u.expanded
    return _row(
        6,
        "Perbandingan heuristik A*",
        f"Denah bawaan, awal {s}; Manhattan, Euclidean, Chebyshev, dan UCS (h=0)",
        f"Ketiga heuristik optimal (biaya {ref}); node dikembangkan <= UCS",
        f"Node: Manhattan {m.expanded}, Euclidean {e.expanded}, Chebyshev {c.expanded}, UCS {u.expanded}",
        ok,
        "Heuristik admissible yang lebih ketat nilainya mempersempit ruang pencarian dibanding UCS.",
    )


def s7_validasi_input() -> dict:
    g = Grid.default()
    kasus = [((0, 0), "dinding"), ((25, 3), "di luar denah"), (("a", 2), "bukan angka"), ((10, 0), "pintu keluar")]
    ditolak = 0
    pesan: list[str] = []
    for pos, ket in kasus:
        try:
            g.validate_start(pos)
        except GridError:
            ditolak += 1
            pesan.append(f"{pos} [{ket}] -> ditolak")
    return _row(
        7,
        "Validasi masukan titik awal",
        "Titik awal: (0,0) dinding; (25,3) luar grid; ('a',2) non-angka; (10,0) pintu keluar",
        "Keempat masukan ditolak dengan GridError dan pesan jelas",
        f"{ditolak}/{len(kasus)} ditolak: " + "; ".join(pesan),
        ditolak == len(kasus),
        "Validasi input mencegah pencarian dijalankan pada state awal yang tidak sah.",
    )


ALL_SCENARIOS = [
    s1_denah_normal,
    s2_koridor_tertutup,
    s3_exit_terdekat_tertutup,
    s4_semua_exit_tertutup,
    s5_biaya_medan,
    s6_perbandingan_heuristik,
    s7_validasi_input,
]


def run_all() -> list[dict]:
    return [fn() for fn in ALL_SCENARIOS]
