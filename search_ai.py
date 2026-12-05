"""Modul inti AI pencarian jalur robot gudang (A*, Dijkstra, Greedy BFS, BFS)."""

from __future__ import annotations

from collections import deque
from pathlib import Path
import heapq
import json
import math
import random
import time
from typing import Any

MIN_GRID = 10
MAX_GRID = 25
SQRT2 = math.sqrt(2.0)

TERRAIN_COSTS: dict[str, float | None] = {
    "empty": 1.0,
    "busy": 3.0,
    "slow": 5.0,
    "wall": None,
}
TERRAIN_LABELS: dict[str, str] = {
    "empty": "Lorong Normal",
    "busy": "Zona Padat",
    "slow": "Bongkar Muat",
    "wall": "Rak / Dinding",
}
ALGO_LABELS: dict[str, str] = {
    "astar": "A* (A-Star)",
    "dijkstra": "Dijkstra",
    "greedy": "Greedy Best-First Search",
    "bfs": "Breadth-First Search (BFS)",
}

CARDINAL_DIRS = ((-1, 0), (0, 1), (1, 0), (0, -1))
DIAGONAL_DIRS = ((-1, -1), (-1, 1), (1, 1), (1, -1))
SCENARIOS_FILE = Path(__file__).resolve().parent / "data" / "scenarios.json"

Coord = tuple[int, int]


class GridMap:
    """Representasi peta gudang 2D berbobot."""

    def __init__(
        self,
        rows: int,
        cols: int,
        cells: list[list[str]],
        start: Coord,
        goal: Coord,
    ) -> None:
        self.rows = rows
        self.cols = cols
        self.cells = cells
        self.start = start
        self.goal = goal

    def is_walkable(self, r: int, c: int) -> bool:
        """True jika sel masih dalam peta dan bukan rak/dinding."""
        return 0 <= r < self.rows and 0 <= c < self.cols and self.cells[r][c] != "wall"

    def cell_cost(self, r: int, c: int) -> float:
        """Mengembalikan bobot biaya masuk ke sel tujuan."""
        cost = TERRAIN_COSTS.get(self.cells[r][c])
        if cost is None:
            raise ValueError(f"Sel ({r}, {c}) adalah dinding sehingga tidak bisa dilalui.")
        return cost

    def get_neighbors(self, node: Coord, allow_diagonal: bool = False) -> list[tuple[Coord, float]]:
        """Mengembalikan tetangga valid beserta biaya perpindahan."""
        r, c = node
        neighbors: list[tuple[Coord, float]] = []

        for dr, dc in CARDINAL_DIRS:
            nr, nc = r + dr, c + dc
            if self.is_walkable(nr, nc):
                neighbors.append(((nr, nc), self.cell_cost(nr, nc)))

        if allow_diagonal:
            for dr, dc in DIAGONAL_DIRS:
                nr, nc = r + dr, c + dc
                if not self.is_walkable(nr, nc):
                    continue
                # Aturan no corner-cutting: dua sel ortogonal pengapit tidak boleh dinding
                if self.is_walkable(r + dr, c) and self.is_walkable(r, c + dc):
                    neighbors.append(((nr, nc), SQRT2 * self.cell_cost(nr, nc)))

        return neighbors


def manhattan(a: Coord, b: Coord) -> float:
    """Jarak Manhattan (L1) untuk gerak 4-arah."""
    return float(abs(a[0] - b[0]) + abs(a[1] - b[1]))


def euclidean(a: Coord, b: Coord) -> float:
    """Jarak garis lurus Euclidean (L2)."""
    return math.hypot(a[0] - b[0], a[1] - b[1])


def octile(a: Coord, b: Coord) -> float:
    """Jarak Octile untuk gerak 8-arah dengan langkah diagonal sqrt(2)."""
    dx = abs(a[0] - b[0])
    dy = abs(a[1] - b[1])
    return float((dx + dy) + (SQRT2 - 2.0) * min(dx, dy))


HEURISTICS = {
    "manhattan": manhattan,
    "euclidean": euclidean,
    "octile": octile,
}


def check_admissibility(heuristic_name: str | None, allow_diagonal: bool) -> dict[str, Any]:
    """Memeriksa apakah heuristik bersifat admissible pada mode gerak yang dipilih."""
    if not heuristic_name:
        return {
            "admissible": True,
            "status": "Tanpa Heuristik",
            "message": "Algoritma tidak menggunakan fungsi heuristik.",
        }

    key = heuristic_name.strip().lower()
    if key == "manhattan" and allow_diagonal:
        return {
            "admissible": False,
            "status": "Tidak Admissible",
            "message": (
                "Manhattan menaksir gerak diagonal sebesar 2.0, sedangkan biaya diagonal "
                "sebenarnya adalah akar(2) ~= 1.414 sehingga hasil A* tidak dijamin optimal."
            ),
        }
    if key == "octile" and not allow_diagonal:
        return {
            "admissible": True,
            "status": "Admissible (Konservatif)",
            "message": "Octile tetap admissible pada gerak 4-arah, tetapi lebih longgar daripada Manhattan.",
        }
    return {
        "admissible": True,
        "status": "Admissible",
        "message": f"Heuristik {key.capitalize()} tidak melebihi biaya terpendek sebenarnya (h(n) <= h*(n)).",
    }


def _reconstruct_path(came_from: dict[Coord, Coord | None], goal: Coord) -> list[list[int]]:
    path: list[list[int]] = []
    cur: Coord | None = goal
    while cur is not None:
        path.append([cur[0], cur[1]])
        cur = came_from.get(cur)
    path.reverse()
    return path


def _path_cost(grid: GridMap, path: list[list[int]]) -> float:
    if len(path) <= 1:
        return 0.0
    total = 0.0
    for idx in range(1, len(path)):
        pr, pc = path[idx - 1]
        cr, cc = path[idx]
        factor = SQRT2 if (pr != cr and pc != cc) else 1.0
        total += factor * grid.cell_cost(cr, cc)
    return round(total, 4)


def _step_record(
    order: int,
    node: Coord,
    g: float,
    h: float,
    f: float,
    parent: Coord | None,
    terrain: str,
) -> dict[str, Any]:
    return {
        "order": order,
        "node": [node[0], node[1]],
        "g": round(g, 4),
        "h": round(h, 4),
        "f": round(f, 4),
        "parent": [parent[0], parent[1]] if parent is not None else None,
        "terrain": terrain,
    }


def _build_trace(
    explored: list[dict[str, Any]],
    found: bool,
    path: list[list[int]],
    total_cost: float | None,
    algo_label: str,
) -> list[dict[str, Any]]:
    if not explored:
        return []
    n = len(explored)
    if n <= 9:
        indices = list(range(n))
    else:
        raw = [0, 1, 2, n // 4, n // 2, (3 * n) // 4, n - 2, n - 1]
        indices = sorted({i for i in raw if 0 <= i < n})

    rows: list[dict[str, Any]] = []
    for idx in indices:
        st = explored[idx]
        note = f"Ekspansi ke-{st['order']}"
        if st["order"] == 1:
            note = "Titik awal (Start)"
        elif found and path and st["node"] == path[-1]:
            note = "Mencapai Goal"
        rows.append(
            {
                "order": st["order"],
                "node": st["node"],
                "terrain": TERRAIN_LABELS.get(st["terrain"], st["terrain"]),
                "g": round(st["g"], 2),
                "h": round(st["h"], 2),
                "f": round(st["f"], 2),
                "note": note,
            }
        )

    rows.append(
        {
            "order": n + 1,
            "node": path[-1] if found and path else explored[-1]["node"],
            "terrain": "Ringkasan",
            "g": round(total_cost, 2) if total_cost is not None else None,
            "h": 0.0 if found else None,
            "f": round(total_cost, 2) if total_cost is not None else None,
            "note": (
                f"{algo_label}: rute {len(path) - 1} langkah, biaya {round(total_cost, 2)}."
                if found and total_cost is not None
                else f"{algo_label}: tidak ada jalur menuju Goal."
            ),
        }
    )
    return rows


def _build_explanation(
    algorithm: str,
    heuristic: str | None,
    allow_diagonal: bool,
    admissibility: dict[str, Any],
    found: bool,
    path_steps: int,
    total_cost: float | None,
    expanded_count: int,
) -> tuple[str, str]:
    mode = "8-arah (diagonal tanpa potong sudut)" if allow_diagonal else "4-arah"
    if not found:
        explanation = (
            f"Seluruh {expanded_count} simpul yang bisa dijangkau pada gerak {mode} telah diperiksa, "
            "tetapi antrean pencarian habis sebelum mencapai Goal sehingga rute dinyatakan tidak tersedia."
        )
    elif algorithm == "astar":
        extra = (
            "Karena heuristik admissible, biaya rute ini dijamin paling minimum."
            if admissibility["admissible"]
            else "Heuristik tidak admissible pada mode 8-arah sehingga optimalitas tidak dijamin."
        )
        explanation = (
            f"A* menggabungkan biaya aktual g(n) dan estimasi {heuristic} h(n) dalam f(n) = g(n) + h(n) "
            f"pada mode {mode}. Hasilnya rute {path_steps} langkah dengan biaya {round(total_cost or 0.0, 2)} "
            f"setelah mengeksplorasi {expanded_count} simpul. {extra}"
        )
    elif algorithm == "dijkstra":
        explanation = (
            f"Dijkstra memperluas simpul berdasarkan biaya kumulatif g(n) terkecil tanpa heuristik pada mode {mode}. "
            f"Ditemukan rute optimal {path_steps} langkah berbiaya {round(total_cost or 0.0, 2)} "
            f"dengan {expanded_count} simpul dieksplorasi."
        )
    elif algorithm == "greedy":
        explanation = (
            f"Greedy BFS hanya memprioritaskan nilai h(n) ({heuristic}) tanpa memperhitungkan g(n). "
            f"Pada mode {mode}, robot menelusuri {expanded_count} simpul dan memperoleh rute {path_steps} langkah "
            f"dengan biaya riil {round(total_cost or 0.0, 2)}."
        )
    else:
        explanation = (
            f"BFS menelusuri grid lapis demi lapis memakai antrean FIFO tanpa membaca bobot medan. "
            f"Ditemukan rute terpendek {path_steps} langkah setelah mengeksplorasi {expanded_count} simpul, "
            f"namun total biaya medan mencapai {round(total_cost or 0.0, 2)}."
        )

    limitations = {
        "astar": "Perlu memori untuk Open Set dan g-score, serta optimalitasnya bergantung pada sifat admissible heuristik.",
        "dijkstra": "Tidak memakai heuristik penunjuk arah sehingga meluas ke segala sisi dan lambat pada peta besar.",
        "greedy": "Mengabaikan biaya g(n) sehingga mudah masuk ke jalur mahal atau jebakan cekung.",
        "bfs": "Menganggap semua petak berbobot sama sehingga sering memilih jalan pintas melewati zona mahal.",
    }
    return explanation, limitations[algorithm]


def _make_result(
    grid: GridMap,
    algorithm: str,
    heuristic: str | None,
    allow_diagonal: bool,
    admissibility: dict[str, Any],
    found: bool,
    path: list[list[int]],
    total_cost: float | None,
    explored: list[dict[str, Any]],
    peak_frontier: int,
    elapsed_ms: float,
) -> dict[str, Any]:
    path_steps = max(0, len(path) - 1) if found else 0
    algo_label = ALGO_LABELS[algorithm]
    explanation, limitation = _build_explanation(
        algorithm, heuristic, allow_diagonal, admissibility, found, path_steps, total_cost, len(explored)
    )
    return {
        "algorithm": algorithm,
        "algorithm_label": algo_label,
        "heuristic": heuristic,
        "allow_diagonal": allow_diagonal,
        "admissibility": admissibility,
        "found": found,
        "path": path,
        "path_steps": path_steps,
        "total_cost": total_cost,
        "expanded_count": len(explored),
        "peak_frontier": peak_frontier,
        "runtime_ms": round(elapsed_ms, 4),
        "explored": explored,
        "trace": _build_trace(explored, found, path, total_cost, algo_label),
        "explanation": explanation,
        "limitation": limitation,
    }


def astar_search(grid: GridMap, heuristic: str = "manhattan", allow_diagonal: bool = False) -> dict[str, Any]:
    """Menjalankan algoritma A*: f(n) = g(n) + h(n)."""
    t0 = time.perf_counter()
    h_fn = HEURISTICS[heuristic]
    admissibility = check_admissibility(heuristic, allow_diagonal)
    start, goal = grid.start, grid.goal
    start_h = h_fn(start, goal)

    counter = 0
    open_heap: list[tuple[float, float, int, Coord]] = [(start_h, start_h, counter, start)]
    came_from: dict[Coord, Coord | None] = {start: None}
    g_scores: dict[Coord, float] = {start: 0.0}
    closed: set[Coord] = set()
    explored: list[dict[str, Any]] = []
    peak_frontier = 1
    found = False

    while open_heap:
        peak_frontier = max(peak_frontier, len(open_heap))
        _, _, _, cur = heapq.heappop(open_heap)
        if cur in closed:
            continue
        closed.add(cur)

        cur_g = g_scores[cur]
        cur_h = h_fn(cur, goal)
        explored.append(_step_record(len(explored) + 1, cur, cur_g, cur_h, cur_g + cur_h, came_from[cur], grid.cells[cur[0]][cur[1]]))
        if cur == goal:
            found = True
            break

        for nxt, step_cost in grid.get_neighbors(cur, allow_diagonal):
            if nxt in closed:
                continue
            cand_g = cur_g + step_cost
            if cand_g < g_scores.get(nxt, float("inf")):
                came_from[nxt] = cur
                g_scores[nxt] = cand_g
                nh = h_fn(nxt, goal)
                counter += 1
                heapq.heappush(open_heap, (cand_g + nh, nh, counter, nxt))

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    path = _reconstruct_path(came_from, goal) if found else []
    total_cost = round(g_scores[goal], 4) if found else None
    return _make_result(grid, "astar", heuristic, allow_diagonal, admissibility, found, path, total_cost, explored, peak_frontier, elapsed_ms)


def dijkstra_search(grid: GridMap, allow_diagonal: bool = False) -> dict[str, Any]:
    """Menjalankan algoritma Dijkstra (Uniform Cost Search, h = 0)."""
    t0 = time.perf_counter()
    admissibility = check_admissibility(None, allow_diagonal)
    start, goal = grid.start, grid.goal

    counter = 0
    open_heap: list[tuple[float, int, Coord]] = [(0.0, counter, start)]
    came_from: dict[Coord, Coord | None] = {start: None}
    g_scores: dict[Coord, float] = {start: 0.0}
    closed: set[Coord] = set()
    explored: list[dict[str, Any]] = []
    peak_frontier = 1
    found = False

    while open_heap:
        peak_frontier = max(peak_frontier, len(open_heap))
        _, _, cur = heapq.heappop(open_heap)
        if cur in closed:
            continue
        closed.add(cur)

        cur_g = g_scores[cur]
        explored.append(_step_record(len(explored) + 1, cur, cur_g, 0.0, cur_g, came_from[cur], grid.cells[cur[0]][cur[1]]))
        if cur == goal:
            found = True
            break

        for nxt, step_cost in grid.get_neighbors(cur, allow_diagonal):
            if nxt in closed:
                continue
            cand_g = cur_g + step_cost
            if cand_g < g_scores.get(nxt, float("inf")):
                came_from[nxt] = cur
                g_scores[nxt] = cand_g
                counter += 1
                heapq.heappush(open_heap, (cand_g, counter, nxt))

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    path = _reconstruct_path(came_from, goal) if found else []
    total_cost = round(g_scores[goal], 4) if found else None
    return _make_result(grid, "dijkstra", None, allow_diagonal, admissibility, found, path, total_cost, explored, peak_frontier, elapsed_ms)


def greedy_search(grid: GridMap, heuristic: str = "manhattan", allow_diagonal: bool = False) -> dict[str, Any]:
    """Menjalankan Greedy Best-First Search: f(n) = h(n)."""
    t0 = time.perf_counter()
    h_fn = HEURISTICS[heuristic]
    admissibility = {
        "admissible": False,
        "status": "Tidak Menjamin Optimal",
        "message": "Greedy BFS hanya memakai h(n) dan mengabaikan biaya g(n).",
    }
    start, goal = grid.start, grid.goal

    counter = 0
    open_heap: list[tuple[float, int, Coord]] = [(h_fn(start, goal), counter, start)]
    came_from: dict[Coord, Coord | None] = {start: None}
    g_scores: dict[Coord, float] = {start: 0.0}
    discovered: set[Coord] = {start}
    closed: set[Coord] = set()
    explored: list[dict[str, Any]] = []
    peak_frontier = 1
    found = False

    while open_heap:
        peak_frontier = max(peak_frontier, len(open_heap))
        cur_h, _, cur = heapq.heappop(open_heap)
        if cur in closed:
            continue
        closed.add(cur)

        cur_g = g_scores[cur]
        explored.append(_step_record(len(explored) + 1, cur, cur_g, cur_h, cur_h, came_from[cur], grid.cells[cur[0]][cur[1]]))
        if cur == goal:
            found = True
            break

        for nxt, step_cost in grid.get_neighbors(cur, allow_diagonal):
            if nxt in discovered:
                continue
            discovered.add(nxt)
            came_from[nxt] = cur
            g_scores[nxt] = cur_g + step_cost
            counter += 1
            heapq.heappush(open_heap, (h_fn(nxt, goal), counter, nxt))

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    path = _reconstruct_path(came_from, goal) if found else []
    total_cost = _path_cost(grid, path) if found else None
    return _make_result(grid, "greedy", heuristic, allow_diagonal, admissibility, found, path, total_cost, explored, peak_frontier, elapsed_ms)


def bfs_search(grid: GridMap, allow_diagonal: bool = False) -> dict[str, Any]:
    """Menjalankan Breadth-First Search (FIFO) tanpa bobot medan."""
    t0 = time.perf_counter()
    admissibility = {
        "admissible": False,
        "status": "Tanpa Bobot Medan",
        "message": "BFS meminimalkan jumlah langkah tanpa membaca bobot medan.",
    }
    start, goal = grid.start, grid.goal

    queue: deque[Coord] = deque([start])
    came_from: dict[Coord, Coord | None] = {start: None}
    depth_map: dict[Coord, int] = {start: 0}
    actual_g: dict[Coord, float] = {start: 0.0}
    visited: set[Coord] = {start}
    explored: list[dict[str, Any]] = []
    peak_frontier = 1
    found = False

    while queue:
        peak_frontier = max(peak_frontier, len(queue))
        cur = queue.popleft()
        cur_depth = depth_map[cur]
        explored.append(_step_record(len(explored) + 1, cur, actual_g[cur], 0.0, float(cur_depth), came_from[cur], grid.cells[cur[0]][cur[1]]))
        if cur == goal:
            found = True
            break

        for nxt, step_cost in grid.get_neighbors(cur, allow_diagonal):
            if nxt in visited:
                continue
            visited.add(nxt)
            came_from[nxt] = cur
            depth_map[nxt] = cur_depth + 1
            actual_g[nxt] = actual_g[cur] + step_cost
            queue.append(nxt)

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    path = _reconstruct_path(came_from, goal) if found else []
    total_cost = _path_cost(grid, path) if found else None
    return _make_result(grid, "bfs", None, allow_diagonal, admissibility, found, path, total_cost, explored, peak_frontier, elapsed_ms)


def run_search(
    grid: GridMap,
    algorithm: str = "astar",
    heuristic: str = "manhattan",
    allow_diagonal: bool = False,
) -> dict[str, Any]:
    """Dispatcher untuk menjalankan salah satu algoritma pencarian."""
    algo = algorithm.strip().lower()
    if algo == "astar":
        return astar_search(grid, heuristic=heuristic, allow_diagonal=allow_diagonal)
    if algo == "dijkstra":
        return dijkstra_search(grid, allow_diagonal=allow_diagonal)
    if algo == "greedy":
        return greedy_search(grid, heuristic=heuristic, allow_diagonal=allow_diagonal)
    if algo == "bfs":
        return bfs_search(grid, allow_diagonal=allow_diagonal)
    raise ValueError(f"Algoritma '{algorithm}' tidak didukung.")


def compare_algorithms(
    grid: GridMap,
    heuristic: str = "manhattan",
    allow_diagonal: bool = False,
) -> dict[str, Any]:
    """Membandingkan A*, Dijkstra, Greedy BFS, dan BFS pada peta yang sama."""
    results = [
        astar_search(grid, heuristic=heuristic, allow_diagonal=allow_diagonal),
        dijkstra_search(grid, allow_diagonal=allow_diagonal),
        greedy_search(grid, heuristic=heuristic, allow_diagonal=allow_diagonal),
        bfs_search(grid, allow_diagonal=allow_diagonal),
    ]
    dijkstra_res = results[1]
    optimal_cost = dijkstra_res["total_cost"]

    rows: list[dict[str, Any]] = []
    for res in results:
        is_opt = (not dijkstra_res["found"] and not res["found"]) or (
            res["found"]
            and optimal_cost is not None
            and res["total_cost"] is not None
            and abs(res["total_cost"] - optimal_cost) < 1e-4
        )
        rows.append(
            {
                "algorithm": res["algorithm"],
                "algorithm_label": res["algorithm_label"],
                "heuristic": res["heuristic"] or "-",
                "found": res["found"],
                "path_steps": res["path_steps"],
                "total_cost": res["total_cost"],
                "expanded_count": res["expanded_count"],
                "peak_frontier": res["peak_frontier"],
                "runtime_ms": res["runtime_ms"],
                "is_optimal": is_opt,
                "admissibility": res["admissibility"],
                "path": res["path"],
            }
        )

    astar_row, dijkstra_row, greedy_row, bfs_row = rows
    sav_dijk = (
        round(((dijkstra_row["expanded_count"] - astar_row["expanded_count"]) / dijkstra_row["expanded_count"]) * 100.0, 2)
        if dijkstra_row["expanded_count"] > 0
        else 0.0
    )
    sav_bfs = (
        round(((bfs_row["expanded_count"] - astar_row["expanded_count"]) / bfs_row["expanded_count"]) * 100.0, 2)
        if bfs_row["expanded_count"] > 0
        else 0.0
    )

    if not dijkstra_row["found"]:
        summary = "Keempat algoritma menyimpulkan titik Goal tidak dapat dijangkau karena jalur tertutup penuh."
    else:
        parts = [f"Biaya rute optimal pada peta ini adalah {round(optimal_cost or 0.0, 2)} (dicapai oleh Dijkstra)."]
        if astar_row["is_optimal"]:
            parts.append(
                f"A* ({heuristic}) turut mencapai biaya optimal dengan {astar_row['expanded_count']} simpul "
                f"(hemat {sav_dijk}% dibanding Dijkstra yang memeriksa {dijkstra_row['expanded_count']} simpul)."
            )
        else:
            parts.append(
                f"A* ({heuristic}) mengeksplorasi {astar_row['expanded_count']} simpul namun menghasilkan biaya "
                f"sub-optimal {round(astar_row['total_cost'] or 0.0, 2)} karena heuristik tidak admissible."
            )
        if bfs_row["total_cost"] is not None and not bfs_row["is_optimal"]:
            parts.append(
                f"BFS mengambil jalur {bfs_row['path_steps']} langkah tetapi biayanya membengkak ke {round(bfs_row['total_cost'], 2)}."
            )
        if greedy_row["total_cost"] is not None and not greedy_row["is_optimal"]:
            parts.append(
                f"Greedy BFS menghasilkan biaya sub-optimal {round(greedy_row['total_cost'], 2)}."
            )
        summary = " ".join(parts)

    return {
        "heuristic": heuristic,
        "allow_diagonal": allow_diagonal,
        "optimal_cost": optimal_cost,
        "astar_savings_vs_dijkstra_pct": sav_dijk,
        "astar_savings_vs_bfs_pct": sav_bfs,
        "summary": summary,
        "algorithms": rows,
    }


def compare_heuristics(grid: GridMap, allow_diagonal: bool = False) -> list[dict[str, Any]]:
    """Membandingkan A* pada tiga fungsi heuristik (Manhattan, Euclidean, Octile)."""
    opt_cost = dijkstra_search(grid, allow_diagonal=allow_diagonal)["total_cost"]
    out: list[dict[str, Any]] = []
    for h_name in ("manhattan", "euclidean", "octile"):
        res = astar_search(grid, heuristic=h_name, allow_diagonal=allow_diagonal)
        is_opt = (not res["found"] and opt_cost is None) or (
            res["found"]
            and opt_cost is not None
            and res["total_cost"] is not None
            and abs(res["total_cost"] - opt_cost) < 1e-4
        )
        out.append(
            {
                "heuristic": h_name,
                "admissibility": res["admissibility"],
                "found": res["found"],
                "path_steps": res["path_steps"],
                "total_cost": res["total_cost"],
                "expanded_count": res["expanded_count"],
                "runtime_ms": res["runtime_ms"],
                "is_optimal": is_opt,
            }
        )
    return out


def load_scenarios() -> list[dict[str, Any]]:
    """Memuat daftar skenario preset dari data/scenarios.json."""
    with SCENARIOS_FILE.open("r", encoding="utf-8") as fh:
        return list(json.load(fh).get("scenarios", []))


def get_scenario(scenario_id: str) -> dict[str, Any] | None:
    """Mengambil satu skenario berdasarkan ID."""
    for sc in load_scenarios():
        if sc.get("id") == scenario_id:
            return sc
    return None


def generate_random_map(
    rows: int = 15,
    cols: int = 15,
    obstacle_ratio: float = 0.22,
    seed: int | None = None,
) -> dict[str, Any]:
    """Membuat peta gudang acak dengan Start/Goal dan area sekitarnya terbuka."""
    rng = random.Random(seed)
    start: Coord = (1, 1)
    goal: Coord = (rows - 2, cols - 2)
    cells: list[list[str]] = []

    for r in range(rows):
        row_cells: list[str] = []
        for c in range(cols):
            if (r, c) in (start, goal):
                row_cells.append("empty")
                continue
            roll = rng.random()
            if roll < obstacle_ratio:
                row_cells.append("wall")
            elif roll < obstacle_ratio + 0.14:
                row_cells.append("busy")
            elif roll < obstacle_ratio + 0.22:
                row_cells.append("slow")
            else:
                row_cells.append("empty")
        cells.append(row_cells)

    for sr, sc in (start, goal):
        for dr, dc in ((0, 0), *CARDINAL_DIRS):
            nr, nc = sr + dr, sc + dc
            if 0 <= nr < rows and 0 <= nc < cols and cells[nr][nc] == "wall":
                cells[nr][nc] = "empty"

    return {
        "id": "random_warehouse",
        "name": f"Peta Gudang Acak ({rows}x{cols})",
        "rows": rows,
        "cols": cols,
        "start": [start[0], start[1]],
        "goal": [goal[0], goal[1]],
        "cells": cells,
    }


def _check_int(value: Any, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"Nilai '{name}' harus berupa bilangan bulat.")
    return value


def _check_coord(raw: Any, name: str, rows: int, cols: int) -> Coord:
    if not isinstance(raw, (list, tuple)) or len(raw) != 2:
        raise ValueError(f"Koordinat '{name}' harus berbentuk [baris, kolom].")
    r = _check_int(raw[0], name)
    c = _check_int(raw[1], name)
    if not (0 <= r < rows and 0 <= c < cols):
        raise ValueError(f"Koordinat '{name}' ({r}, {c}) di luar batas peta {rows}x{cols}.")
    return (r, c)


def validate_payload(payload: Any, require_algorithm: bool = True) -> tuple[GridMap, str, str, bool]:
    """Memvalidasi JSON input untuk endpoint /api/solve dan /api/compare."""
    if not isinstance(payload, dict):
        raise ValueError("Payload harus berupa objek JSON.")

    rows = _check_int(payload.get("rows"), "rows")
    cols = _check_int(payload.get("cols"), "cols")
    if not (MIN_GRID <= rows <= MAX_GRID) or not (MIN_GRID <= cols <= MAX_GRID):
        raise ValueError(f"Ukuran grid harus di antara {MIN_GRID}x{MIN_GRID} dan {MAX_GRID}x{MAX_GRID}.")

    raw_cells = payload.get("cells")
    if not isinstance(raw_cells, list) or len(raw_cells) != rows:
        raise ValueError(f"Matriks 'cells' harus memiliki tepat {rows} baris.")

    cells: list[list[str]] = []
    for r_idx, row in enumerate(raw_cells):
        if not isinstance(row, list) or len(row) != cols:
            raise ValueError(f"Baris ke-{r_idx} pada 'cells' harus memiliki {cols} kolom.")
        clean_row: list[str] = []
        for c_idx, val in enumerate(row):
            cell_type = val.strip().lower() if isinstance(val, str) else val
            if cell_type not in TERRAIN_COSTS:
                raise ValueError(f"Jenis medan tidak valid pada sel ({r_idx}, {c_idx}): {val!r}.")
            clean_row.append(cell_type)
        cells.append(clean_row)

    start = _check_coord(payload.get("start"), "start", rows, cols)
    goal = _check_coord(payload.get("goal"), "goal", rows, cols)
    if cells[start[0]][start[1]] == "wall":
        raise ValueError("Titik Start tidak boleh berada di atas rak/dinding.")
    if cells[goal[0]][goal[1]] == "wall":
        raise ValueError("Titik Goal tidak boleh berada di atas rak/dinding.")
    if start == goal:
        raise ValueError("Titik Start dan Goal tidak boleh berada di koordinat yang sama.")

    raw_algo = payload.get("algorithm", "astar")
    if not isinstance(raw_algo, str):
        raise ValueError("Parameter 'algorithm' harus berupa teks.")
    algorithm = raw_algo.strip().lower()
    if require_algorithm and algorithm not in ALGO_LABELS:
        raise ValueError(f"Algoritma '{raw_algo}' tidak dikenali.")

    raw_heur = payload.get("heuristic", "manhattan")
    if not isinstance(raw_heur, str):
        raise ValueError("Parameter 'heuristic' harus berupa teks.")
    heuristic = raw_heur.strip().lower()
    if heuristic not in HEURISTICS:
        raise ValueError(f"Heuristik '{raw_heur}' tidak dikenali.")

    allow_diagonal = payload.get("allow_diagonal", False)
    if not isinstance(allow_diagonal, bool):
        raise ValueError("Parameter 'allow_diagonal' harus bernilai boolean.")

    return GridMap(rows=rows, cols=cols, cells=cells, start=start, goal=goal), algorithm, heuristic, allow_diagonal


def validate_random_payload(payload: Any) -> tuple[int, int, float, int | None]:
    """Memvalidasi parameter pembuatan peta gudang acak."""
    if not isinstance(payload, dict):
        raise ValueError("Payload peta acak harus berupa objek JSON.")

    rows = _check_int(payload.get("rows", 15), "rows")
    cols = _check_int(payload.get("cols", 15), "cols")
    if not (MIN_GRID <= rows <= MAX_GRID) or not (MIN_GRID <= cols <= MAX_GRID):
        raise ValueError(f"Ukuran peta acak harus antara {MIN_GRID} dan {MAX_GRID}.")

    ratio = payload.get("obstacle_ratio", 0.22)
    if isinstance(ratio, bool) or not isinstance(ratio, (int, float)):
        raise ValueError("Parameter 'obstacle_ratio' harus berupa angka.")
    ratio_f = float(ratio)
    if not (0.0 <= ratio_f <= 0.45):
        raise ValueError("Kepadatan rintangan harus di antara 0.0 dan 0.45.")

    seed = payload.get("seed")
    if seed is not None:
        seed = _check_int(seed, "seed")
    return rows, cols, ratio_f, seed
