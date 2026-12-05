"""Suite unit test untuk verifikasi skenario dan algoritma pencarian jalur."""

from __future__ import annotations

import unittest

from algorithms import run_algorithm
from grid import DEFAULT_START, Grid, GridError
from scenarios import ALL_SCENARIOS, reference_min_cost


class TestScenarios(unittest.TestCase):
    """Memastikan seluruh 7 skenario pengujian lulus sesuai harapan."""

    def test_semua_skenario_sesuai(self) -> None:
        for fn in ALL_SCENARIOS:
            with self.subTest(skenario=fn.__name__):
                row = fn()
                self.assertTrue(row["sesuai"], row["aktual"])

    def test_jumlah_skenario_minimal_lima(self) -> None:
        self.assertGreaterEqual(len(ALL_SCENARIOS), 5)


class TestAlgorithms(unittest.TestCase):
    """Memastikan optimalitas UCS & A*, keabsahan rute, dan validasi ukuran grid."""

    def test_astar_dan_ucs_optimal_di_banyak_posisi(self) -> None:
        g = Grid.default()
        for start in [(2, 2), (1, 15), (16, 14), (11, 5), (17, 8), (8, 17)]:
            ref = reference_min_cost(g, start)
            for algo in ("UCS", "A*"):
                for heur in ("manhattan", "euclidean", "chebyshev"):
                    res = run_algorithm(g, start, algo, heur)
                    self.assertEqual(res.cost, ref, f"{algo}/{heur} dari {start}")

    def test_rute_valid_dan_berakhir_di_pintu_keluar(self) -> None:
        g = Grid.default()
        for algo in ("BFS", "DFS", "UCS", "Greedy", "A*"):
            res = run_algorithm(g, DEFAULT_START, algo)
            self.assertTrue(res.found)
            self.assertEqual(res.path[0], DEFAULT_START)
            self.assertIn(res.path[-1], g.active_exits())
            for a, b in zip(res.path, res.path[1:]):
                self.assertEqual(abs(a[0] - b[0]) + abs(a[1] - b[1]), 1)
                self.assertTrue(g.is_passable(b))

    def test_ukuran_minimal_grid(self) -> None:
        with self.assertRaises(GridError):
            Grid.from_layout(["....."] * 5)


if __name__ == "__main__":
    unittest.main()
