document.addEventListener("DOMContentLoaded", () => {
  QurioApp.init("games");

  const catalog = [
    ["memory",              "Memory Match",       "Memory"],
    ["sudoku",              "Sudoku",             "Logic"],
    ["word_search",         "Word Search",        "Words"],
    ["pattern_recall",      "Pattern Recall",     "Memory"],
    ["quick_math",          "Quick Math",         "Math"],
    ["maze",                "Maze Escape",        "Logic"],
    ["reaction",            "Reaction Test",      "Focus"],
    ["scramble",            "Word Scramble",      "Words"],
    ["number_memory",       "Number Memory",      "Memory"],
    ["odd_one_out",         "Odd One Out",        "Focus"],
    ["tower_of_hanoi",      "Tower of Hanoi",     "Logic"],
    ["color_confusion",     "Color Confusion",    "Focus"],
    ["tangram",             "Tangram Puzzle",     "Visual"],
    ["light_connect",       "Light Connect",      "Logic"],
    ["crossword",           "Crossword",          "Words"],
    ["sequence_prediction", "Sequence Predict",   "Logic"],
    ["water_sort",          "Water Sort",         "Problem Solving"],
    ["jigsaw",              "Jigsaw Puzzle",      "Visual"],
    ["dual_n_back",         "Dual N-Back",        "Memory"],
    ["rapid_quiz",          "Rapid Quiz",         "Words"],
  ];

  const stage       = document.getElementById("gameStage");
  const tabs        = document.getElementById("gameTabs");
  const categoryTabs = document.getElementById("categoryTabs");
  const search      = document.getElementById("gameSearch");
  const difficulty  = document.getElementById("difficultySelect");

  let currentCategory = "All";
  let currentGame     = "memory";
  let gameStartedAt   = 0;

  // ── Category tabs ──────────────────────────────────────────────────────────
  const categories = ["All", ...new Set(catalog.map(c => c[2]))];
  categoryTabs.innerHTML = categories.map(cat =>
    `<button class="btn btn-secondary category-tab${cat === "All" ? " active" : ""}" data-category="${cat}">${cat}</button>`
  ).join("");
  categoryTabs.querySelectorAll("[data-category]").forEach(btn =>
    btn.addEventListener("click", () => {
      currentCategory = btn.dataset.category;
      categoryTabs.querySelectorAll("[data-category]").forEach(b => b.classList.remove("active"));
      btn.classList.add("active");
      renderTabs();
    })
  );

  search.addEventListener("input", renderTabs);
  difficulty.addEventListener("change", () => renderGame());

  function visibleGames() {
    const term = search.value.trim().toLowerCase();
    return catalog.filter(([id, name, cat]) =>
      (currentCategory === "All" || cat === currentCategory) &&
      (!term || name.toLowerCase().includes(term) || cat.toLowerCase().includes(term))
    );
  }

  function renderTabs() {
    const visible = visibleGames();
    if (visible.length && !visible.some(c => c[0] === currentGame)) currentGame = visible[0][0];
    tabs.innerHTML = visible.map(([id, name]) =>
      `<button class="btn btn-secondary game-tab${id === currentGame ? " active" : ""}" data-game="${id}">${name}</button>`
    ).join("");
    tabs.querySelectorAll("[data-game]").forEach(btn =>
      btn.addEventListener("click", () => {
        currentGame = btn.dataset.game;
        tabs.querySelectorAll("[data-game]").forEach(b => b.classList.remove("active"));
        btn.classList.add("active");
        renderGame();
      })
    );
    if (!visible.length) {
      stage.innerHTML = QurioApp.empty("search", "No games found", "Try another name or category.");
    } else {
      renderGame();
    }
  }

  async function begin(gameType) {
    const session = await QurioAPI.startGame({ game_type: gameType, difficulty: difficulty.value });
    gameStartedAt = Date.now();
    return session;
  }

  function finish(result, playAgain) {
    const pct = result.total ? Math.round((result.score / result.total) * 100) : 100;
    stage.innerHTML = `
      <div class="empty-state arena-card" style="gap:14px">
        <span class="empty-icon">${QurioApp.icon("trophy")}</span>
        <h3>Game Complete!</h3>
        <p style="font-size:28px;font-weight:800;color:var(--primary);margin:0">${result.score} / ${result.total}</p>
        ${result.detail ? `<p style="color:var(--muted);margin:0">${QurioApp.escapeHtml(result.detail)}</p>` : ""}
        <p style="margin:0">Score: <strong>${pct}%</strong> &nbsp;·&nbsp; Earned <strong>${result.xp_awarded} XP</strong></p>
        <button class="btn btn-primary" id="playAgain" style="margin-top:8px">Play again</button>
      </div>`;
    document.getElementById("playAgain").addEventListener("click", playAgain);
    QurioApp.refreshProgress().catch(() => {});
  }

  async function renderGame() {
    // Run any cleanup from the previous game (e.g. keyboard listeners)
    if (stage._cleanup) { stage._cleanup(); stage._cleanup = null; }
    stage.innerHTML = QurioApp.loading("Preparing challenge...");
    try {
      if      (currentGame === "memory")   await memoryGame();
      else if (currentGame === "sudoku")   await sudokuGame();
      else if (currentGame === "word_search") await wordSearchGame();
      else if (currentGame === "maze")     await mazeGame();
      else if (currentGame === "tangram")  await tangramGame();
      else if (currentGame === "jigsaw")   await jigsawGame();
      else if (currentGame === "reaction") await reactionGame();
      else                                 await mcqGame(currentGame);
    } catch (err) {
      stage.innerHTML = QurioApp.errorState(err.message);
    }
  }

  // ════════════════════════════════════════════════════════════════════════════
  // 1. MEMORY MATCH
  // ════════════════════════════════════════════════════════════════════════════
  async function memoryGame() {
    const session = await begin("memory");
    const revealed = new Set();
    let busy = false;
    stage.innerHTML = `
      <div class="arena-card">
        <div class="game-toolbar">
          <strong>Memory Match</strong>
          <span>Moves: <b id="memoryMoves">0</b></span>
        </div>
        <div class="memory-grid">${Array.from({ length: session.card_count }, (_, i) =>
          `<button class="memory-card" data-index="${i}" aria-label="Reveal card ${i+1}">?</button>`
        ).join("")}</div>
      </div>`;
    stage.querySelectorAll(".memory-card").forEach(card =>
      card.addEventListener("click", async () => {
        if (busy || revealed.has(card.dataset.index) || card.classList.contains("matched")) return;
        busy = true;
        try {
          const res = await QurioAPI.flipGameCard(session.session_id, Number(card.dataset.index));
          card.textContent = res.value;
          card.classList.add("flipped");
          revealed.add(card.dataset.index);
          if (res.revealed) {
            document.getElementById("memoryMoves").textContent = res.moves;
            const f = stage.querySelector(`[data-index="${res.revealed[0].index}"]`);
            const s = stage.querySelector(`[data-index="${res.revealed[1].index}"]`);
            if (res.match) {
              f.classList.add("matched"); s.classList.add("matched");
              if (res.complete) finish({ score: res.moves, total: session.pair_count, xp_awarded: res.xp_awarded, detail: `${res.moves} moves` }, () => renderGame());
            } else {
              setTimeout(() => {
                [f, s].forEach(el => { el.textContent = "?"; el.classList.remove("flipped"); revealed.delete(el.dataset.index); });
                busy = false;
              }, 650);
              return;
            }
          }
        } catch (e) { QurioApp.toast(e.message, "error"); }
        finally { busy = false; }
      })
    );
  }

  // ════════════════════════════════════════════════════════════════════════════
  // 2. SUDOKU — real 9×9 interactive grid
  // ════════════════════════════════════════════════════════════════════════════
  async function sudokuGame() {
    const session = await begin("sudoku");
    const board   = session.board;   // 9×9, 0 = blank
    const SIZE    = 9;

    // Track user inputs in a 9×9 array
    const userGrid = board.map(row => row.slice());

    function renderSudoku() {
      let html = `
        <div class="arena-card">
          <div class="game-toolbar">
            <strong>Sudoku</strong>
            <span>${session.blanks} cells to fill</span>
          </div>
          <div class="sudoku-grid" id="sudokuGrid">`;
      for (let r = 0; r < SIZE; r++) {
        for (let c = 0; c < SIZE; c++) {
          const val    = board[r][c];
          const isGiven = val !== 0;
          const boxR   = Math.floor(r / 3);
          const boxC   = Math.floor(c / 3);
          const border = `${r % 3 === 0 && r !== 0 ? "border-top:2px solid var(--primary)" : ""}${c % 3 === 0 && c !== 0 ? ";border-left:2px solid var(--primary)" : ""}`;
          html += `<input
            class="sudoku-cell${isGiven ? " given" : ""}"
            data-r="${r}" data-c="${c}"
            type="text" inputmode="numeric" maxlength="1"
            value="${isGiven ? val : (userGrid[r][c] || "")}"
            ${isGiven ? "readonly" : ""}
            aria-label="Row ${r+1}, column ${c+1}"
            style="${border}">`;
        }
      }
      html += `</div>
          <div style="display:flex;gap:10px;margin-top:16px;justify-content:flex-end">
            <button class="btn btn-secondary" id="sudokuClear">Clear</button>
            <button class="btn btn-primary" id="sudokuSubmit">Submit</button>
          </div>
          <p style="color:var(--muted);font-size:12px;margin-top:10px">Fill every row, column, and 3×3 box with digits 1–9 without repeating.</p>
        </div>`;
      stage.innerHTML = html;

      // Live input validation
      stage.querySelectorAll(".sudoku-cell:not(.given)").forEach(cell => {
        cell.addEventListener("input", () => {
          const v = cell.value.replace(/[^1-9]/g, "");
          cell.value = v ? v[0] : "";
          userGrid[+cell.dataset.r][+cell.dataset.c] = v ? +v[0] : 0;
          // Highlight conflicts
          highlightConflicts();
        });
        cell.addEventListener("keydown", e => {
          // Arrow key navigation
          const r = +cell.dataset.r, c = +cell.dataset.c;
          const moves = { ArrowUp: [-1,0], ArrowDown: [1,0], ArrowLeft: [0,-1], ArrowRight: [0,1] };
          if (moves[e.key]) {
            e.preventDefault();
            const [dr, dc] = moves[e.key];
            const nr = r + dr, nc = c + dc;
            if (nr >= 0 && nr < 9 && nc >= 0 && nc < 9) {
              stage.querySelector(`[data-r="${nr}"][data-c="${nc}"]`)?.focus();
            }
          }
        });
      });

      document.getElementById("sudokuClear").addEventListener("click", () => {
        for (let r = 0; r < 9; r++)
          for (let c = 0; c < 9; c++)
            if (board[r][c] === 0) userGrid[r][c] = 0;
        renderSudoku();
      });

      document.getElementById("sudokuSubmit").addEventListener("click", async () => {
        // Check all blanks filled
        const unfilled = userGrid.flat().filter((v, i) => board.flat()[i] === 0 && v === 0).length;
        if (unfilled > 0) {
          QurioApp.toast(`Fill all ${unfilled} remaining cells first`, "error");
          return;
        }
        try {
          const res = await QurioAPI.submitPuzzle(session.session_id, { board: userGrid });
          finish(res, () => renderGame());
        } catch (e) { QurioApp.toast(e.message, "error"); }
      });
    }

    function highlightConflicts() {
      stage.querySelectorAll(".sudoku-cell").forEach(cell => cell.classList.remove("conflict"));
      for (let r = 0; r < 9; r++) {
        for (let c = 0; c < 9; c++) {
          const v = userGrid[r][c];
          if (!v) continue;
          // Check row
          if (userGrid[r].filter((x, i) => x === v && i !== c).length) mark(r, c);
          // Check col
          if (userGrid.map(row => row[c]).filter((x, i) => x === v && i !== r).length) mark(r, c);
          // Check 3×3 box
          const br = Math.floor(r / 3) * 3, bc = Math.floor(c / 3) * 3;
          for (let dr = 0; dr < 3; dr++)
            for (let dc = 0; dc < 3; dc++)
              if ((br+dr !== r || bc+dc !== c) && userGrid[br+dr][bc+dc] === v) mark(r, c);
        }
      }
    }

    function mark(r, c) {
      stage.querySelector(`[data-r="${r}"][data-c="${c}"]`)?.classList.add("conflict");
    }

    renderSudoku();
  }

  // ════════════════════════════════════════════════════════════════════════════
  // 3. WORD SEARCH — real letter grid, click to select letters
  // ════════════════════════════════════════════════════════════════════════════
  async function wordSearchGame() {
    const session = await begin("word_search");
    const grid    = session.grid;    // array of strings, each row
    const words   = session.words;
    const size    = session.size;
    const found   = new Set();

    let selecting  = false;
    let startCell  = null;
    let currentSel = [];

    function renderWS() {
      let gridHtml = `<div class="ws-grid" id="wsGrid" style="--ws-size:${size}">`;
      for (let r = 0; r < size; r++) {
        for (let c = 0; c < size; c++) {
          gridHtml += `<button class="ws-cell" data-r="${r}" data-c="${c}" aria-label="${grid[r][c]}">${grid[r][c]}</button>`;
        }
      }
      gridHtml += `</div>`;

      const wordList = words.map(w =>
        `<span class="ws-word${found.has(w) ? " found" : ""}" id="wsword-${w}">${w}</span>`
      ).join("");

      stage.innerHTML = `
        <div class="arena-card">
          <div class="game-toolbar">
            <strong>Word Search</strong>
            <span id="wsCount">${found.size} / ${words.length} found</span>
          </div>
          <div class="ws-layout">
            ${gridHtml}
            <div class="ws-wordlist">
              <p style="color:var(--muted);font-size:12px;margin-bottom:8px">FIND THESE WORDS</p>
              ${wordList}
            </div>
          </div>
          <div style="display:flex;justify-content:flex-end;margin-top:14px">
            <button class="btn btn-primary" id="wsSubmit">Submit (${found.size}/${words.length})</button>
          </div>
        </div>`;

      bindWSEvents();
    }

    function bindWSEvents() {
      const cells = stage.querySelectorAll(".ws-cell");

      function getLineCells(from, to) {
        const r1 = +from.dataset.r, c1 = +from.dataset.c;
        const r2 = +to.dataset.r,   c2 = +to.dataset.c;
        const dr = Math.sign(r2 - r1), dc = Math.sign(c2 - c1);
        // Must be horizontal, vertical, or 45° diagonal
        const rdiff = Math.abs(r2 - r1), cdiff = Math.abs(c2 - c1);
        if (rdiff !== cdiff && rdiff !== 0 && cdiff !== 0) return [];
        const steps = Math.max(rdiff, cdiff);
        const result = [];
        for (let i = 0; i <= steps; i++) {
          result.push(stage.querySelector(`[data-r="${r1 + dr*i}"][data-c="${c1 + dc*i}"]`));
        }
        return result;
      }

      function clearHighlight() {
        cells.forEach(c => c.classList.remove("selecting"));
      }

      cells.forEach(cell => {
        cell.addEventListener("mousedown", () => {
          selecting  = true;
          startCell  = cell;
          currentSel = [cell];
          clearHighlight();
          cell.classList.add("selecting");
        });
        cell.addEventListener("mouseenter", () => {
          if (!selecting || !startCell) return;
          clearHighlight();
          currentSel = getLineCells(startCell, cell);
          currentSel.forEach(c => c?.classList.add("selecting"));
        });
      });

      document.addEventListener("mouseup", checkSelection, { once: false });
      stage.addEventListener("touchstart", e => {
        const t = e.touches[0];
        const target = document.elementFromPoint(t.clientX, t.clientY);
        if (target?.classList.contains("ws-cell")) {
          selecting = true; startCell = target; currentSel = [target];
          clearHighlight(); target.classList.add("selecting");
        }
      }, { passive: true });
      stage.addEventListener("touchmove", e => {
        if (!selecting) return;
        const t = e.touches[0];
        const target = document.elementFromPoint(t.clientX, t.clientY);
        if (target?.classList.contains("ws-cell")) {
          clearHighlight();
          currentSel = getLineCells(startCell, target);
          currentSel.forEach(c => c?.classList.add("selecting"));
        }
      }, { passive: true });
      stage.addEventListener("touchend", checkSelection);

      function checkSelection() {
        if (!selecting) return;
        selecting = false;
        const word = currentSel.map(c => c?.textContent || "").join("");
        const wordRev = word.split("").reverse().join("");
        const match = words.find(w => w === word || w === wordRev);
        if (match && !found.has(match)) {
          found.add(match);
          currentSel.forEach(c => { c?.classList.remove("selecting"); c?.classList.add("matched-cell"); });
          const label = stage.querySelector(`#wsword-${match}`);
          if (label) label.classList.add("found");
          stage.querySelector("#wsCount").textContent = `${found.size} / ${words.length} found`;
          stage.querySelector("#wsSubmit").textContent = `Submit (${found.size}/${words.length})`;
          QurioApp.toast(`Found: ${match}`, "success");
        } else {
          currentSel.forEach(c => c?.classList.remove("selecting"));
        }
        currentSel = [];
        startCell  = null;
      }

      document.getElementById("wsSubmit").addEventListener("click", async () => {
        try {
          const res = await QurioAPI.submitPuzzle(session.session_id, { found: [...found] });
          finish(res, () => renderGame());
        } catch (e) { QurioApp.toast(e.message, "error"); }
      });
    }

    renderWS();
  }

  // ════════════════════════════════════════════════════════════════════════════
  // 4. MAZE ESCAPE — navigate with arrow keys or swipe
  // ════════════════════════════════════════════════════════════════════════════
  async function mazeGame() {
    const session = await begin("maze");
    const grid = session.grid;       // 2D array: 0=passage, 1=wall
    const rows = session.rows;
    const cols = session.cols;
    const start = session.start;     // [r,c]
    const end   = session.end;       // [r,c]

    let pos  = [...start];
    const path = [pos.slice()];

    function renderMaze() {
      let html = `
        <div class="arena-card" style="max-width:min(520px,95vw)">
          <div class="game-toolbar">
            <strong>Maze Escape</strong>
            <span>Find the exit 🚪</span>
          </div>
          <div class="maze-grid" id="mazeGrid" style="--maze-cols:${cols};--maze-rows:${rows}">`;
      for (let r = 0; r < rows; r++) {
        for (let c = 0; c < cols; c++) {
          let cls = "maze-cell";
          if (grid[r][c] === 1) cls += " wall";
          else if (r === pos[0] && c === pos[1]) cls += " player";
          else if (r === end[0] && c === end[1]) cls += " exit";
          else if (r === start[0] && c === start[1]) cls += " start";
          html += `<div class="${cls}" data-r="${r}" data-c="${c}"></div>`;
        }
      }
      html += `</div>
          <div class="maze-controls" aria-label="Move player">
            <button class="btn btn-secondary maze-btn" data-dir="up">↑</button>
            <div style="display:flex;gap:8px">
              <button class="btn btn-secondary maze-btn" data-dir="left">←</button>
              <button class="btn btn-secondary maze-btn" data-dir="down">↓</button>
              <button class="btn btn-secondary maze-btn" data-dir="right">→</button>
            </div>
          </div>
          <p style="color:var(--muted);font-size:12px;margin-top:10px;text-align:center">
            Use arrow keys or the buttons to navigate. Reach the 🚪 exit.
          </p>
        </div>`;
      stage.innerHTML = html;
      stage.querySelector("#mazeGrid").focus?.();

      // Button controls
      stage.querySelectorAll(".maze-btn").forEach(btn =>
        btn.addEventListener("click", () => move(btn.dataset.dir))
      );
    }

    function move(dir) {
      const [r, c] = pos;
      const delta  = { up: [-1,0], down: [1,0], left: [0,-1], right: [0,1] }[dir] || [0,0];
      const nr = r + delta[0], nc = c + delta[1];
      if (nr < 0 || nr >= rows || nc < 0 || nc >= cols) return;
      if (grid[nr][nc] === 1) return; // wall
      pos = [nr, nc];
      path.push(pos.slice());

      // Update just the changed cells for performance
      stage.querySelector(`[data-r="${r}"][data-c="${c}"]`)?.classList.remove("player");
      const old = stage.querySelector(`[data-r="${r}"][data-c="${c}"]`);
      if (old) {
        if (r === start[0] && c === start[1]) old.classList.add("start");
        // mark visited
        old.classList.add("visited");
      }
      const newCell = stage.querySelector(`[data-r="${nr}"][data-c="${nc}"]`);
      if (newCell) { newCell.classList.remove("exit","start","visited"); newCell.classList.add("player"); }

      // Check win
      if (nr === end[0] && nc === end[1]) {
        setTimeout(async () => {
          try {
            const res = await QurioAPI.submitPuzzle(session.session_id, { path });
            finish(res, () => renderGame());
          } catch (e) { QurioApp.toast(e.message, "error"); }
        }, 300);
      }
    }

    // Keyboard navigation
    const keyHandler = e => {
      const map = { ArrowUp:"up", ArrowDown:"down", ArrowLeft:"left", ArrowRight:"right",
                    w:"up", s:"down", a:"left", d:"right" };
      if (map[e.key]) { e.preventDefault(); move(map[e.key]); }
    };
    document.addEventListener("keydown", keyHandler);

    // Touch/swipe
    let touchStart = null;
    stage.addEventListener("touchstart", e => { touchStart = e.touches[0]; }, { passive: true });
    stage.addEventListener("touchend", e => {
      if (!touchStart) return;
      const dx = e.changedTouches[0].clientX - touchStart.clientX;
      const dy = e.changedTouches[0].clientY - touchStart.clientY;
      if (Math.abs(dx) > Math.abs(dy)) move(dx > 0 ? "right" : "left");
      else                              move(dy > 0 ? "down"  : "up");
      touchStart = null;
    });

    renderMaze();

    // Clean up listener when another game is selected
    const origRender = renderGame;
    stage._cleanup = () => document.removeEventListener("keydown", keyHandler);
  }

  // ════════════════════════════════════════════════════════════════════════════
  // 5. TANGRAM — drag & drop pieces onto target grid
  // ════════════════════════════════════════════════════════════════════════════
  async function tangramGame() {
    const session    = await begin("tangram");
    const pieces     = session.pieces;       // array of piece objects
    const target     = session.target_name;
    const silhouette = session.target_silhouette;
    const slotSize   = session.slot_size || 70;
    const gridCols   = session.grid_cols || 8;
    const gridRows   = session.grid_rows || 8;

    // Track placement: gridPlacements[row][col] = pieceId | null
    const gridPlacements = Array.from({ length: gridRows }, () => Array(gridCols).fill(null));
    const piecePlaced    = {};  // pieceId → {row, col}

    function colorForPiece(id) {
      const colors = ["#8b7cf6","#55c7fa","#43d49b","#f7b955","#ff7185","#c4b5fd","#67e8f9"];
      return colors[id % colors.length];
    }

    function renderTangram() {
      // Build SVG silhouette hints
      const silhouettes = {
        square: `<rect x="5" y="5" width="90" height="90" fill="none" stroke="var(--primary)" stroke-width="3" stroke-dasharray="8"/>`,
        house:  `<polygon points="50,5 95,40 95,95 5,95 5,40" fill="none" stroke="var(--primary)" stroke-width="3" stroke-dasharray="8"/>`,
        arrow:  `<polygon points="50,5 95,50 70,50 70,95 30,95 30,50 5,50" fill="none" stroke="var(--primary)" stroke-width="3" stroke-dasharray="8"/>`,
      };

      stage.innerHTML = `
        <div class="arena-card">
          <div class="game-toolbar">
            <strong>Tangram — ${QurioApp.escapeHtml(target)}</strong>
            <span>Drag pieces to the board</span>
          </div>
          <div class="tangram-layout">
            <div class="tangram-left">
              <p style="color:var(--muted);font-size:11px;margin-bottom:6px">TARGET SHAPE</p>
              <svg class="tangram-target" viewBox="0 0 100 100" width="120" height="120">
                ${silhouettes[silhouette] || silhouettes.square}
              </svg>
              <p style="color:var(--muted);font-size:11px;margin-top:14px;margin-bottom:6px">PIECES</p>
              <div class="tangram-tray" id="tangramTray">
                ${pieces.map(p => `
                  <div class="tangram-piece" id="piece-${p.id}"
                    draggable="true"
                    data-id="${p.id}"
                    style="background:${colorForPiece(p.id)}"
                    title="${p.shape} (${p.size})"
                    aria-label="Piece ${p.id+1}: ${p.shape}">
                    <svg viewBox="0 0 50 50" width="44" height="44">
                      ${p.shape === "square"
                        ? `<rect x="5" y="5" width="40" height="40" fill="white" opacity="0.8"/>`
                        : p.shape === "parallelogram"
                        ? `<polygon points="5,40 20,10 45,10 30,40" fill="white" opacity="0.8"/>`
                        : `<polygon points="25,5 45,45 5,45" fill="white" opacity="0.8"/>`
                      }
                    </svg>
                    <span style="font-size:9px;color:white;opacity:0.9">${p.id+1}</span>
                  </div>`).join("")}
              </div>
            </div>
            <div class="tangram-right">
              <p style="color:var(--muted);font-size:11px;margin-bottom:6px">PLACEMENT BOARD</p>
              <div class="tangram-board" id="tangramBoard"
                style="--tg-cols:${gridCols};--tg-slot:${slotSize}px">
                ${Array.from({ length: gridRows * gridCols }, (_, i) => {
                  const r = Math.floor(i / gridCols), c = i % gridCols;
                  return `<div class="tangram-slot" data-r="${r}" data-c="${c}"></div>`;
                }).join("")}
              </div>
            </div>
          </div>
          <div style="display:flex;gap:10px;justify-content:flex-end;margin-top:14px">
            <button class="btn btn-secondary" id="tangramReset">Reset</button>
            <button class="btn btn-primary" id="tangramSubmit">Submit</button>
          </div>
          <p style="color:var(--muted);font-size:12px;margin-top:8px">
            Drag each piece onto the board. Aim to fill the target shape outline.
          </p>
        </div>`;

      // ── Drag & drop ──────────────────────────────────────────────────────
      let dragId = null;

      stage.querySelectorAll(".tangram-piece").forEach(el => {
        el.addEventListener("dragstart", e => {
          dragId = +el.dataset.id;
          e.dataTransfer.effectAllowed = "move";
        });
      });

      stage.querySelectorAll(".tangram-slot").forEach(slot => {
        slot.addEventListener("dragover", e => { e.preventDefault(); slot.classList.add("drag-over"); });
        slot.addEventListener("dragleave", () => slot.classList.remove("drag-over"));
        slot.addEventListener("drop", e => {
          e.preventDefault();
          slot.classList.remove("drag-over");
          if (dragId === null) return;
          const r = +slot.dataset.r, c = +slot.dataset.c;

          // Remove from previous slot if was placed
          if (piecePlaced[dragId] !== undefined) {
            const { row: pr, col: pc } = piecePlaced[dragId];
            gridPlacements[pr][pc] = null;
            const prevSlot = stage.querySelector(`[data-r="${pr}"][data-c="${pc}"]`);
            if (prevSlot) { prevSlot.innerHTML = ""; prevSlot.classList.remove("occupied"); }
          }

          // Remove from another piece if slot is occupied
          const existing = gridPlacements[r][c];
          if (existing !== null) {
            delete piecePlaced[existing];
            const existingPiece = stage.querySelector(`#piece-${existing}`);
            if (!existingPiece) {
              const tray = document.getElementById("tangramTray");
              const newEl = document.createElement("div");
              newEl.className = "tangram-piece";
              newEl.id = `piece-${existing}`;
              newEl.dataset.id = existing;
              newEl.draggable = true;
              newEl.style.background = colorForPiece(existing);
              newEl.textContent = existing + 1;
              tray.appendChild(newEl);
            }
          }

          gridPlacements[r][c] = dragId;
          piecePlaced[dragId] = { row: r, col: c };

          // Move piece visually into slot
          slot.innerHTML = `<div style="width:100%;height:100%;background:${colorForPiece(dragId)};border-radius:6px;display:grid;place-items:center;color:white;font-weight:800;font-size:13px">${dragId+1}</div>`;
          slot.classList.add("occupied");

          // Remove from tray
          stage.querySelector(`#piece-${dragId}`)?.remove();
          dragId = null;
        });
      });

      document.getElementById("tangramReset").addEventListener("click", renderTangram);

      document.getElementById("tangramSubmit").addEventListener("click", async () => {
        const placements = Object.entries(piecePlaced).map(([id, { row, col }]) => ({
          piece_id: +id, x: col, y: row, rotation: 0
        }));
        if (placements.length < pieces.length) {
          QurioApp.toast(`Place all ${pieces.length} pieces before submitting`, "error");
          return;
        }
        try {
          const res = await QurioAPI.submitPuzzle(session.session_id, { placements });
          finish(res, () => renderGame());
        } catch (e) { QurioApp.toast(e.message, "error"); }
      });
    }

    renderTangram();
  }

  // ════════════════════════════════════════════════════════════════════════════
  // 6. JIGSAW — drag emoji tiles to correct grid positions
  // ════════════════════════════════════════════════════════════════════════════
  async function jigsawGame() {
    const session   = await begin("jigsaw");
    const tiles     = session.tiles;       // [{id, emoji, current_row, current_col}]
    const gridSize  = session.grid_size;
    const imageName = session.image_name;

    // Current board state: board[r][c] = tile | null
    const board = Array.from({ length: gridSize }, () => Array(gridSize).fill(null));
    tiles.forEach(t => { board[t.current_row][t.current_col] = t; });

    let dragTile = null;   // { id, fromRow, fromCol }

    function renderJigsaw() {
      let html = `
        <div class="arena-card">
          <div class="game-toolbar">
            <strong>Jigsaw — ${QurioApp.escapeHtml(imageName)}</strong>
            <span>Arrange the tiles into the correct order</span>
          </div>
          <div class="jigsaw-grid" id="jigsawGrid" style="--js-size:${gridSize}">`;
      for (let r = 0; r < gridSize; r++) {
        for (let c = 0; c < gridSize; c++) {
          const t = board[r][c];
          html += `<div class="jigsaw-cell" data-r="${r}" data-c="${c}">
            ${t ? `<div class="jigsaw-tile" draggable="true" data-id="${t.id}" data-row="${r}" data-col="${c}"
              title="Tile ${t.id}">${t.emoji}</div>` : ""}
          </div>`;
        }
      }
      html += `</div>
          <div style="display:flex;gap:10px;justify-content:flex-end;margin-top:16px">
            <button class="btn btn-secondary" id="jigsawShuffle">Shuffle</button>
            <button class="btn btn-primary"   id="jigsawSubmit">Submit</button>
          </div>
          <p style="color:var(--muted);font-size:12px;margin-top:8px">
            Drag and swap tiles until the ${imageName} image is complete (top-left → bottom-right order).
          </p>
        </div>`;
      stage.innerHTML = html;
      bindJigsawEvents();
    }

    function bindJigsawEvents() {
      // Drag start
      stage.querySelectorAll(".jigsaw-tile").forEach(tile => {
        tile.addEventListener("dragstart", e => {
          dragTile = { id: +tile.dataset.id, fromRow: +tile.dataset.row, fromCol: +tile.dataset.col };
          e.dataTransfer.effectAllowed = "move";
          tile.classList.add("dragging");
        });
        tile.addEventListener("dragend", () => tile.classList.remove("dragging"));
      });

      // Drop target — any cell
      stage.querySelectorAll(".jigsaw-cell").forEach(cell => {
        cell.addEventListener("dragover", e => { e.preventDefault(); cell.classList.add("drag-over"); });
        cell.addEventListener("dragleave", () => cell.classList.remove("drag-over"));
        cell.addEventListener("drop", e => {
          e.preventDefault();
          cell.classList.remove("drag-over");
          if (!dragTile) return;
          const toRow = +cell.dataset.r, toCol = +cell.dataset.c;
          if (toRow === dragTile.fromRow && toCol === dragTile.fromCol) { dragTile = null; return; }

          // Swap tiles in board model
          const fromTile = board[dragTile.fromRow][dragTile.fromCol];
          const toTile   = board[toRow][toCol];
          board[dragTile.fromRow][dragTile.fromCol] = toTile;
          board[toRow][toCol] = fromTile;

          // Re-render just the two cells
          renderCell(dragTile.fromRow, dragTile.fromCol);
          renderCell(toRow, toCol);
          dragTile = null;

          // Check if solved
          if (isSolved()) {
            QurioApp.toast("Puzzle solved! Submitting…", "success");
            setTimeout(() => document.getElementById("jigsawSubmit")?.click(), 500);
          }
        });
      });

      document.getElementById("jigsawShuffle").addEventListener("click", () => {
        // Fisher-Yates shuffle of board
        const flat = board.flat().filter(Boolean);
        for (let i = flat.length - 1; i > 0; i--) {
          const j = Math.floor(Math.random() * (i + 1));
          [flat[i], flat[j]] = [flat[j], flat[i]];
        }
        let k = 0;
        for (let r = 0; r < gridSize; r++)
          for (let c = 0; c < gridSize; c++)
            board[r][c] = flat[k++] || null;
        renderJigsaw();
      });

      document.getElementById("jigsawSubmit").addEventListener("click", async () => {
        const placements = [];
        for (let r = 0; r < gridSize; r++)
          for (let c = 0; c < gridSize; c++)
            if (board[r][c]) placements.push({ id: board[r][c].id, row: r, col: c });
        try {
          const res = await QurioAPI.submitPuzzle(session.session_id, { placements });
          finish(res, () => renderGame());
        } catch (e) { QurioApp.toast(e.message, "error"); }
      });
    }

    function renderCell(r, c) {
      const cell = stage.querySelector(`[data-r="${r}"][data-c="${c}"]`);
      if (!cell) return;
      const t = board[r][c];
      cell.innerHTML = t
        ? `<div class="jigsaw-tile" draggable="true" data-id="${t.id}" data-row="${r}" data-col="${c}"
             title="Tile ${t.id}">${t.emoji}</div>`
        : "";
      // Re-bind drag on new element
      const newTile = cell.querySelector(".jigsaw-tile");
      if (newTile) {
        newTile.addEventListener("dragstart", e => {
          dragTile = { id: +newTile.dataset.id, fromRow: +newTile.dataset.row, fromCol: +newTile.dataset.col };
          e.dataTransfer.effectAllowed = "move";
          newTile.classList.add("dragging");
        });
        newTile.addEventListener("dragend", () => newTile.classList.remove("dragging"));
      }
    }

    function isSolved() {
      for (let r = 0; r < gridSize; r++)
        for (let c = 0; c < gridSize; c++) {
          const t = board[r][c];
          if (!t) return false;
          // correct position is sequential: tile id N belongs at row=floor(N/gridSize), col=N%gridSize
          if (t.id !== r * gridSize + c) return false;
        }
      return true;
    }

    renderJigsaw();
  }

  // ════════════════════════════════════════════════════════════════════════════
  // 7. REACTION TEST
  // ════════════════════════════════════════════════════════════════════════════
  async function reactionGame() {
    const session = await begin("reaction");
    let state = "idle";
    let readyAt = 0;
    stage.innerHTML = `
      <div class="arena-card">
        <div class="game-toolbar"><strong>Reaction Test</strong><span id="reactionResult">Ready</span></div>
        <div class="reaction-zone" id="reactionZone" tabindex="0" role="button" aria-label="Reaction zone">
          <h2>Tap to begin</h2><p style="color:var(--muted)">React as fast as possible when it turns green</p>
        </div>
      </div>`;
    const zone   = document.getElementById("reactionZone");
    const result = document.getElementById("reactionResult");

    async function handleTap() {
      if (state === "idle") {
        state = "waiting";
        zone.className = "reaction-zone ready";
        zone.innerHTML = "<h2>Wait...</h2>";
        const delay = 1200 + Math.floor(Math.random() * 2800);
        setTimeout(() => {
          if (state !== "waiting") return;
          state = "go";
          readyAt = performance.now();
          zone.className = "reaction-zone go";
          zone.innerHTML = "<h2>TAP NOW! ⚡</h2>";
        }, delay);
      } else if (state === "waiting") {
        state = "idle";
        zone.className = "reaction-zone";
        zone.innerHTML = "<h2>Too early! Tap to retry</h2>";
        result.textContent = "False start";
      } else if (state === "go") {
        const ms = Math.round(performance.now() - readyAt);
        state = "done";
        zone.className = "reaction-zone";
        zone.innerHTML = `<h2>${ms} ms</h2><p>${ms < 200 ? "🔥 Lightning!" : ms < 300 ? "⚡ Fast!" : ms < 500 ? "👍 Good" : "🐢 Slow"}</p>`;
        result.textContent = `${ms} ms`;
        try {
          const res = await QurioAPI.completeGame(session.session_id, {
            answers: [ms < 500 ? 0 : 1],
            elapsed_seconds: Math.floor((Date.now() - gameStartedAt) / 1000)
          });
          setTimeout(() => finish({ ...res, detail: `${ms} ms reaction time` }, () => renderGame()), 900);
        } catch (e) { QurioApp.toast(e.message, "error"); }
      }
    }

    zone.addEventListener("click", handleTap);
    zone.addEventListener("keydown", e => { if (e.key === " " || e.key === "Enter") { e.preventDefault(); handleTap(); } });
  }

  // ════════════════════════════════════════════════════════════════════════════
  // 8. GENERIC MCQ GAME (handles all remaining question-based games)
  // ════════════════════════════════════════════════════════════════════════════
  async function mcqGame(gameType) {
    const session   = await begin(gameType);
    const questions = session.questions || [];
    let index       = 0;
    const answers   = [];
    const meta      = catalog.find(c => c[0] === gameType) || [gameType, gameType, ""];

    function showQuestion() {
      if (!questions.length) {
        stage.innerHTML = QurioApp.empty("circle-help", "Challenge unavailable", "Try another difficulty.");
        return;
      }
      const q   = questions[index];
      const pct = ((index + 1) / questions.length) * 100;
      stage.innerHTML = `
        <div class="arena-card">
          <div class="arena-progress"><span style="width:${pct}%"></span></div>
          <div class="game-toolbar">
            <strong>${QurioApp.escapeHtml(meta[1])}</strong>
            <span>${index + 1} / ${questions.length}</span>
          </div>
          <h2 style="margin:0 0 18px;font-size:clamp(15px,2.4vw,20px)">${QurioApp.escapeHtml(q.question)}</h2>
          <div class="quiz-options">
            ${q.options.map((opt, i) =>
              `<button class="btn btn-secondary game-answer" data-answer="${i}">${QurioApp.escapeHtml(opt)}</button>`
            ).join("")}
          </div>
        </div>`;

      stage.querySelectorAll(".game-answer").forEach(btn =>
        btn.addEventListener("click", async () => {
          // Flash correct/incorrect
          const chosen = +btn.dataset.answer;
          stage.querySelectorAll(".game-answer").forEach(b => b.disabled = true);
          answers.push(chosen);
          index++;
          if (index < questions.length) {
            setTimeout(showQuestion, 160);
          } else {
            try {
              const res = await QurioAPI.completeGame(session.session_id, {
                answers,
                elapsed_seconds: Math.floor((Date.now() - gameStartedAt) / 1000)
              });
              finish(res, () => renderGame());
            } catch (e) { stage.innerHTML = QurioApp.errorState(e.message); }
          }
        })
      );
    }
    showQuestion();
  }

  renderTabs();
});
