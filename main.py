"""Titik masuk Perencanaan Rute Ambulans Darurat Kota (GUI Tkinter atau --uji CLI)."""

from __future__ import annotations

import argparse

from pathfinder import CityGrid, compare_algorithms, load_scenarios


def run_cli_benchmark() -> None:
    """Menampilkan ringkasan perbandingan 4 algoritma pada seluruh skenario kota."""
    scenarios = load_scenarios()
    header = f"{'Skenario':<38} | {'Mode':<6} | {'A* (B/S)':<12} | {'Dijkstra (B/S)':<14} | {'Greedy (B/S)':<13} | {'BFS (B/S)':<12}"
    print(header)
    print("-" * len(header))

    for sc in scenarios:
        diag = sc["id"] == "tc04_simpang_diagonal"
        heur = "octile" if diag else "manhattan"
        grid = CityGrid(sc["rows"], sc["cols"], sc["cells"], tuple(sc["start"]), tuple(sc["goal"]))
        cmp = compare_algorithms(grid, heuristic=heur, allow_diagonal=diag)
        by_algo = {row["algorithm"]: row for row in cmp["algorithms"]}

        def fmt(k: str) -> str:
            r = by_algo[k]
            cost = f"{r['total_cost']:.1f}" if r["total_cost"] is not None else "N/A"
            return f"{cost}/{r['expanded_count']}"

        mode = "8-arah" if diag else "4-arah"
        print(f"{sc['name'][:38]:<38} | {mode:<6} | {fmt('astar'):<12} | {fmt('dijkstra'):<14} | {fmt('greedy'):<13} | {fmt('bfs'):<12}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Perencanaan Rute Ambulans Darurat Kota - Intelligent Search")
    parser.add_argument("--uji", action="store_true", help="Tampilkan ringkasan perbandingan skenario di terminal")
    args = parser.parse_args()

    if args.uji:
        run_cli_benchmark()
        return

    try:
        from app_gui import run
    except ImportError as exc:
        raise SystemExit(
            f"Tkinter tidak tersedia ({exc}).\n"
            "Linux: sudo apt install python3-tk | Windows/macOS: gunakan Python resmi dari python.org.\n"
            "Atau jalankan ringkasan terminal: python main.py --uji"
        )
    run()


if __name__ == "__main__":
    main()
