"use strict";

(function () {
  const TERRAIN = {
    empty: { label: "Lorong Normal", cost: "1" },
    busy: { label: "Zona Padat", cost: "3" },
    slow: { label: "Bongkar Muat", cost: "5" },
    wall: { label: "Rak / Dinding", cost: "Terblokir" },
  };

  const state = {
    scenarios: [],
    activeId: null,
    rows: 15,
    cols: 15,
    cells: [],
    start: [1, 1],
    goal: [13, 13],
    brush: "wall",
    painting: false,
    result: null,
    exploredMap: new Map(),
    animIdx: 0,
    playing: false,
    paused: false,
    timer: null,
    inspected: null,
    cellPx: 30,
    padPx: 24,
  };

  const $ = (id) => document.getElementById(id);
  const canvas = $("grid-canvas");
  const ctx = canvas.getContext("2d");

  const tabBtns = Array.from(document.querySelectorAll(".nav-tab"));
  const panels = {
    sim: $("panel-sim"),
    compare: $("panel-compare"),
    guide: $("panel-guide"),
  };
  const brushBtns = Array.from(document.querySelectorAll(".brush-btn"));

  function switchTab(name) {
    const key = panels[name] ? name : "sim";
    tabBtns.forEach((b) => b.classList.toggle("is-active", b.dataset.tab === key));
    Object.keys(panels).forEach((k) => panels[k].classList.toggle("is-active", k === key));
    if (key === "sim") {
      resizeCanvas();
      drawGrid();
    }
  }

  function showMapAlert(msg) {
    const box = $("map-alert");
    box.textContent = msg || "";
    box.classList.toggle("is-hidden", !msg);
  }

  function setResultView(mode, errMsg) {
    $("result-empty").classList.toggle("is-hidden", mode !== "empty");
    $("result-loading").classList.toggle("is-hidden", mode !== "loading");
    $("result-error").classList.toggle("is-hidden", mode !== "error");
    $("result-body").classList.toggle("is-hidden", mode !== "result");
    if (mode === "error") $("result-error").textContent = errMsg || "Input tidak valid.";
  }

  function setCompareView(mode, errMsg) {
    $("compare-empty").classList.toggle("is-hidden", mode !== "empty");
    $("compare-loading").classList.toggle("is-hidden", mode !== "loading");
    $("compare-error").classList.toggle("is-hidden", mode !== "error");
    $("compare-body").classList.toggle("is-hidden", mode !== "result");
    if (mode === "error") $("compare-error").textContent = errMsg || "Gagal membandingkan.";
  }

  function stopAnim() {
    if (state.timer !== null) {
      clearTimeout(state.timer);
      state.timer = null;
    }
    state.playing = false;
    state.paused = false;
    $("btn-pause").disabled = true;
    $("btn-pause").textContent = "Jeda";
    $("btn-step").disabled = true;
  }

  function clearOverlay() {
    stopAnim();
    state.result = null;
    state.exploredMap = new Map();
    state.animIdx = 0;
    setResultView("empty");
    $("playback-status").textContent = "Siap dijalankan";
    drawGrid();
    updateInspector(state.inspected);
  }

  function updateAdmissibility() {
    const algo = $("algo-select").value;
    const heur = $("heuristic-select").value;
    const diag = $("diag-toggle").checked;
    const note = $("admissibility-note");

    $("heuristic-wrap").classList.toggle("is-hidden", algo !== "astar" && algo !== "greedy");
    note.classList.remove("is-ok", "is-warn", "is-info");

    if (algo === "dijkstra") {
      note.classList.add("is-info");
      note.textContent = "Dijkstra tidak memakai heuristik (h = 0) dan selalu menjamin rute optimal.";
    } else if (algo === "bfs") {
      note.classList.add("is-warn");
      note.textContent = "BFS tidak membaca bobot medan; hanya mencari jumlah langkah tersedikit.";
    } else if (algo === "greedy") {
      note.classList.add("is-warn");
      note.textContent = "Greedy BFS hanya memakai h(n) sehingga tidak menjamin rute berbiaya minimum.";
    } else if (heur === "manhattan" && diag) {
      note.classList.add("is-warn");
      note.textContent = "Peringatan: Manhattan TIDAK admissible pada gerak 8-arah. Gunakan Octile atau Euclidean.";
    } else if (heur === "octile" && !diag) {
      note.classList.add("is-ok");
      note.textContent = "Octile tetap admissible pada 4-arah, meski Manhattan memberi batas bawah lebih ketat.";
    } else {
      note.classList.add("is-ok");
      note.textContent = "Heuristik bersifat admissible: A* dijamin menemukan rute dengan biaya terendah.";
    }
  }

  function loadScenario(sc) {
    state.activeId = sc.id || null;
    state.rows = sc.rows;
    state.cols = sc.cols;
    state.cells = sc.cells.map((row) => row.slice());
    state.start = sc.start.slice();
    state.goal = sc.goal.slice();
    $("input-rows").value = String(sc.rows);
    $("input-cols").value = String(sc.cols);
    $("scenario-title").textContent = sc.name || "Peta Gudang Kustom";
    $("scenario-desc").textContent = sc.description || "Klik atau seret sel untuk mengubah peta.";
    setCompareView("empty");
    showMapAlert("");
    clearOverlay();
    resizeCanvas();
    drawGrid();
  }

  function resizeCanvas() {
    const box = $("canvas-box");
    const width = Math.max(260, Math.min(box.clientWidth - 16 || 560, 680));
    state.padPx = width < 380 ? 18 : 24;
    state.cellPx = Math.max(14, Math.min(36, Math.floor((width - state.padPx * 2) / Math.max(state.cols, 10))));

    const w = state.padPx * 2 + state.cols * state.cellPx;
    const h = state.padPx * 2 + state.rows * state.cellPx;
    const dpr = window.devicePixelRatio || 1;
    canvas.width = w * dpr;
    canvas.height = h * dpr;
    canvas.style.width = w + "px";
    canvas.style.height = h + "px";
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }

  function drawGrid() {
    if (!state.cells.length) return;
    const w = state.padPx * 2 + state.cols * state.cellPx;
    const h = state.padPx * 2 + state.rows * state.cellPx;
    const s = state.cellPx;

    ctx.fillStyle = "#eef1f5";
    ctx.fillRect(0, 0, w, h);

    ctx.fillStyle = "#526071";
    ctx.font = "11px Consolas, monospace";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    for (let c = 0; c < state.cols; c++) {
      ctx.fillText(String(c), state.padPx + c * s + s / 2, state.padPx / 2);
    }
    for (let r = 0; r < state.rows; r++) {
      ctx.fillText(String(r), state.padPx / 2, state.padPx + r * s + s / 2);
    }

    const colors = { empty: "#ffffff", busy: "#fde68a", slow: "#fca5a5", wall: "#334155" };
    for (let r = 0; r < state.rows; r++) {
      for (let c = 0; c < state.cols; c++) {
        const x = state.padPx + c * s;
        const y = state.padPx + r * s;
        ctx.fillStyle = colors[state.cells[r][c]] || "#ffffff";
        ctx.fillRect(x, y, s, s);
      }
    }

    const res = state.result;
    if (res && res.explored && state.animIdx > 0) {
      const limit = Math.min(state.animIdx, res.explored.length);
      for (let i = 0; i < limit; i++) {
        const [er, ec] = res.explored[i].node;
        ctx.fillStyle = i === limit - 1 && limit < res.explored.length
          ? "rgba(217, 119, 6, 0.5)"
          : "rgba(56, 189, 248, 0.35)";
        ctx.fillRect(state.padPx + ec * s + 1, state.padPx + er * s + 1, s - 2, s - 2);
      }

      if (res.found && limit >= res.explored.length && res.path.length > 1) {
        ctx.strokeStyle = "#ea580c";
        ctx.lineWidth = Math.max(2.5, s * 0.16);
        ctx.lineCap = "round";
        ctx.lineJoin = "round";
        ctx.beginPath();
        res.path.forEach(([pr, pc], idx) => {
          const px = state.padPx + pc * s + s / 2;
          const py = state.padPx + pr * s + s / 2;
          if (idx === 0) ctx.moveTo(px, py);
          else ctx.lineTo(px, py);
        });
        ctx.stroke();
      }
    }

    ctx.strokeStyle = "#cbd5e1";
    ctx.lineWidth = 1;
    for (let r = 0; r <= state.rows; r++) {
      const y = state.padPx + r * s;
      ctx.beginPath();
      ctx.moveTo(state.padPx, y);
      ctx.lineTo(state.padPx + state.cols * s, y);
      ctx.stroke();
    }
    for (let c = 0; c <= state.cols; c++) {
      const x = state.padPx + c * s;
      ctx.beginPath();
      ctx.moveTo(x, state.padPx);
      ctx.lineTo(x, state.padPx + state.rows * s);
      ctx.stroke();
    }

    if (state.inspected) {
      const [ir, ic] = state.inspected;
      ctx.strokeStyle = "#1d4ed8";
      ctx.lineWidth = 2;
      ctx.strokeRect(state.padPx + ic * s + 1, state.padPx + ir * s + 1, s - 2, s - 2);
    }

    drawMarker(state.start[0], state.start[1], "S", "#0f766e");
    drawMarker(state.goal[0], state.goal[1], "G", "#1d4ed8");
  }

  function drawMarker(r, c, label, bg) {
    const s = state.cellPx;
    const x = state.padPx + c * s;
    const y = state.padPx + r * s;
    const pad = Math.max(2, Math.floor(s * 0.12));
    ctx.fillStyle = bg;
    ctx.fillRect(x + pad, y + pad, s - pad * 2, s - pad * 2);
    ctx.fillStyle = "#ffffff";
    ctx.font = `bold ${Math.max(11, Math.floor(s * 0.48))}px Segoe UI, sans-serif`;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(label, x + s / 2, y + s / 2 + 0.5);
  }

  function pointerToCell(evt) {
    const rect = canvas.getBoundingClientRect();
    const x = ((evt.clientX - rect.left) * parseFloat(canvas.style.width)) / rect.width;
    const y = ((evt.clientY - rect.top) * parseFloat(canvas.style.height)) / rect.height;
    const c = Math.floor((x - state.padPx) / state.cellPx);
    const r = Math.floor((y - state.padPx) / state.cellPx);
    return r >= 0 && r < state.rows && c >= 0 && c < state.cols ? [r, c] : null;
  }

  function applyBrush(r, c) {
    if (state.brush === "inspect") {
      state.inspected = [r, c];
      updateInspector(state.inspected);
      drawGrid();
      return;
    }

    showMapAlert("");
    const isStart = r === state.start[0] && c === state.start[1];
    const isGoal = r === state.goal[0] && c === state.goal[1];

    if (state.brush === "start") {
      if (isGoal) return showMapAlert("Start dan Goal tidak boleh berada di sel yang sama.");
      state.start = [r, c];
      if (state.cells[r][c] === "wall") state.cells[r][c] = "empty";
    } else if (state.brush === "goal") {
      if (isStart) return showMapAlert("Goal dan Start tidak boleh berada di sel yang sama.");
      state.goal = [r, c];
      if (state.cells[r][c] === "wall") state.cells[r][c] = "empty";
    } else {
      if ((isStart || isGoal) && state.brush === "wall") {
        return showMapAlert("Dinding tidak boleh menimpa titik Start atau Goal.");
      }
      state.cells[r][c] = state.brush;
    }
    clearOverlay();
  }

  function updateInspector(coord) {
    const el = $("inspector-text");
    if (!coord) {
      el.textContent = "Arahkan kursor atau klik sel pada peta untuk melihat koordinat, bobot, g(n), h(n), dan f(n).";
      return;
    }
    const [r, c] = coord;
    const info = TERRAIN[state.cells[r][c]] || { label: "-", cost: "-" };
    const role = r === state.start[0] && c === state.start[1] ? " (Start)"
      : r === state.goal[0] && c === state.goal[1] ? " (Goal)" : "";
    const step = state.exploredMap.get(`${r},${c}`);
    if (step) {
      const parentTxt = step.parent ? `[${step.parent[0]},${step.parent[1]}]` : "-";
      el.innerHTML = `[${r}, ${c}]${role} | ${info.label} (bobot ${info.cost}) | <strong>Urutan #${step.order}</strong> | g=${step.g.toFixed(2)}, h=${step.h.toFixed(2)}, f=${step.f.toFixed(2)} | Parent ${parentTxt}`;
    } else {
      el.textContent = `[${r}, ${c}]${role} | ${info.label} (bobot ${info.cost})`;
    }
  }

  function buildPayload(withAlgo) {
    const body = {
      rows: state.rows,
      cols: state.cols,
      cells: state.cells,
      start: state.start,
      goal: state.goal,
      heuristic: $("heuristic-select").value,
      allow_diagonal: $("diag-toggle").checked,
    };
    if (withAlgo) body.algorithm = $("algo-select").value;
    return body;
  }

  function renderResult(data) {
    setResultView("result");
    const badge = $("res-badge");
    badge.textContent = data.found ? "Rute Ditemukan" : "Rute Tidak Ditemukan";
    badge.className = "pill " + (data.found ? "is-ok" : "is-error");
    $("res-algo").textContent = data.heuristic ? `${data.algorithm_label} (${data.heuristic})` : data.algorithm_label;
    $("res-cost").textContent = data.total_cost !== null ? data.total_cost.toFixed(2) : "N/A";
    $("res-steps").textContent = data.found ? String(data.path_steps) : "0";
    $("res-expanded").textContent = String(data.expanded_count);
    $("res-runtime").textContent = data.runtime_ms.toFixed(2) + " ms";
    $("res-explanation").textContent = data.explanation;
    $("res-limitation").textContent = data.limitation;

    const tbody = $("trace-tbody");
    tbody.innerHTML = "";
    (data.trace || []).forEach((row) => {
      const tr = document.createElement("tr");
      const fmt = (v) => (v === null || v === undefined ? "-" : Number(v).toFixed(2));
      tr.innerHTML = `<td class="mono">${row.order}</td><td class="mono">[${row.node[0]},${row.node[1]}]</td><td class="mono">${fmt(row.g)}</td><td class="mono">${fmt(row.h)}</td><td class="mono">${fmt(row.f)}</td><td>${row.note}</td>`;
      tbody.appendChild(tr);
    });
  }

  function finishPlayback() {
    const res = state.result;
    if (!res) return;
    stopAnim();
    state.animIdx = res.explored.length;
    $("playback-status").textContent = res.found
      ? `Selesai: ${res.path_steps} langkah (biaya ${res.total_cost.toFixed(2)})`
      : "Selesai: Tidak ada jalur";
    drawGrid();
    updateInspector(state.inspected);
  }

  function tickAnim() {
    const res = state.result;
    if (!res || !state.playing || state.paused) return;
    if (state.animIdx >= res.explored.length) return finishPlayback();

    state.animIdx += 1;
    $("playback-status").textContent = `Ekspansi ${state.animIdx} / ${res.explored.length}`;
    drawGrid();
    const delay = Math.max(8, Math.round(160 - Number($("anim-speed").value) * 1.5));
    state.timer = setTimeout(tickAnim, delay);
  }

  async function runSingle(instant) {
    stopAnim();
    showMapAlert("");
    setResultView("loading");
    $("playback-status").textContent = "Menghitung...";

    try {
      const resp = await fetch("/api/solve", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(buildPayload(true)),
      });
      const data = await resp.json();
      if (!resp.ok) {
        setResultView("error", data.error);
        $("playback-status").textContent = "Input tidak valid";
        return;
      }

      state.result = data;
      state.exploredMap = new Map(data.explored.map((s) => [`${s.node[0]},${s.node[1]}`, s]));
      renderResult(data);

      if (instant || !data.explored.length) {
        finishPlayback();
      } else {
        state.animIdx = 0;
        state.playing = true;
        state.paused = false;
        $("btn-pause").disabled = false;
        $("btn-pause").textContent = "Jeda";
        $("btn-step").disabled = true;
        tickAnim();
      }
    } catch (_) {
      setResultView("error", "Gagal terhubung ke server.");
      $("playback-status").textContent = "Kesalahan jaringan";
    }
  }

  function renderBars(el, rows, key, clsFn) {
    const vals = rows.map((r) => (r[key] === null || r[key] === undefined ? 0 : Number(r[key])));
    const maxVal = Math.max(1, ...vals);
    el.innerHTML = "";
    rows.forEach((r) => {
      const raw = r[key];
      const missing = raw === null || raw === undefined;
      const pct = missing ? 0 : Math.max(4, Math.round((Number(raw) / maxVal) * 100));
      const valTxt = missing ? "N/A" : Number.isInteger(raw) ? String(raw) : Number(raw).toFixed(2);
      const row = document.createElement("div");
      row.className = "bar-row";
      row.innerHTML = `<span class="mono">${r.algorithm.toUpperCase()}</span><div class="bar-track"><div class="bar-fill ${clsFn(r)}" style="width:${pct}%"></div></div><strong class="mono">${valTxt}</strong>`;
      el.appendChild(row);
    });
  }

  async function runCompare() {
    setCompareView("loading");
    try {
      const resp = await fetch("/api/compare", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(buildPayload(false)),
      });
      const data = await resp.json();
      if (!resp.ok) return setCompareView("error", data.error);

      setCompareView("result");
      const cmp = data.comparison;
      $("compare-summary").textContent = cmp.summary;

      const algoBody = $("compare-algo-tbody");
      algoBody.innerHTML = "";
      cmp.algorithms.forEach((r) => {
        const tr = document.createElement("tr");
        const opt = !r.found ? "Sesuai (Terblokir)" : r.is_optimal ? "Optimal" : "Sub-optimal";
        tr.innerHTML = `<td><strong>${r.algorithm_label}</strong></td><td>${r.heuristic}</td><td>${r.found ? "Ditemukan" : "Terblokir"}</td><td class="mono">${r.path_steps}</td><td class="mono">${r.total_cost !== null ? r.total_cost.toFixed(2) : "N/A"}</td><td class="mono">${r.expanded_count}</td><td class="mono">${r.peak_frontier}</td><td class="mono">${r.runtime_ms.toFixed(2)}</td><td>${opt}</td>`;
        algoBody.appendChild(tr);
      });

      renderBars($("bars-expanded"), cmp.algorithms, "expanded_count", (r) => (r.algorithm === "astar" ? "is-primary" : "is-muted"));
      renderBars($("bars-cost"), cmp.algorithms, "total_cost", (r) => (r.is_optimal ? "is-ok" : "is-warn"));

      const heurBody = $("compare-heur-tbody");
      heurBody.innerHTML = "";
      data.heuristics.forEach((r) => {
        const tr = document.createElement("tr");
        tr.innerHTML = `<td><strong>${r.heuristic}</strong></td><td>${r.admissibility.status}</td><td>${r.found ? "Ditemukan" : "Terblokir"}</td><td class="mono">${r.path_steps}</td><td class="mono">${r.total_cost !== null ? r.total_cost.toFixed(2) : "N/A"}</td><td class="mono">${r.expanded_count}</td><td class="mono">${r.runtime_ms.toFixed(2)}</td><td>${r.is_optimal ? "Optimal" : "Tidak Optimal"}</td>`;
        heurBody.appendChild(tr);
      });
    } catch (_) {
      setCompareView("error", "Gagal terhubung ke server.");
    }
  }

  function resizeGrid(nr, nc) {
    if (!Number.isInteger(nr) || !Number.isInteger(nc) || nr < 10 || nr > 25 || nc < 10 || nc > 25) {
      return showMapAlert("Ukuran baris dan kolom harus antara 10 dan 25.");
    }
    const next = Array.from({ length: nr }, (_, r) =>
      Array.from({ length: nc }, (_, c) => (r < state.rows && c < state.cols ? state.cells[r][c] : "empty"))
    );
    state.rows = nr;
    state.cols = nc;
    state.cells = next;
    state.start = [Math.min(state.start[0], nr - 1), Math.min(state.start[1], nc - 1)];
    state.goal = [Math.min(state.goal[0], nr - 1), Math.min(state.goal[1], nc - 1)];
    if (state.start[0] === state.goal[0] && state.start[1] === state.goal[1]) {
      state.start = [1, 1];
      state.goal = [nr - 2, nc - 2];
    }
    state.cells[state.start[0]][state.start[1]] = "empty";
    state.cells[state.goal[0]][state.goal[1]] = "empty";
    $("scenario-title").textContent = `Peta Kustom (${nr}x${nc})`;
    showMapAlert("");
    clearOverlay();
    resizeCanvas();
    drawGrid();
  }

  // Event bindings
  tabBtns.forEach((b) => b.addEventListener("click", () => switchTab(b.dataset.tab)));
  brushBtns.forEach((b) =>
    b.addEventListener("click", () => {
      brushBtns.forEach((x) => x.classList.remove("is-active"));
      b.classList.add("is-active");
      state.brush = b.dataset.brush;
    })
  );

  canvas.addEventListener("pointerdown", (e) => {
    const coord = pointerToCell(e);
    if (!coord) return;
    state.painting = true;
    state.inspected = coord;
    applyBrush(coord[0], coord[1]);
  });
  canvas.addEventListener("pointermove", (e) => {
    const coord = pointerToCell(e);
    if (!coord) return;
    state.inspected = coord;
    updateInspector(coord);
    if (state.painting && !["start", "goal", "inspect"].includes(state.brush)) {
      applyBrush(coord[0], coord[1]);
    } else {
      drawGrid();
    }
  });
  window.addEventListener("pointerup", () => {
    state.painting = false;
  });

  $("algo-select").addEventListener("change", updateAdmissibility);
  $("heuristic-select").addEventListener("change", updateAdmissibility);
  $("diag-toggle").addEventListener("change", updateAdmissibility);
  $("anim-speed").addEventListener("input", () => {
    $("anim-speed-val").textContent = $("anim-speed").value + "%";
  });

  $("btn-load-preset").addEventListener("click", () => {
    const sc = state.scenarios.find((s) => s.id === $("preset-select").value);
    if (sc) loadScenario(sc);
  });
  $("preset-select").addEventListener("change", () => {
    const sc = state.scenarios.find((s) => s.id === $("preset-select").value);
    if (sc) loadScenario(sc);
  });
  $("btn-reset").addEventListener("click", () => {
    const sc = state.scenarios.find((s) => s.id === state.activeId) || state.scenarios[0];
    if (sc) loadScenario(sc);
  });
  $("btn-apply-size").addEventListener("click", () => resizeGrid(Number($("input-rows").value), Number($("input-cols").value)));
  $("btn-clear-map").addEventListener("click", () => {
    state.cells = state.cells.map((row) => row.map(() => "empty"));
    showMapAlert("");
    clearOverlay();
  });
  $("btn-random").addEventListener("click", async () => {
    const r = Number($("input-rows").value);
    const c = Number($("input-cols").value);
    if (!Number.isInteger(r) || !Number.isInteger(c) || r < 10 || r > 25 || c < 10 || c > 25) {
      return showMapAlert("Ukuran peta acak harus antara 10 dan 25.");
    }
    try {
      const resp = await fetch("/api/random-map", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ rows: r, cols: c, obstacle_ratio: 0.22 }),
      });
      const data = await resp.json();
      if (!resp.ok) return showMapAlert(data.error);
      data.description = "Peta gudang acak dengan variasi rintangan dan zona berbobot.";
      loadScenario(data);
    } catch (_) {
      showMapAlert("Gagal membuat peta acak.");
    }
  });

  $("btn-run").addEventListener("click", () => runSingle(false));
  $("btn-compare").addEventListener("click", () => {
    switchTab("compare");
    runCompare();
  });
  $("btn-run-compare").addEventListener("click", runCompare);
  $("btn-clear-path").addEventListener("click", clearOverlay);
  $("btn-pause").addEventListener("click", () => {
    if (!state.playing) return;
    state.paused = !state.paused;
    $("btn-pause").textContent = state.paused ? "Lanjut" : "Jeda";
    $("btn-step").disabled = !state.paused;
    if (state.paused) {
      if (state.timer !== null) clearTimeout(state.timer);
      $("playback-status").textContent = `Dijeda: ${state.animIdx} / ${state.result.explored.length}`;
    } else {
      tickAnim();
    }
  });
  $("btn-step").addEventListener("click", () => {
    const res = state.result;
    if (!res || !state.paused || state.animIdx >= res.explored.length) return;
    state.animIdx += 1;
    state.inspected = res.explored[state.animIdx - 1].node;
    updateInspector(state.inspected);
    drawGrid();
    if (state.animIdx >= res.explored.length) finishPlayback();
    else $("playback-status").textContent = `Langkah: ${state.animIdx} / ${res.explored.length}`;
  });
  window.addEventListener("resize", () => {
    if (panels.sim.classList.contains("is-active")) {
      resizeCanvas();
      drawGrid();
    }
  });

  async function init() {
    const params = new URLSearchParams(window.location.search);
    try {
      const resp = await fetch("/api/scenarios");
      const data = await resp.json();
      state.scenarios = data.scenarios || [];
      const sel = $("preset-select");
      sel.innerHTML = "";
      state.scenarios.forEach((sc) => {
        const opt = document.createElement("option");
        opt.value = sc.id;
        opt.textContent = sc.name;
        sel.appendChild(opt);
      });
      const chosen = state.scenarios.find((s) => s.id === params.get("preset")) || state.scenarios[0];
      if (chosen) {
        sel.value = chosen.id;
        loadScenario(chosen);
      }
    } catch (_) {
      showMapAlert("Gagal memuat daftar skenario dari server.");
    }

    if (["astar", "dijkstra", "greedy", "bfs"].includes(params.get("algo"))) $("algo-select").value = params.get("algo");
    if (["manhattan", "euclidean", "octile"].includes(params.get("heuristic"))) $("heuristic-select").value = params.get("heuristic");
    if (params.get("diag") === "1") $("diag-toggle").checked = true;
    updateAdmissibility();

    const tab = params.get("tab") || "sim";
    switchTab(tab);
    if (params.get("autorun") === "1") {
      if (tab === "compare") await runCompare();
      else await runSingle(params.get("instant") === "1");
    }
  }

  init();
})();
