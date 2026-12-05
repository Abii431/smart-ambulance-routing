"""Suite pengujian otomatis TC-01 s.d. TC-07 serta fitur peta acak & ekspor CSV."""

from __future__ import annotations

import copy
from pathlib import Path
import tempfile
import unittest

from pathfinder import (
    WarehouseGrid,
    compare_algorithms,
    compare_heuristics,
    export_comparison_csv,
    generate_random_warehouse,
    get_scenario,
    load_scenarios,
    run_search,
    validate_grid_config,
)


class TestWarehousePathfinder(unittest.TestCase):
    """Pengujian terstruktur seluruh skenario TC-01 hingga TC-07."""

    def _grid(self, scenario_id: str) -> WarehouseGrid:
        sc = get_scenario(scenario_id)
        self.assertIsNotNone(sc, f"Skenario {scenario_id} harus tersedia di peta_gudang.json")
        return WarehouseGrid(
            rows=sc["rows"],
            cols=sc["cols"],
            cells=copy.deepcopy(sc["cells"]),
            start=tuple(sc["start"]),
            goal=tuple(sc["goal"]),
        )

    def test_tc01_standard_warehouse(self) -> None:
        """TC-01: Semua algoritma menemukan rute; A* optimal dan lebih hemat simpul dari Dijkstra & BFS."""
        grid = self._grid("tc01_standard_warehouse")
        cmp_data = compare_algorithms(grid, heuristic="manhattan", allow_diagonal=False)
        by_algo = {row["algorithm"]: row for row in cmp_data["algorithms"]}

        for algo in ("astar", "dijkstra", "greedy", "bfs"):
            self.assertTrue(by_algo[algo]["found"], f"{algo} harus menemukan rute pada TC-01")

        self.assertAlmostEqual(by_algo["astar"]["total_cost"], 28.0, places=4)
        self.assertAlmostEqual(by_algo["astar"]["total_cost"], by_algo["dijkstra"]["total_cost"], places=4)
        self.assertLess(by_algo["astar"]["expanded_count"], by_algo["dijkstra"]["expanded_count"])
        self.assertLess(by_algo["astar"]["expanded_count"], by_algo["bfs"]["expanded_count"])
        self.assertTrue(by_algo["astar"]["is_optimal"])

    def test_tc02_weighted_corridor(self) -> None:
        """TC-02: A* dan Dijkstra menghindari zona bongkar muat (5), sedangkan BFS mengambil jalur mahal."""
        grid = self._grid("tc02_weighted_corridor")
        by_algo = {row["algorithm"]: row for row in compare_algorithms(grid, "manhattan", False)["algorithms"]}

        self.assertAlmostEqual(by_algo["astar"]["total_cost"], 18.0, places=4)
        self.assertAlmostEqual(by_algo["astar"]["total_cost"], by_algo["dijkstra"]["total_cost"], places=4)
        self.assertAlmostEqual(by_algo["bfs"]["total_cost"], 48.0, places=4)
        self.assertLess(by_algo["astar"]["total_cost"], by_algo["bfs"]["total_cost"])
        self.assertFalse(by_algo["bfs"]["is_optimal"])
        self.assertLess(by_algo["bfs"]["path_steps"], by_algo["astar"]["path_steps"])

    def test_tc03_concave_trap(self) -> None:
        """TC-03: Greedy BFS masuk zona mahal depan tujuan sehingga biayanya melebihi A*."""
        grid = self._grid("tc03_concave_trap")
        by_algo = {row["algorithm"]: row for row in compare_algorithms(grid, "manhattan", False)["algorithms"]}

        self.assertAlmostEqual(by_algo["astar"]["total_cost"], 20.0, places=4)
        self.assertAlmostEqual(by_algo["astar"]["total_cost"], by_algo["dijkstra"]["total_cost"], places=4)
        self.assertAlmostEqual(by_algo["greedy"]["total_cost"], 40.0, places=4)
        self.assertGreater(by_algo["greedy"]["total_cost"], by_algo["astar"]["total_cost"])
        self.assertFalse(by_algo["greedy"]["is_optimal"])

    def test_tc04_diagonal_hub(self) -> None:
        """TC-04: Gerak 8-arah lebih hemat dari 4-arah, bebas corner-cutting, dan Manhattan tak admissible."""
        grid = self._grid("tc04_diagonal_hub")
        res_4 = run_search(grid, "astar", "manhattan", allow_diagonal=False)
        res_8 = run_search(grid, "astar", "octile", allow_diagonal=True)

        self.assertTrue(res_4["found"] and res_8["found"])
        self.assertAlmostEqual(res_4["total_cost"], 24.0, places=4)
        self.assertLess(res_8["total_cost"], res_4["total_cost"])

        path = res_8["path"]
        for idx in range(1, len(path)):
            r0, c0 = path[idx - 1]
            r1, c1 = path[idx]
            if r0 != r1 and c0 != c1:
                self.assertTrue(grid.is_walkable(r1, c0), "Pelanggaran no corner-cutting")
                self.assertTrue(grid.is_walkable(r0, c1), "Pelanggaran no corner-cutting")

        heur_map = {row["heuristic"]: row for row in compare_heuristics(grid, allow_diagonal=True)}
        self.assertFalse(heur_map["manhattan"]["admissibility"]["admissible"])
        self.assertTrue(heur_map["euclidean"]["admissibility"]["admissible"])
        self.assertTrue(heur_map["octile"]["admissibility"]["admissible"])
        self.assertLessEqual(heur_map["octile"]["expanded_count"], heur_map["euclidean"]["expanded_count"])

    def test_tc05_blocked_zone(self) -> None:
        """TC-05: Keempat algoritma melaporkan jalur buntu tanpa crash."""
        grid = self._grid("tc05_blocked_zone")
        for row in compare_algorithms(grid, "manhattan", False)["algorithms"]:
            self.assertFalse(row["found"])
            self.assertEqual(row["path"], [])
            self.assertIsNone(row["total_cost"])

    def test_tc06_large_warehouse(self) -> None:
        """TC-06: Peta 20x20 cepat (< 100 ms), A* optimal dan menghemat >= 35% simpul dari Dijkstra."""
        grid = self._grid("tc06_large_warehouse")
        cmp_data = compare_algorithms(grid, "manhattan", False)
        by_algo = {row["algorithm"]: row for row in cmp_data["algorithms"]}

        self.assertTrue(by_algo["astar"]["found"])
        self.assertAlmostEqual(by_algo["astar"]["total_cost"], 34.0, places=4)
        self.assertAlmostEqual(by_algo["astar"]["total_cost"], by_algo["dijkstra"]["total_cost"], places=4)
        self.assertLess(by_algo["astar"]["runtime_ms"], 100.0)
        self.assertGreaterEqual(cmp_data["astar_savings_vs_dijkstra_pct"], 35.0)

    def test_tc07_input_validation(self) -> None:
        """TC-07: Validasi masukan menolak 5 variasi input cacat dengan ValueError."""
        sc = get_scenario("tc01_standard_warehouse")
        assert sc is not None

        with self.assertRaises(ValueError):
            validate_grid_config(8, 8, [["empty"] * 8 for _ in range(8)], [1, 1], [6, 6])

        with self.assertRaises(ValueError):
            validate_grid_config(30, 30, [["empty"] * 30 for _ in range(30)], [1, 1], [28, 28])

        wall_cells = copy.deepcopy(sc["cells"])
        sr, sc_col = sc["start"]
        wall_cells[sr][sc_col] = "wall"
        with self.assertRaises(ValueError):
            validate_grid_config(sc["rows"], sc["cols"], wall_cells, sc["start"], sc["goal"])

        with self.assertRaises(ValueError):
            validate_grid_config(sc["rows"], sc["cols"], sc["cells"], sc["start"], sc["start"])

        with self.assertRaises(ValueError):
            validate_grid_config(sc["rows"], sc["cols"], sc["cells"], sc["start"], sc["goal"], algorithm="dfs_invalid")

    def test_random_and_csv(self) -> None:
        """Memastikan 6 preset, generator peta acak, dan ekspor CSV berfungsi normal."""
        self.assertEqual(len(load_scenarios()), 6)
        rand_sc = generate_random_warehouse(14, 16, obstacle_ratio=0.2, seed=42)
        self.assertEqual(rand_sc["rows"], 14)
        self.assertEqual(rand_sc["cols"], 16)

        grid = self._grid("tc01_standard_warehouse")
        cmp_data = compare_algorithms(grid, "manhattan", False)
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "hasil.csv"
            export_comparison_csv(cmp_data, csv_path)
            lines = csv_path.read_text(encoding="utf-8").strip().splitlines()
            self.assertEqual(len(lines), 5)


if __name__ == "__main__":
    unittest.main()
