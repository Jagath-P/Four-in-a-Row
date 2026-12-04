/* Connect-K client.
 *
 * No game rule lives here. The server sends the legal-move list with every
 * response and this file renders it; two implementations of a rule would
 * disagree sooner or later.
 *
 * Animations are driven by the ordered `events` list the server returns, not
 * by diffing two board states - that is why piece identity survives a move
 * and the clear animation knows which line to flash. After the sequence
 * plays, reconcile() forces the DOM to match the authoritative board, so a
 * mis-animation can never leave a wrong board on screen.
 */

const $ = (id) => document.getElementById(id);
const wait = (ms) => new Promise((r) => setTimeout(r, ms));

const el = {
  board: $("board"), status: $("status"), banner: $("banner"),
  bannerTitle: $("banner-title"), bannerSub: $("banner-sub"),
  config: $("config-summary"), hintLine: $("hint-line"),
  dialog: $("new-game"), form: $("new-game-form"),
  result: $("result-sheet"), pie: $("pie-sheet"), replayBar: $("replay-bar"),
  searchPanel: $("search-panel"),
};

const G = {
  id: null,
  snap: null,          // latest server snapshot
  aiSides: [],
  aiSpecs: {},
  sel: null,           // {kind:'piece', cell} | {kind:'reserve'}
  pieces: new Map(),   // cell -> element
  layer: null,
  cells: [],
  busy: false,
  lastMove: null,
  analysis: false,
  live: null,          // snapshot parked while a replay is on screen
  replay: null,        // {frames, score_events, i, timer}
  agents: [],
  arrows: null,        // SVG layer for the candidate-move arrows
  lastStats: null,     // the most recent ai_stats, for the search panel
};

const NAMES = { 1: "Player 1", 2: "Player 2" };

/* ------------------------------------------------------------------ api */

async function api(path, options) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(body.error || `${res.status}`);
  return body;
}

/* --------------------------------------------------------------- board */

function buildBoard(n) {
  el.board.style.setProperty("--n", n);
  el.board.innerHTML = "";
  G.cells = [];
  for (let i = 0; i < n * n; i++) {
    const c = document.createElement("button");
    c.className = "cell";
    c.type = "button";
    c.dataset.cell = i;
    c.setAttribute("aria-label", `row ${Math.floor(i / n) + 1}, column ${i % n + 1}`);
    c.addEventListener("click", () => onCellClick(i));
    el.board.appendChild(c);
    G.cells.push(c);
  }
  G.arrows?.remove();
  G.arrows = null;
  G.layer?.remove();
  G.layer = document.createElement("div");
  G.layer.className = "pieces";
  // one delegated listener, so piece identity is read live from the DOM
  G.layer.addEventListener("click", (ev) => {
    const node = ev.target.closest(".piece");
    if (node) onPieceClick(+node.dataset.cell);
  });
  G.layer.style.setProperty("--n", n);
  el.board.parentElement.insertBefore(G.layer, el.banner);
  G.pieces.clear();
}

function makePiece(cell, player) {
  const n = G.snap.N;
  const p = document.createElement("div");
  p.className = "piece";
  p.dataset.p = player;
  p.style.setProperty("--n", n);
  p.dataset.cell = cell;
  p.style.setProperty("--r", Math.floor(cell / n));
  p.style.setProperty("--c", cell % n);
  G.layer.appendChild(p);
  G.pieces.set(cell, p);
  return p;
}

function placePieceAt(piece, cell) {
  const n = G.snap.N;
  piece.dataset.cell = cell;   // must stay in step, the click handler reads it
  piece.style.setProperty("--r", Math.floor(cell / n));
  piece.style.setProperty("--c", cell % n);
}

/** Force the DOM to match the authoritative board. */
function reconcile(board) {
  for (const [cell, node] of [...G.pieces]) {
    if (board[cell] === 0 || String(board[cell]) !== node.dataset.p) {
      node.remove();
      G.pieces.delete(cell);
    }
  }
  board.forEach((v, cell) => {
    if (v !== 0 && !G.pieces.has(cell)) makePiece(cell, v);
  });
}

/* --------------------------------------------------------- legal moves */

function legalIndex() {
  const idx = { place: new Set(), drop: new Set(), from: new Map(), pass: false };
  for (const m of G.snap.legal_moves || []) {
    if (m.kind === "place") idx.place.add(m.to);
    else if (m.kind === "drop") idx.drop.add(m.to);
    else if (m.kind === "move") {
      if (!idx.from.has(m.frm)) idx.from.set(m.frm, new Set());
      idx.from.get(m.frm).add(m.to);
    } else if (m.kind === "pass") idx.pass = true;
  }
  return idx;
}

function myTurn() {
  if (G.replay) return false;      // a replay is a recording, not a game
  return G.snap && !G.snap.game_over && !G.aiSides.includes(G.snap.to_move);
}

/* ------------------------------------------------------------- render */

function render() {
  const s = G.snap;
  if (!s) return;
  document.documentElement.dataset.phase = s.phase;
  const idx = legalIndex();
  const interactive = myTurn() && !G.busy;

  el.board.parentElement.style.setProperty(
    "--turn-colour", `var(--p${s.to_move})`);

  // cells
  G.cells.forEach((c, i) => {
    const empty = s.board[i] === 0;
    let playable = false, blocked = false, target = false;

    if (interactive) {
      if (s.phase === "placement") {
        playable = idx.place.has(i);
        blocked = empty && !playable;
      } else if (G.sel?.kind === "piece") {
        target = idx.from.get(G.sel.cell)?.has(i) ?? false;
        playable = target;
      } else if (G.sel?.kind === "reserve") {
        target = idx.drop.has(i);
        playable = target;
      }
    }
    c.dataset.playable = playable;
    c.dataset.blocked = blocked;
    c.dataset.target = target;
    c.dataset.last = G.lastMove === i;
    c.disabled = !playable;
    c.title = blocked ? "That would complete a line — not allowed while placing" : "";
  });

  // pieces
  for (const [cell, node] of G.pieces) {
    const mine = s.board[cell] === s.to_move;
    const movable = interactive && s.phase === "movement"
      && mine && idx.from.has(cell);
    node.dataset.selectable = movable;
    node.dataset.selected = G.sel?.kind === "piece" && G.sel.cell === cell;
  }

  // panels
  for (const p of [1, 2]) {
    $(`panel-${p}`).dataset.active = String(s.to_move === p && !s.game_over);
    $(`score-${p}`).textContent = s.scores[p];
    $(`turns-${p}`).textContent = s.phase === "placement" ? "—" : s.turns_left[p];
    $(`agent-${p}`).textContent = G.aiSpecs[p]
      ? `AI · ${G.aiSpecs[p]}` : "Human";
    renderTray(p, s.reserves[p], interactive && s.to_move === p
      && s.phase === "movement" && idx.drop.size > 0);
  }

  $("btn-undo").disabled = !G.canUndo || G.busy;
  $("btn-hint").setAttribute("aria-pressed", String(G.analysis));
  el.searchPanel.hidden = !G.analysis;
  document.documentElement.dataset.analysis = String(G.analysis);
  el.config.textContent =
    `${s.N}×${s.N} · connect ${s.K} · ${s.P} pieces each · first to ${s.S} · `
    + `${s.move_type === "teleport" ? "teleport" : "one-step"} moves · `
    + `drops ${s.drop_rule} · ${s.opening} opening`;

  renderStatus(idx);
  if (G.analysis && myTurn()) refreshAnalysis(); else clearHeat();
}

function renderTray(p, count, usable) {
  const box = $(`tray-pieces-${p}`);
  const have = box.children.length;
  if (have === count) {
    [...box.children].forEach((b) => {
      b.disabled = !usable;
      b.setAttribute("aria-pressed",
        String(usable && G.sel?.kind === "reserve" && G.snap.to_move === p));
    });
    return;
  }
  box.innerHTML = "";
  for (let i = 0; i < count; i++) {
    const b = document.createElement("button");
    b.className = "res";
    b.type = "button";
    b.disabled = !usable;
    b.setAttribute("aria-pressed",
      String(usable && G.sel?.kind === "reserve" && G.snap.to_move === p));
    b.title = usable ? "Drop this piece back onto the board" : "Reserve piece";
    b.addEventListener("click", () => {
      if (!usable) return;
      G.sel = G.sel?.kind === "reserve" ? null : { kind: "reserve" };
      render();
    });
    box.appendChild(b);
  }
}

function renderStatus(idx) {
  const s = G.snap;
  if (G.replay) {
    const f = G.replay.frames[G.replay.i];
    el.status.innerHTML = `<span class="ph">replay</span>`
      + (f.move ? `ply ${f.ply}: <strong>${f.mover ? NAMES[f.mover] : "pie rule"}</strong> `
                  + `${fmtMove(f.move)}`
                : "starting position");
    return;
  }
  if (s.game_over) { el.status.innerHTML = ""; return; }
  const phase = s.phase === "placement"
    ? `placing ${s.placements_made}/${s.placements_total}`
    : "movement";
  const who = `<strong>${NAMES[s.to_move]}</strong>`;
  let what;
  if (!myTurn()) what = `${who} is thinking…`;
  else if (s.phase === "placement") what = `${who}: click an empty cell to place`;
  else if (G.sel?.kind === "piece") what = `${who}: click a highlighted cell to move there`;
  else if (G.sel?.kind === "reserve") what = `${who}: click a highlighted cell to drop`;
  else if (idx.pass && idx.from.size === 0 && idx.drop.size === 0)
    what = `${who} has no legal move and must pass`;
  else what = `${who}: pick one of your pieces to move`
    + (idx.drop.size ? ", or a reserve piece to drop" : "");
  el.status.innerHTML = `<span class="ph">${phase}</span>${what}`;
}

/* ------------------------------------------------------------- events */

async function playEvents(events) {
  for (const e of events) {
    switch (e.type) {
      case "placed":
      case "dropped": {
        makePiece(e.cell, e.player);
        G.lastMove = e.cell;
        await wait(90);
        break;
      }
      case "moved": {
        const node = G.pieces.get(e.frm);
        if (node) {
          G.pieces.delete(e.frm);
          G.pieces.set(e.to, node);
          placePieceAt(node, e.to);
        }
        G.lastMove = e.to;
        await wait(200);
        break;
      }
      case "line_cleared": {
        const nodes = e.cells.map((c) => G.pieces.get(c)).filter(Boolean);
        nodes.forEach((nd) => nd.classList.add("flash"));
        await wait(340);
        nodes.forEach((nd) => nd.classList.add("leaving"));
        await wait(220);
        e.cells.forEach((c) => {
          G.pieces.get(c)?.remove();
          G.pieces.delete(c);
        });
        break;
      }
      case "scored": {
        bump($(`score-${e.player}`), e.total);
        await wait(180);
        break;
      }
      case "reserve_gain": {
        renderTray(e.player, e.total, false);
        await wait(120);
        break;
      }
      case "phase_change": {
        if (e.phase === "movement") await flashBanner(
          "Placement complete", "Now move your pieces to make a line");
        break;
      }
      case "game_over": {
        await wait(120);
        showResult(e);
        await wait(700);          // let the banner land before the sheet
        await openResults();
        break;
      }
    }
  }
}

function bump(node, value) {
  node.textContent = value;
  node.classList.add("bump");
  setTimeout(() => node.classList.remove("bump"), 220);
}

async function flashBanner(title, sub) {
  el.bannerTitle.textContent = title;
  el.bannerSub.textContent = sub;
  $("banner-btn").hidden = true;
  el.banner.hidden = false;
  await wait(1150);
  el.banner.hidden = true;
  $("banner-btn").hidden = false;
}

function showResult(e) {
  const s = G.snap;
  el.bannerTitle.textContent = e.winner === 0
    ? "Draw" : `${NAMES[e.winner]} wins`;
  el.bannerSub.textContent = e.reason === "cap"
    ? `Turn cap reached · ${s.scores[1]}–${s.scores[2]}`
    : `Reached ${s.S} point${s.S > 1 ? "s" : ""} · ${s.scores[1]}–${s.scores[2]}`;
  $("banner-btn").hidden = false;
  el.banner.hidden = false;
}

/* -------------------------------------------------------- interaction */

async function onCellClick(cell) {
  if (!myTurn() || G.busy) return;
  const idx = legalIndex();
  if (G.snap.phase === "placement") {
    if (idx.place.has(cell)) await send({ kind: "place", to: cell });
    return;
  }
  if (G.sel?.kind === "piece" && idx.from.get(G.sel.cell)?.has(cell)) {
    await send({ kind: "move", frm: G.sel.cell, to: cell });
  } else if (G.sel?.kind === "reserve" && idx.drop.has(cell)) {
    await send({ kind: "drop", to: cell });
  }
}

function onPieceClick(cell) {
  if (!myTurn() || G.busy) return;
  if (G.snap.phase !== "movement") return;
  if (G.snap.board[cell] !== G.snap.to_move) return;
  if (!legalIndex().from.has(cell)) return;
  G.sel = G.sel?.kind === "piece" && G.sel.cell === cell
    ? null : { kind: "piece", cell };
  render();
}

async function send(move) {
  G.busy = true;
  G.sel = null;
  render();
  try {
    const body = await api(`/api/game/${G.id}/move`, {
      method: "POST", body: JSON.stringify(move),
    });
    await absorb(body);
  } catch (err) {
    el.hintLine.textContent = String(err.message);
  } finally {
    G.busy = false;
    render();
  }
  await maybePie();
  await maybeAi();
}

async function absorb(body) {
  G.snap = body.state;
  G.snap.legal_moves = body.legal_moves;
  G.canUndo = body.can_undo;
  if (body.ai_specs) G.aiSpecs = numKeys(body.ai_specs);
  if (body.ai_sides) G.aiSides = body.ai_sides;
  await playEvents(body.events || []);
  reconcile(G.snap.board);
}

async function maybeAi() {
  while (G.snap && !G.snap.game_over && G.aiSides.includes(G.snap.to_move)) {
    G.busy = true;
    render();
    const side = G.snap.to_move;
    el.hintLine.textContent = `${NAMES[side]} (${G.aiSpecs[side]}) thinking…`;
    try {
      const body = await api(`/api/game/${G.id}/ai`, {
        method: "POST", body: JSON.stringify({ time_s: 2.0 }),
      });
      await absorb(body);
      const st = body.ai_stats || {};
      G.lastStats = st;
      if (G.analysis) renderSearchPanel(st);
      el.hintLine.textContent =
        `${G.aiSpecs[side]} · depth ${st.depth_reached ?? "?"} · `
        + `${(st.nodes ?? 0).toLocaleString()} nodes · `
        + `${((st.wall_time_s ?? 0) * 1000).toFixed(0)} ms`;
    } catch (err) {
      el.hintLine.textContent = String(err.message);
      break;
    } finally {
      G.busy = false;
      render();
    }
  }
}

/* ---------------------------------------------------------- analysis */

async function refreshAnalysis() {
  try {
    const h = await api(`/api/game/${G.id}/hint`);
    const vals = Object.values(h.eval_by_cell);
    if (!vals.length) return;
    // diverging scale: the midpoint is the median cell, so the tint says
    // "better or worse than average here", not "big or small number"
    const lo = Math.min(...vals), hi = Math.max(...vals);
    const span = hi - lo || 1;
    clearHeat();
    for (const [cell, v] of Object.entries(h.eval_by_cell)) {
      const t = (v - lo) / span;
      const d = document.createElement("div");
      d.className = "heat";
      d.style.background = t >= 0.5
        ? `color-mix(in srgb, var(--p${h.player}) ${Math.round((t - .5) * 110)}%, transparent)`
        : `color-mix(in srgb, var(--ink-faint) ${Math.round((.5 - t) * 60)}%, transparent)`;
      G.cells[+cell]?.appendChild(d);
    }
    drawThreats(h.threats);
    drawCandidates(h.top_moves);
    renderEvalBar(h.eval);
    renderCandidateList(h.top_moves);
    const best = h.top_moves.map((m) => fmtMove(m.move)).join(", ");
    el.hintLine.textContent = `eval ${h.eval.toFixed(1)} · best: ${best}`;
  } catch { /* analysis is best-effort, never block play on it */ }
}

/** Ring the cells where someone is one piece from a line. */
function drawThreats(threats) {
  if (!threats) return;
  for (const [player, cells] of Object.entries(threats)) {
    for (const c of cells) {
      const node = G.cells[c];
      if (node) node.dataset.threat = node.dataset.threat
        ? "both" : player;        // both sides want it: the key square
    }
  }
}

/** The top 3 candidate moves, drawn on the board with their scores. */
function drawCandidates(top) {
  const n = G.snap.N;
  if (!G.arrows) {
    G.arrows = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    G.arrows.setAttribute("class", "arrows");
    el.board.parentElement.insertBefore(G.arrows, el.banner);
  }
  G.arrows.setAttribute("viewBox", `0 0 ${n} ${n}`);
  G.arrows.innerHTML = "";
  const mid = (i) => [(i % n) + 0.5, Math.floor(i / n) + 0.5];
  (top || []).forEach((cand, rank) => {
    const m = cand.move;
    const g = document.createElementNS(G.arrows.namespaceURI, "g");
    g.setAttribute("class", "cand");
    g.dataset.rank = rank;
    if (m.kind === "move" && m.frm != null) {
      const [x1, y1] = mid(m.frm), [x2, y2] = mid(m.to);
      const ln = document.createElementNS(G.arrows.namespaceURI, "line");
      ln.setAttribute("x1", x1); ln.setAttribute("y1", y1);
      ln.setAttribute("x2", x2); ln.setAttribute("y2", y2);
      g.appendChild(ln);
    }
    if (m.to != null) {
      const [x, y] = mid(m.to);
      const ring = document.createElementNS(G.arrows.namespaceURI, "circle");
      ring.setAttribute("cx", x); ring.setAttribute("cy", y);
      ring.setAttribute("r", 0.34);
      g.appendChild(ring);
      const t = document.createElementNS(G.arrows.namespaceURI, "text");
      t.setAttribute("x", x); t.setAttribute("y", y + 0.085);
      t.textContent = String(rank + 1);
      g.appendChild(t);
    }
    G.arrows.appendChild(g);
  });
}

/** Eval as a bar leaning toward whoever is ahead. */
function renderEvalBar(value) {
  // the eval is unbounded, so squash it; 0 sits dead centre either way
  const t = Math.tanh(value / 400);
  const player = G.snap.to_move;
  const pct = 50 + (player === 1 ? t : -t) * 50;
  const fill = $("sp-evalfill");
  fill.style.width = `${Math.min(100, Math.max(0, pct)).toFixed(1)}%`;
  $("sp-eval").textContent =
    `${value >= 0 ? "+" : ""}${value.toFixed(1)} for ${NAMES[player]}`;
}

function renderCandidateList(top) {
  const ol = $("sp-top");
  ol.innerHTML = "";
  for (const c of top || []) {
    const li = document.createElement("li");
    li.innerHTML = `<span class="cm">${fmtMove(c.move)}</span>`
      + `<span class="cv">${c.value >= 0 ? "+" : ""}${c.value.toFixed(1)}</span>`;
    ol.appendChild(li);
  }
  if (!ol.children.length) ol.innerHTML = `<li class="none">no moves</li>`;
}

/** The AI's own numbers: this is the "show us it is really searching" panel. */
function renderSearchPanel(st) {
  const nodes = st.nodes ?? 0;
  const secs = st.wall_time_s ?? 0;
  $("sp-spec").textContent = st.spec ?? "—";
  $("sp-depth").textContent = st.depth_reached ?? "—";
  $("sp-nodes").textContent = nodes.toLocaleString();
  $("sp-nps").textContent = secs > 0
    ? Math.round(nodes / secs).toLocaleString() : "—";
  $("sp-tt").textContent = st.tt_hit_rate != null
    ? `${(st.tt_hit_rate * 100).toFixed(1)}%` : "—";
  $("sp-time").textContent = `${(secs * 1000).toFixed(0)} ms`;
}

function clearHeat() {
  for (const c of G.cells) {
    c.querySelector(".heat")?.remove();
    delete c.dataset.threat;
  }
  if (G.arrows) G.arrows.innerHTML = "";
}

function fmtMove(m) {
  return fmtMoveN(m, G.snap.N);
}

function numKeys(obj) {
  return Object.fromEntries(Object.entries(obj).map(([k, v]) => [+k, v]));
}

/* ------------------------------------------------------------ new game */

async function startGame(payload) {
  const body = await api("/api/game", {
    method: "POST", body: JSON.stringify(payload),
  });
  G.id = body.game_id;
  G.snap = body.state;
  G.snap.legal_moves = body.legal_moves;
  G.aiSides = body.ai_sides || [];
  G.aiSpecs = numKeys(body.ai_specs || {});
  G.canUndo = false;
  G.sel = null;
  G.lastMove = null;
  stopReplay();
  G.replay = null;
  G.live = null;
  G.lastReplay = null;
  el.replayBar.hidden = true;
  el.banner.hidden = true;
  el.hintLine.textContent = "";
  buildBoard(G.snap.N);
  reconcile(G.snap.board);
  render();
  await maybePie();
  await maybeAi();
}

function readForm() {
  const f = el.form;
  const num = (name) => +f.elements[name].value;
  const cfg = {
    N: num("N"), K: num("K"), P: num("P"), S: num("S"), M: num("M"),
    opening: f.elements.opening.value,
    move_type: f.elements.move_type.value,
    drop_rule: f.elements.drop_rule.value,
    phase2_first: f.elements.phase2_first.value,
  };
  const opponent = f.elements.opponent.value;
  const side = +document.querySelector('#side-chips .chip[aria-pressed="true"]')
    .dataset.side;
  const payload = { config: cfg };
  if (opponent) { payload.opponent = opponent; payload.ai_side = 3 - side; }
  return payload;
}

function validateForm() {
  const f = el.form;
  const N = +f.elements.N.value, K = +f.elements.K.value, P = +f.elements.P.value;
  for (const k of ["N", "K", "P", "S", "M"]) $(`v-${k}`).textContent = f.elements[k].value;
  drawPreview(N);
  let msg = "", warn = false;
  if (P < K + 2) { msg = `Needs at least ${K + 2} pieces each for connect ${K}.`; warn = true; }
  else if (2 * P > N * N) { msg = `${2 * P} pieces do not fit on ${N}×${N}.`; warn = true; }
  else if (K > N) { msg = `Connect ${K} needs a board at least ${K} wide.`; warn = true; }
  else {
    const occ = Math.round((2 * P / (N * N)) * 100);
    msg = `${occ}% of the board filled after placement`
      + (occ < 22 ? " — sparse, players may not interact."
        : occ > 42 ? " — crowded." : " — a good range.");
  }
  $("config-note").textContent = msg;
  $("config-note").dataset.warn = String(warn);
  $("start").disabled = warn;
}

async function setupDialog() {
  await setupAgents();
  const presets = await api("/api/presets");
  const chips = $("preset-chips");
  for (const [name, c] of Object.entries(presets)) {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "chip";
    b.textContent = `${name} · ${c.N}×${c.N} connect ${c.K}`;
    b.addEventListener("click", () => {
      for (const k of ["N", "K", "P", "S", "M"]) el.form.elements[k].value = c[k];
      el.form.elements.opening.value = c.opening;
      el.form.elements.move_type.value = c.move_type;
      el.form.elements.drop_rule.value = c.drop_rule;
      el.form.elements.phase2_first.value = c.phase2_first;
      [...chips.children].forEach((x) =>
        x.setAttribute("aria-pressed", String(x === b)));
      validateForm();
    });
    chips.appendChild(b);
  }
  chips.firstChild?.click();

  el.form.addEventListener("input", validateForm);
  for (const chip of document.querySelectorAll("#side-chips .chip")) {
    chip.addEventListener("click", () => {
      document.querySelectorAll("#side-chips .chip").forEach((x) =>
        x.setAttribute("aria-pressed", String(x === chip)));
    });
  }
  el.form.addEventListener("submit", async (ev) => {
    if (ev.submitter?.value !== "start") return;
    const payload = readForm();
    try { await startGame(payload); }
    catch (err) { el.hintLine.textContent = String(err.message); }
  });
}

/* ---------------------------------------------------- new game: extras */

/** Live board-size preview, so N and K mean something before you commit. */
function drawPreview(n) {
  const box = $("board-preview");
  if (box.dataset.n === String(n)) return;
  box.dataset.n = n;
  box.style.setProperty("--n", n);
  box.innerHTML = "";
  for (let i = 0; i < n * n; i++) {
    const d = document.createElement("i");
    box.appendChild(d);
  }
}

/** The opponent picker, labelled with each agent's measured Elo. */
async function setupAgents() {
  const sel = $("f-opponent");
  sel.innerHTML = "";
  const human = document.createElement("option");
  human.value = "";
  human.textContent = "Human vs human";
  sel.appendChild(human);
  try {
    const body = await api("/api/agents");
    G.agents = body.agents || [];
  } catch { G.agents = []; }
  for (const a of G.agents) {
    const o = document.createElement("option");
    o.value = a.spec;
    // the rating is the honest difficulty label: it is measured, not asserted
    o.textContent = a.elo ? `${a.label} · ${a.elo} Elo` : a.label;
    if (a.spec === "alphabeta:3") o.selected = true;
    sel.appendChild(o);
  }
}

/* ------------------------------------------------------- pie rule */

/** Ask player 2 to keep or swap, once, after player 1's first placement. */
async function maybePie() {
  if (!G.snap?.can_swap) return;
  // only a human sitting on player 2 gets the choice; an AI there just keeps
  if (G.aiSides.includes(2)) return;
  const choice = await new Promise((resolve) => {
    el.pie.addEventListener("close", () => resolve(el.pie.returnValue),
                            { once: true });
    el.pie.showModal();
  });
  if (choice !== "swap") return;
  try {
    const body = await api(`/api/game/${G.id}/swap`, { method: "POST" });
    await absorb(body);
    el.hintLine.textContent = "Sides swapped — you are now Player 1";
  } catch (err) { el.hintLine.textContent = String(err.message); }
  render();
}

/* ---------------------------------------------------- results screen */

async function openResults() {
  let rep;
  try { rep = await api(`/api/game/${G.id}/replay`); }
  catch (err) { el.hintLine.textContent = String(err.message); return; }
  G.lastReplay = rep;

  const s = G.snap;
  const w = rep.winner;
  $("r-title").textContent = w === 0 ? "Draw" : `${NAMES[w]} wins`;
  const byCap = s.turns_left[1] === 0 && s.turns_left[2] === 0;
  $("r-sub").textContent = byCap
    ? `Turn cap reached after ${rep.plies} plies`
    : `First to ${s.S} point${s.S > 1 ? "s" : ""}, in ${rep.plies} plies`;
  $("r-score-1").textContent = s.scores[1];
  $("r-score-2").textContent = s.scores[2];
  $("r-plies").textContent = rep.plies;
  $("r-points").textContent = rep.score_events.length;

  renderTimeline(rep);
  renderMoveList(rep);
  el.result.showModal();
}

function renderTimeline(rep) {
  const box = $("r-timeline");
  box.innerHTML = "";
  if (!rep.plies) return;
  const track = document.createElement("div");
  track.className = "track";
  for (const ev of rep.score_events) {
    const pip = document.createElement("button");
    pip.className = "pip";
    pip.type = "button";
    pip.dataset.p = ev.player;
    pip.style.left = `${(ev.ply / rep.plies) * 100}%`;
    pip.title = `ply ${ev.ply}: ${NAMES[ev.player]} scores `
      + `(${ev.total} total)`;
    pip.addEventListener("click", () => { el.result.close(); enterReplay(ev.ply); });
    track.appendChild(pip);
  }
  box.appendChild(track);
  const cap = document.createElement("p");
  cap.className = "note";
  cap.textContent = rep.score_events.length
    ? `${rep.score_events.length} line${rep.score_events.length > 1 ? "s" : ""} `
      + `cleared — click one to jump there`
    : "No lines were cleared.";
  box.appendChild(cap);
}

function renderMoveList(rep) {
  const ol = $("r-moves");
  ol.innerHTML = "";
  for (const f of rep.frames.slice(1)) {
    const li = document.createElement("li");
    li.dataset.p = f.mover ?? "";
    const b = document.createElement("button");
    b.type = "button";
    b.className = "mv";
    b.textContent = f.move ? fmtMoveN(f.move, rep.config.N) : "—";
    b.addEventListener("click", () => { el.result.close(); enterReplay(f.ply); });
    li.appendChild(b);
    ol.appendChild(li);
  }
}

async function downloadRecord() {
  try {
    const rec = await api(`/api/game/${G.id}/record`);
    const blob = new Blob([JSON.stringify(rec, null, 2)],
                          { type: "application/json" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `connectk-${G.id}.json`;
    a.click();
    URL.revokeObjectURL(a.href);
  } catch (err) { el.hintLine.textContent = String(err.message); }
}

/* ------------------------------------------------------------- replay */

/** Step through the saved frames using the live board's own rendering. */
async function enterReplay(startPly = 0) {
  const rep = G.lastReplay || await api(`/api/game/${G.id}/replay`)
    .catch(() => null);
  if (!rep) return;
  G.lastReplay = rep;
  if (!G.replay) G.live = G.snap;            // park the real game
  G.replay = { frames: rep.frames, i: 0, timer: null };
  el.banner.hidden = true;
  el.replayBar.hidden = false;
  $("rp-scrub").max = String(rep.frames.length - 1);
  buildBoard(rep.config.N);
  showFrame(startPly);
}

function showFrame(i) {
  const r = G.replay;
  if (!r) return;
  r.i = Math.max(0, Math.min(r.frames.length - 1, i));
  const f = r.frames[r.i];
  G.snap = { ...f.state, legal_moves: [] };
  G.sel = null;
  G.lastMove = f.move && f.move.to != null ? f.move.to : null;
  reconcile(G.snap.board);
  $("rp-scrub").value = String(r.i);
  $("rp-count").textContent = `${r.i} / ${r.frames.length - 1}`;
  render();
}

function stopReplay() {
  if (G.replay?.timer) {
    clearInterval(G.replay.timer);
    G.replay.timer = null;
  }
  $("rp-play").textContent = "▶";
}

function toggleReplayPlay() {
  const r = G.replay;
  if (!r) return;
  if (r.timer) { stopReplay(); return; }
  if (r.i >= r.frames.length - 1) showFrame(0);
  $("rp-play").textContent = "⏸";
  r.timer = setInterval(() => {
    if (r.i >= r.frames.length - 1) { stopReplay(); return; }
    showFrame(r.i + 1);
  }, 520);
}

/** Put the live game back exactly as it was. */
function exitReplay() {
  stopReplay();
  if (!G.replay) return;
  G.replay = null;
  if (G.live) {
    G.snap = G.live;
    G.live = null;
    buildBoard(G.snap.N);
    reconcile(G.snap.board);
  }
  el.replayBar.hidden = true;
  render();
  if (G.snap?.game_over) openResults();
}

/** fmtMove needs a board size; during a replay G.snap may not be set yet. */
function fmtMoveN(m, n) {
  const rc = (i) => `${String.fromCharCode(97 + (i % n))}${n - Math.floor(i / n)}`;
  if (m.kind === "move") return `${rc(m.frm)}→${rc(m.to)}`;
  if (m.kind === "pass") return "pass";
  if (m.kind === "swap") return "pie swap";
  return `${m.kind === "drop" ? "drop " : ""}${rc(m.to)}`;
}

/* ---------------------------------------------------------------- boot */

$("btn-new").addEventListener("click", () => el.dialog.showModal());
$("banner-btn").addEventListener("click", () => {
  el.banner.hidden = true;
  el.dialog.showModal();
});
$("btn-undo").addEventListener("click", async () => {
  if (G.busy) return;
  G.busy = true;
  try {
    const body = await api(`/api/game/${G.id}/undo`, { method: "POST" });
    G.snap = body.state;
    G.snap.legal_moves = body.legal_moves;
    G.canUndo = body.can_undo;
    G.sel = null;
    G.lastMove = null;
    el.banner.hidden = true;
    reconcile(G.snap.board);
  } catch (err) { el.hintLine.textContent = String(err.message); }
  finally { G.busy = false; render(); }
});
$("btn-hint").addEventListener("click", () => {
  G.analysis = !G.analysis;
  if (!G.analysis) el.hintLine.textContent = "";
  else if (G.lastStats) renderSearchPanel(G.lastStats);
  render();
});
$("r-new").addEventListener("click", () => {
  el.result.close();
  el.dialog.showModal();
});
$("r-replay").addEventListener("click", () => {
  el.result.close();
  enterReplay(0);
});
$("r-download").addEventListener("click", downloadRecord);

$("rp-first").addEventListener("click", () => { stopReplay(); showFrame(0); });
$("rp-prev").addEventListener("click", () => { stopReplay(); showFrame(G.replay.i - 1); });
$("rp-next").addEventListener("click", () => { stopReplay(); showFrame(G.replay.i + 1); });
$("rp-last").addEventListener("click", () =>
  { stopReplay(); showFrame(G.replay.frames.length - 1); });
$("rp-play").addEventListener("click", toggleReplayPlay);
$("rp-exit").addEventListener("click", exitReplay);
$("rp-scrub").addEventListener("input", (e) => {
  stopReplay();
  showFrame(+e.target.value);
});

document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && G.sel) { G.sel = null; render(); return; }
  if (!G.replay) return;
  if (e.key === "ArrowLeft") { stopReplay(); showFrame(G.replay.i - 1); }
  if (e.key === "ArrowRight") { stopReplay(); showFrame(G.replay.i + 1); }
  if (e.key === " ") { e.preventDefault(); toggleReplayPlay(); }
});

await setupDialog();
await startGame({ preset: "standard", opponent: "alphabeta:3", ai_side: 2 });
