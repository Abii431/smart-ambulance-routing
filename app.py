"""Server web Flask untuk Simulasi Navigasi Robot Gudang Logistik."""

from __future__ import annotations

import os
from typing import Any

from flask import Flask, jsonify, render_template, request

from search_ai import (
    compare_algorithms,
    compare_heuristics,
    generate_random_map,
    load_scenarios,
    run_search,
    validate_payload,
    validate_random_payload,
)

app = Flask(__name__)


@app.route("/")
def index() -> str:
    """Menampilkan halaman utama aplikasi simulasi."""
    return render_template("index.html")


@app.route("/api/scenarios", methods=["GET"])
def api_scenarios() -> Any:
    """Mengembalikan daftar skenario preset dari data/scenarios.json."""
    return jsonify({"scenarios": load_scenarios()})


@app.route("/api/solve", methods=["POST"])
def api_solve() -> Any:
    """Menjalankan satu algoritma pencarian jalur pada peta gudang."""
    try:
        grid, algorithm, heuristic, allow_diagonal = validate_payload(
            request.get_json(silent=True), require_algorithm=True
        )
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    result = run_search(
        grid=grid,
        algorithm=algorithm,
        heuristic=heuristic,
        allow_diagonal=allow_diagonal,
    )
    return jsonify(result), 200


@app.route("/api/compare", methods=["POST"])
def api_compare() -> Any:
    """Membandingkan keempat algoritma pencarian dan tiga fungsi heuristik."""
    try:
        grid, _, heuristic, allow_diagonal = validate_payload(
            request.get_json(silent=True), require_algorithm=False
        )
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    return jsonify(
        {
            "comparison": compare_algorithms(grid, heuristic=heuristic, allow_diagonal=allow_diagonal),
            "heuristics": compare_heuristics(grid, allow_diagonal=allow_diagonal),
        }
    ), 200


@app.route("/api/random-map", methods=["POST"])
def api_random_map() -> Any:
    """Menghasilkan peta gudang acak baru."""
    payload = request.get_json(silent=True)
    if payload is None:
        payload = {}
    try:
        rows, cols, obstacle_ratio, seed = validate_random_payload(payload)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    return jsonify(generate_random_map(rows=rows, cols=cols, obstacle_ratio=obstacle_ratio, seed=seed)), 200


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    print(f"Server berjalan di http://127.0.0.1:{port}")
    app.run(host="127.0.0.1", port=port, debug=False)
