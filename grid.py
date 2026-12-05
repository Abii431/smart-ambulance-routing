"""Model denah gedung kampus 2D berbobot untuk simulasi evakuasi gempa."""

from __future__ import annotations

import random

FLOOR = "."
CROWD = "c"
CRACK = "k"
WALL = "#"
RUBBLE = "X"
EXIT = "E"

CELL_COST = {FLOOR: 1, CROWD: 3, CRACK: 5, EXIT: 1}
BLOCKED = {WALL, RUBBLE}
VALID_CELLS = set(CELL_COST) | BLOCKED

CELL_NAMES = {
    FLOOR: "Lantai/koridor (biaya 1)",
    CROWD: "Area padat (biaya 3)",
    CRACK: "Area rawan retak (biaya 5)",
    WALL: "Dinding",
    RUBBLE: "Reruntuhan",
    EXIT: "Pintu keluar",
}

MIN_SIZE = 10
DIRECTIONS = [(-1, 0), (0, 1), (1, 0), (0, -1)]

# Denah gedung kampus bawaan (20 x 20) dengan 5 pintu keluar (atas x2, kanan, kiri, bawah).
DEFAULT_LAYOUT = [
    "#########E######E###",  # 0
    "#....#......#......#",  # 1
    "#....#......#......#",  # 2
    "#....#......#......#",  # 3
    "#.####.####.#####..#",  # 4
    "#..................E",  # 5
    "#..................#",  # 6
    "#.#####.....#####..#",  # 7
    "#.#####.cc..#####..#",  # 8
    "#.#####.....#####..#",  # 9
    "E..................#",  # 10
    "#..kk..........cc..#",  # 11
    "#..................#",  # 12
    "###.#####.#####.####",  # 13
    "#.....#.....#......#",  # 14
    "#.....#.....#......#",  # 15
    "#.....#.....#..cc..#",  # 16
    "#.....#.....#......#",  # 17
    "#.....#.....#......#",  # 18
    "#########E##########",  # 19
]

DEFAULT_START = (16, 2)
Pos = tuple[int, int]


class GridError(ValueError):
    """Kesalahan validasi denah atau titik awal pengguna."""


class Grid:
    """Representasi peta gedung berbasis grid 2D dengan bobot risiko sel."""

    def __init__(self, cells: list[list[str]]) -> None:
        if not cells or not cells[0]:
            raise GridError("Denah tidak boleh kosong.")
        width = len(cells[0])
        if any(len(row) != width for row in cells):
            raise GridError("Semua baris denah harus memiliki panjang yang sama.")
        if len(cells) < MIN_SIZE or width < MIN_SIZE:
            raise GridError(f"Ukuran denah minimal {MIN_SIZE} x {MIN_SIZE}.")
        for row in cells:
            for ch in row:
                if ch not in VALID_CELLS:
                    raise GridError(f"Karakter sel tidak dikenal: '{ch}'.")

        self.cells = [list(row) for row in cells]
        self.rows = len(cells)
        self.cols = width
        self.closed_exits: set[Pos] = set()

    @classmethod
    def from_layout(cls, layout: list[str]) -> "Grid":
        return cls([list(row) for row in layout])

    @classmethod
    def default(cls) -> "Grid":
        return cls.from_layout(DEFAULT_LAYOUT)

    def copy(self) -> "Grid":
        dup = Grid([row[:] for row in self.cells])
        dup.closed_exits = set(self.closed_exits)
        return dup

    def to_layout(self) -> list[str]:
        return ["".join(row) for row in self.cells]

    def in_bounds(self, pos: Pos) -> bool:
        r, c = pos
        return 0 <= r < self.rows and 0 <= c < self.cols

    def cell(self, pos: Pos) -> str:
        return self.cells[pos[0]][pos[1]]

    def set_cell(self, pos: Pos, ch: str) -> None:
        if ch not in VALID_CELLS:
            raise GridError(f"Jenis sel tidak valid: '{ch}'.")
        if not self.in_bounds(pos):
            raise GridError(f"Posisi {pos} berada di luar denah.")
        self.cells[pos[0]][pos[1]] = ch
        if ch != EXIT:
            self.closed_exits.discard(pos)

    def is_passable(self, pos: Pos) -> bool:
        if not self.in_bounds(pos):
            return False
        ch = self.cell(pos)
        if ch in BLOCKED:
            return False
        if ch == EXIT and pos in self.closed_exits:
            return False
        return True

    def cost(self, pos: Pos) -> int:
        """Biaya masuk ke sel tujuan."""
        return CELL_COST[self.cell(pos)]

    def neighbors(self, pos: Pos) -> list[Pos]:
        r, c = pos
        result: list[Pos] = []
        for dr, dc in DIRECTIONS:
            nb = (r + dr, c + dc)
            if self.is_passable(nb):
                result.append(nb)
        return result

    def all_exits(self) -> list[Pos]:
        return [
            (r, c)
            for r in range(self.rows)
            for c in range(self.cols)
            if self.cells[r][c] == EXIT
        ]

    def active_exits(self) -> list[Pos]:
        return [pos for pos in self.all_exits() if pos not in self.closed_exits]

    def toggle_exit(self, pos: Pos) -> bool:
        """Tutup atau buka pintu keluar. Mengembalikan True jika sekarang tertutup."""
        if not self.in_bounds(pos) or self.cell(pos) != EXIT:
            raise GridError("Sel yang dipilih bukan pintu keluar.")
        if pos in self.closed_exits:
            self.closed_exits.discard(pos)
            return False
        self.closed_exits.add(pos)
        return True

    def close_all_exits(self) -> None:
        self.closed_exits = set(self.all_exits())

    def validate_start(self, pos) -> Pos:
        """Memvalidasi koordinat titik awal dan mengembalikan tuple (baris, kolom)."""
        try:
            r, c = pos
            if isinstance(r, bool) or isinstance(c, bool):
                raise ValueError
            r, c = int(r), int(c)
        except (TypeError, ValueError):
            raise GridError("Baris dan kolom titik awal harus berupa bilangan bulat.")

        coord = (r, c)
        if not self.in_bounds(coord):
            raise GridError(
                f"Titik awal {coord} di luar denah (baris 0-{self.rows - 1}, kolom 0-{self.cols - 1})."
            )
        ch = self.cell(coord)
        if ch == WALL:
            raise GridError(f"Titik awal {coord} berada di dinding.")
        if ch == RUBBLE:
            raise GridError(f"Titik awal {coord} tertimbun reruntuhan.")
        if ch == EXIT:
            raise GridError(f"Titik awal {coord} sudah berada di pintu keluar.")
        return coord

    def random_quake(
        self,
        count: int,
        seed: int | None = None,
        protect: Pos | None = None,
    ) -> list[Pos]:
        """Menjatuhkan reruntuhan acak; sel rawan retak 3x lebih rentan runtuh."""
        rng = random.Random(seed)
        candidates = [
            (r, c)
            for r in range(self.rows)
            for c in range(self.cols)
            if self.cells[r][c] in (FLOOR, CROWD, CRACK) and (r, c) != protect
        ]
        if not candidates or count <= 0:
            return []

        weights = [3 if self.cell(p) == CRACK else 1 for p in candidates]
        target = min(count, len(candidates))
        pool = list(zip(candidates, weights))
        chosen: list[Pos] = []

        for _ in range(target):
            total = sum(w for _, w in pool)
            if total <= 0:
                break
            pick = rng.uniform(0, total)
            acc = 0.0
            for idx, (pos, w) in enumerate(pool):
                acc += w
                if pick <= acc:
                    chosen.append(pos)
                    pool.pop(idx)
                    break

        for pos in chosen:
            self.cells[pos[0]][pos[1]] = RUBBLE
        return chosen
