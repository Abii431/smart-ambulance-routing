"""Menjalankan 7 skenario uji dan mengekspor tabel hasil ke folder hasil_pengujian/."""

from __future__ import annotations

import csv
import os

from scenarios import run_all

OUT_DIR = "hasil_pengujian"
HEAD = ["No", "Skenario", "Input", "Hasil diharapkan", "Hasil aktual", "Sesuai", "Analisis"]


def main() -> None:
    rows = run_all()
    os.makedirs(OUT_DIR, exist_ok=True)
    table = [
        [
            r["id"],
            r["nama"],
            r["input"],
            r["diharapkan"],
            r["aktual"],
            "Sesuai" if r["sesuai"] else "TIDAK SESUAI",
            r["analisis"],
        ]
        for r in rows
    ]

    with open(os.path.join(OUT_DIR, "hasil_pengujian.csv"), "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(HEAD)
        writer.writerows(table)

    with open(os.path.join(OUT_DIR, "hasil_pengujian.md"), "w", encoding="utf-8") as fh:
        fh.write("| " + " | ".join(HEAD) + " |\n|" + "---|" * len(HEAD) + "\n")
        for row in table:
            fh.write("| " + " | ".join(str(x).replace("|", "/") for x in row) + " |\n")

    for r in rows:
        print(f"[{'OK' if r['sesuai'] else 'GAGAL'}] Skenario {r['id']}: {r['nama']}")
        print(f"       diharapkan: {r['diharapkan']}")
        print(f"       aktual    : {r['aktual']}")

    lulus = sum(r["sesuai"] for r in rows)
    print(f"\n{lulus}/{len(rows)} skenario sesuai. Tabel disimpan di '{OUT_DIR}/'.")


if __name__ == "__main__":
    main()
