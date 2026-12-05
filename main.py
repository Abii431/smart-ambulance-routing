"""Titik masuk aplikasi Simulasi Rute Evakuasi Gempa (GUI Tkinter atau CLI)."""

from __future__ import annotations

import argparse

from algorithms import run_algorithm
from evaluator import compare_all, conclusion, explain, format_table
from grid import DEFAULT_START, Grid, GridError


def run_cli(args: argparse.Namespace) -> None:
    grid = Grid.default()
    try:
        start = grid.validate_start((args.row, args.col))
    except GridError as exc:
        raise SystemExit(f"Kesalahan masukan: {exc}")

    if args.quake:
        hit = grid.random_quake(args.quake, seed=args.seed, protect=start)
        print(f"Gempa: {len(hit)} sel runtuh -> {sorted(hit)}\n")

    print("Denah gedung (S = titik awal, E = pintu keluar):")
    for r, line in enumerate(grid.to_layout()):
        print("  " + "".join("S" if (r, c) == start else ch for c, ch in enumerate(line)))
    print()

    results = compare_all(grid, start)
    print(format_table(results))
    print()
    print(conclusion(results))
    print()
    print(explain(grid, run_algorithm(grid, start, "A*", "manhattan")))


def main() -> None:
    parser = argparse.ArgumentParser(description="Simulasi rute evakuasi gempa (Intelligent Search)")
    parser.add_argument("--cli", action="store_true", help="Jalankan mode teks tanpa GUI")
    parser.add_argument("--row", type=int, default=DEFAULT_START[0], help="Baris titik awal")
    parser.add_argument("--col", type=int, default=DEFAULT_START[1], help="Kolom titik awal")
    parser.add_argument("--quake", type=int, default=0, help="Jumlah reruntuhan acak (mode CLI)")
    parser.add_argument("--seed", type=int, default=None, help="Seed acak untuk reproduksibilitas")
    args = parser.parse_args()

    if args.cli:
        run_cli(args)
        return

    try:
        from gui import run
    except ImportError as exc:
        raise SystemExit(
            f"Tkinter tidak tersedia ({exc}).\n"
            "Linux: sudo apt install python3-tk | Windows/macOS: pasang Python resmi dari python.org.\n"
            "Atau gunakan mode teks: python main.py --cli"
        )
    run()


if __name__ == "__main__":
    main()
