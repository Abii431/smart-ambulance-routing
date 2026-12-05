"""Modul inti AI: implementasi BFS, DFS, UCS (Dijkstra), Greedy BFS, dan A* multi-goal."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
import heapq
import itertools
import math
import time

from grid import Grid, Pos

HEURISTICS = {
    "manhattan": lambda a, b: abs(a[0] - b[0]) + abs(a[1] - b[1]),
    "euclidean": lambda a, b: math.hypot(a[0] - b[0], a[1] - b[1]),
    "chebyshev": lambda a, b: max(abs(a[0] - b[0]), abs(a[1] - b[1])),
}

ALGORITHM_LABELS = {
    "BFS": "BFS (Breadth First Search)",
    "DFS": "DFS (Depth First Search)",
    "UCS": "UCS / Dijkstra (Uniform Cost Search)",
    "Greedy": "Greedy Best First Search",
    "A*": "A* (A-Star)",
}

USES_HEURISTIC = {"Greedy", "A*"}


@dataclass
class SearchResult:
    algorithm: str
    heuristic: str | None
    found: bool
    path: list[Pos] = field(default_factory=list)
    cost: int = 0
    steps: int = 0
    expanded: int = 0
    explored: list[Pos] = field(default_factory=list)
    goal: Pos | None = None
    time_ms: float = 0.0
    message: str = ""
    node_metrics: dict[Pos, tuple[float, float, float]] = field(default_factory=dict)

    @property
    def label(self) -> str:
        return f"{self.algorithm} ({self.heuristic})" if self.heuristic else self.algorithm


def make_heuristic(name: str | None, goals: list[Pos]):
    """Menghasilkan fungsi h(n) = jarak minimum ke pintu keluar aktif terdekat."""
    if not name or not goals:
        return lambda _pos: 0.0
    fn = HEURISTICS[name]
    return lambda pos: float(min(fn(pos, g) for g in goals))


def path_cost(grid: Grid, path: list[Pos]) -> int:
    """Total biaya rute = jumlah biaya sel yang dimasuki (sel awal tidak dihitung)."""
    return sum(grid.cost(p) for p in path[1:])


def _reconstruct(parent: dict[Pos, Pos | None], goal: Pos) -> list[Pos]:
    path: list[Pos] = []
    node: Pos | None = goal
    while node is not None:
        path.append(node)
        node = parent[node]
    path.reverse()
    return path


def _finish(
    grid: Grid,
    algo: str,
    heuristic: str | None,
    parent: dict[Pos, Pos | None],
    goal: Pos | None,
    explored: list[Pos],
    metrics: dict[Pos, tuple[float, float, float]],
) -> SearchResult:
    if goal is None:
        return SearchResult(
            algorithm=algo,
            heuristic=heuristic,
            found=False,
            expanded=len(explored),
            explored=explored,
            message="Tidak ada rute: semua pintu keluar tertutup atau titik awal terkurung.",
            node_metrics=metrics,
        )
    path = _reconstruct(parent, goal)
    return SearchResult(
        algorithm=algo,
        heuristic=heuristic,
        found=True,
        path=path,
        cost=path_cost(grid, path),
        steps=len(path) - 1,
        expanded=len(explored),
        explored=explored,
        goal=goal,
        message="Rute ditemukan.",
        node_metrics=metrics,
    )


def bfs(grid: Grid, start: Pos) -> SearchResult:
    """Breadth-First Search: FIFO lapis demi lapis tanpa bobot sel."""
    goals = set(grid.active_exits())
    frontier = deque([start])
    parent: dict[Pos, Pos | None] = {start: None}
    g_actual: dict[Pos, int] = {start: 0}
    depth_map: dict[Pos, int] = {start: 0}
    explored: list[Pos] = []
    metrics: dict[Pos, tuple[float, float, float]] = {}

    while frontier:
        cur = frontier.popleft()
        explored.append(cur)
        metrics[cur] = (float(g_actual[cur]), 0.0, float(depth_map[cur]))
        if cur in goals:
            return _finish(grid, "BFS", None, parent, cur, explored, metrics)
        for nb in grid.neighbors(cur):
            if nb not in parent:
                parent[nb] = cur
                g_actual[nb] = g_actual[cur] + grid.cost(nb)
                depth_map[nb] = depth_map[cur] + 1
                frontier.append(nb)

    return _finish(grid, "BFS", None, parent, None, explored, metrics)


def dfs(grid: Grid, start: Pos) -> SearchResult:
    """Depth-First Search: menelusuri cabang terdalam menggunakan tumpukan (stack)."""
    goals = set(grid.active_exits())
    stack: list[tuple[Pos, Pos | None, int, int]] = [(start, None, 0, 0)]
    parent: dict[Pos, Pos | None] = {}
    explored: list[Pos] = []
    metrics: dict[Pos, tuple[float, float, float]] = {}

    while stack:
        cur, par, cur_g, depth = stack.pop()
        if cur in parent:
            continue
        parent[cur] = par
        explored.append(cur)
        metrics[cur] = (float(cur_g), 0.0, float(depth))
        if cur in goals:
            return _finish(grid, "DFS", None, parent, cur, explored, metrics)
        for nb in reversed(grid.neighbors(cur)):
            if nb not in parent:
                stack.append((nb, cur, cur_g + grid.cost(nb), depth + 1))

    return _finish(grid, "DFS", None, parent, None, explored, metrics)


def _best_first(grid: Grid, start: Pos, algo: str, heuristic: str | None) -> SearchResult:
    goals = grid.active_exits()
    goal_set = set(goals)
    h_name = heuristic if algo in USES_HEURISTIC else None
    h_fn = make_heuristic(h_name, goals)

    def priority(g_val: float, h_val: float) -> float:
        if algo == "UCS":
            return g_val
        if algo == "Greedy":
            return h_val
        return g_val + h_val

    counter = itertools.count()
    g_cost: dict[Pos, int] = {start: 0}
    parent: dict[Pos, Pos | None] = {start: None}
    closed: set[Pos] = set()
    explored: list[Pos] = []
    metrics: dict[Pos, tuple[float, float, float]] = {}

    h0 = h_fn(start)
    heap: list[tuple[float, float, int, Pos]] = [(priority(0.0, h0), h0, next(counter), start)]

    while heap:
        _, _, _, cur = heapq.heappop(heap)
        if cur in closed:
            continue
        closed.add(cur)
        cur_g = float(g_cost[cur])
        cur_h = h_fn(cur)
        explored.append(cur)
        metrics[cur] = (cur_g, cur_h, priority(cur_g, cur_h))

        if cur in goal_set:
            return _finish(grid, algo, h_name, parent, cur, explored, metrics)

        for nb in grid.neighbors(cur):
            new_g = g_cost[cur] + grid.cost(nb)
            if algo == "Greedy":
                if nb in parent:
                    continue
            elif nb in g_cost and new_g >= g_cost[nb]:
                continue
            g_cost[nb] = new_g
            parent[nb] = cur
            nh = h_fn(nb)
            heapq.heappush(heap, (priority(float(new_g), nh), nh, next(counter), nb))

    return _finish(grid, algo, h_name, parent, None, explored, metrics)


def ucs(grid: Grid, start: Pos) -> SearchResult:
    """Uniform Cost Search (Dijkstra): prioritas g(n)."""
    return _best_first(grid, start, "UCS", None)


def greedy(grid: Grid, start: Pos, heuristic: str = "manhattan") -> SearchResult:
    """Greedy Best-First Search: prioritas h(n)."""
    return _best_first(grid, start, "Greedy", heuristic)


def a_star(grid: Grid, start: Pos, heuristic: str = "manhattan") -> SearchResult:
    """A* Search: prioritas f(n) = g(n) + h(n)."""
    return _best_first(grid, start, "A*", heuristic)


def run_algorithm(
    grid: Grid,
    start: Pos,
    algorithm: str,
    heuristic: str = "manhattan",
    repeats: int = 1,
) -> SearchResult:
    """Menjalankan satu algoritma pencarian dan mengukur rata-rata waktu eksekusi."""
    if algorithm not in ALGORITHM_LABELS:
        raise ValueError(f"Algoritma tidak dikenal: {algorithm}")
    if algorithm in USES_HEURISTIC and heuristic not in HEURISTICS:
        raise ValueError(f"Heuristik tidak dikenal: {heuristic}")

    def once() -> SearchResult:
        if algorithm == "BFS":
            return bfs(grid, start)
        if algorithm == "DFS":
            return dfs(grid, start)
        if algorithm == "UCS":
            return ucs(grid, start)
        if algorithm == "Greedy":
            return greedy(grid, start, heuristic)
        return a_star(grid, start, heuristic)

    n_runs = max(1, repeats)
    t0 = time.perf_counter()
    result = once()
    for _ in range(n_runs - 1):
        once()
    result.time_ms = (time.perf_counter() - t0) * 1000.0 / n_runs
    return result
