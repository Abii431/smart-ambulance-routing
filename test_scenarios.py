"""Pengujian otomatis skenario TC-01 s.d. TC-07 serta endpoint API Flask."""

from __future__ import annotations

import copy
import unittest

from app import app
from search_ai import (
    compare_algorithms,
    compare_heuristics,
    get_scenario,
    run_search,
    validate_payload,
)


class TestWarehouseSearch(unittest.TestCase):
    """Suite uji untuk logika pencarian jalur dan endpoint Flask."""

    def setUp(self) -> None:
        self.client = app.test_client()

    def _payload(
        self,
        scenario_id: str,
        algorithm: str = "astar",
        heuristic: str = "manhattan",
        allow_diagonal: bool = False,
    ) -> dict:
        sc = get_scenario(scenario_id)
        self.assertIsNotNone(sc, f"Skenario {scenario_id} harus ada di data/scenarios.json")
        return {
            "rows": sc["rows"],
            "cols": sc["cols"],
            "cells": copy.deepcopy(sc["cells"]),
            "start": list(sc["start"]),
            "goal": list(sc["goal"]),
            "algorithm": algorithm,
            "heuristic": heuristic,
            "allow_diagonal": allow_diagonal,
        }

    def test_tc01_standard_warehouse(self) -> None:
        """TC-01: Semua algoritma menemukan rute; A* optimal dan lebih hemat simpul dari Dijkstra & BFS."""
        resp = self.client.post("/api/compare", json=self._payload("tc01_standard_warehouse"))
        self.assertEqual(resp.status_code, 200)
        by_algo = {row["algorithm"]: row for row in resp.get_json()["comparison"]["algorithms"]}

        for name in ("astar", "dijkstra", "greedy", "bfs"):
            self.assertTrue(by_algo[name]["found"], f"{name} harus menemukan rute pada TC-01")

        self.assertAlmostEqual(by_algo["astar"]["total_cost"], 28.0, places=4)
        self.assertAlmostEqual(by_algo["astar"]["total_cost"], by_algo["dijkstra"]["total_cost"], places=4)
        self.assertLess(by_algo["astar"]["expanded_count"], by_algo["dijkstra"]["expanded_count"])
        self.assertLess(by_algo["astar"]["expanded_count"], by_algo["bfs"]["expanded_count"])
        self.assertTrue(by_algo["astar"]["is_optimal"])

    def test_tc02_weighted_corridor(self) -> None:
        """TC-02: A* dan Dijkstra menghindari zona bongkar muat (5), sedangkan BFS mengambil rute mahal."""
        grid, _, heur, diag = validate_payload(self._payload("tc02_weighted_corridor"))
        by_algo = {row["algorithm"]: row for row in compare_algorithms(grid, heur, diag)["algorithms"]}

        self.assertAlmostEqual(by_algo["astar"]["total_cost"], 18.0, places=4)
        self.assertAlmostEqual(by_algo["astar"]["total_cost"], by_algo["dijkstra"]["total_cost"], places=4)
        self.assertAlmostEqual(by_algo["bfs"]["total_cost"], 48.0, places=4)
        self.assertLess(by_algo["astar"]["total_cost"], by_algo["bfs"]["total_cost"])
        self.assertFalse(by_algo["bfs"]["is_optimal"])
        self.assertLess(by_algo["bfs"]["path_steps"], by_algo["astar"]["path_steps"])

    def test_tc03_concave_trap(self) -> None:
        """TC-03: Greedy BFS terjebak teluk/zona mahal sehingga biayanya lebih besar daripada A*."""
        grid, _, heur, diag = validate_payload(self._payload("tc03_concave_trap"))
        by_algo = {row["algorithm"]: row for row in compare_algorithms(grid, heur, diag)["algorithms"]}

        self.assertAlmostEqual(by_algo["astar"]["total_cost"], 20.0, places=4)
        self.assertAlmostEqual(by_algo["astar"]["total_cost"], by_algo["dijkstra"]["total_cost"], places=4)
        self.assertAlmostEqual(by_algo["greedy"]["total_cost"], 40.0, places=4)
        self.assertGreater(by_algo["greedy"]["total_cost"], by_algo["astar"]["total_cost"])
        self.assertFalse(by_algo["greedy"]["is_optimal"])

    def test_tc04_diagonal_hub(self) -> None:
        """TC-04: Gerak 8-arah lebih hemat biaya dari 4-arah, bebas corner-cutting, Manhattan tidak admissible."""
        grid_4, _, _, _ = validate_payload(self._payload("tc04_diagonal_hub", "astar", "manhattan", False))
        grid_8, _, _, _ = validate_payload(self._payload("tc04_diagonal_hub", "astar", "octile", True))

        res_4 = run_search(grid_4, "astar", "manhattan", False)
        res_8 = run_search(grid_8, "astar", "octile", True)

        self.assertTrue(res_4["found"] and res_8["found"])
        self.assertLess(res_8["total_cost"], res_4["total_cost"])

        path = res_8["path"]
        for idx in range(1, len(path)):
            r0, c0 = path[idx - 1]
            r1, c1 = path[idx]
            if r0 != r1 and c0 != c1:
                self.assertTrue(grid_8.is_walkable(r1, c0), "Pelanggaran no corner-cutting")
                self.assertTrue(grid_8.is_walkable(r0, c1), "Pelanggaran no corner-cutting")

        heur_map = {row["heuristic"]: row for row in compare_heuristics(grid_8, allow_diagonal=True)}
        self.assertFalse(heur_map["manhattan"]["admissibility"]["admissible"])
        self.assertTrue(heur_map["euclidean"]["admissibility"]["admissible"])
        self.assertTrue(heur_map["octile"]["admissibility"]["admissible"])
        self.assertLessEqual(heur_map["octile"]["expanded_count"], heur_map["euclidean"]["expanded_count"])

    def test_tc05_blocked_zone(self) -> None:
        """TC-05: Keempat algoritma melaporkan rute tidak ditemukan tanpa error."""
        resp = self.client.post("/api/compare", json=self._payload("tc05_blocked_zone"))
        self.assertEqual(resp.status_code, 200)
        for row in resp.get_json()["comparison"]["algorithms"]:
            self.assertFalse(row["found"])
            self.assertEqual(row["path"], [])
            self.assertIsNone(row["total_cost"])

    def test_tc06_large_warehouse(self) -> None:
        """TC-06: Grid 20x20 cepat (< 100 ms), A* optimal dan hemat >= 35% simpul dari Dijkstra."""
        resp = self.client.post("/api/compare", json=self._payload("tc06_large_warehouse"))
        self.assertEqual(resp.status_code, 200)
        cmp_data = resp.get_json()["comparison"]
        by_algo = {row["algorithm"]: row for row in cmp_data["algorithms"]}

        self.assertTrue(by_algo["astar"]["found"])
        self.assertAlmostEqual(by_algo["astar"]["total_cost"], 34.0, places=4)
        self.assertAlmostEqual(by_algo["astar"]["total_cost"], by_algo["dijkstra"]["total_cost"], places=4)
        self.assertLess(by_algo["astar"]["runtime_ms"], 100.0)
        self.assertGreaterEqual(cmp_data["astar_savings_vs_dijkstra_pct"], 35.0)

    def test_tc07_input_validation(self) -> None:
        """TC-07: Endpoint /api/solve menolak 5 variasi input tidak valid dengan HTTP 400."""
        base = self._payload("tc01_standard_warehouse")

        small = copy.deepcopy(base)
        small.update({"rows": 8, "cols": 8, "cells": [["empty"] * 8 for _ in range(8)], "start": [1, 1], "goal": [6, 6]})
        r1 = self.client.post("/api/solve", json=small)
        self.assertEqual(r1.status_code, 400)
        self.assertIn("error", r1.get_json())

        big = copy.deepcopy(base)
        big.update({"rows": 30, "cols": 30, "cells": [["empty"] * 30 for _ in range(30)]})
        self.assertEqual(self.client.post("/api/solve", json=big).status_code, 400)

        wall_start = copy.deepcopy(base)
        sr, sc = wall_start["start"]
        wall_start["cells"][sr][sc] = "wall"
        self.assertEqual(self.client.post("/api/solve", json=wall_start).status_code, 400)

        same_pos = copy.deepcopy(base)
        same_pos["goal"] = list(same_pos["start"])
        self.assertEqual(self.client.post("/api/solve", json=same_pos).status_code, 400)

        bad_algo = copy.deepcopy(base)
        bad_algo["algorithm"] = "dfs_unknown"
        self.assertEqual(self.client.post("/api/solve", json=bad_algo).status_code, 400)

    def test_web_endpoints(self) -> None:
        """Memastikan halaman utama, daftar skenario, dan generator peta acak berfungsi normal."""
        home = self.client.get("/")
        self.assertEqual(home.status_code, 200)
        self.assertIn("Simulasi Navigasi Robot Gudang Logistik", home.get_data(as_text=True))

        scenarios = self.client.get("/api/scenarios")
        self.assertEqual(scenarios.status_code, 200)
        self.assertEqual(len(scenarios.get_json()["scenarios"]), 6)

        rand_map = self.client.post("/api/random-map", json={"rows": 14, "cols": 16, "obstacle_ratio": 0.2, "seed": 42})
        self.assertEqual(rand_map.status_code, 200)
        self.assertEqual(rand_map.get_json()["rows"], 14)
        self.assertEqual(rand_map.get_json()["cols"], 16)


if __name__ == "__main__":
    unittest.main()
