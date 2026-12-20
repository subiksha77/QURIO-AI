document.addEventListener("DOMContentLoaded", () => {
  QurioApp.init("games");
  const stage = document.getElementById("gameStage");
  let currentGame = "memory";
  let runTimer = null;
  let gameStartedAt = 0;

  document.querySelectorAll(".game-tab").forEach(tab => tab.addEventListener("click", () => {
    if (runTimer) clearInterval(runTimer);
    document.querySelectorAll(".game-tab").forEach(item => item.classList.remove("active"));
    tab.classList.add("active");
    currentGame = tab.dataset.game;
    renderGame();
  }));
  renderGame();

  async function begin(gameType) {
    const result = await QurioAPI.startGame({ game_type: gameType });
    gameStartedAt = Date.now();
    return result;
  }

  function showError(error) {
    stage.innerHTML = QurioApp.errorState(error.message);
  }

  function finishCard(result, playAgain) {
    const summary = result.summary || `Your validated score: ${result.score} / ${result.total}.`;
    stage.innerHTML = `<div class="empty-state"><span class="empty-icon">${QurioApp.icon("trophy")}</span><h3>Game complete</h3><p>${QurioApp.escapeHtml(summary)} Earned ${result.xp_awarded} XP.</p><button class="btn btn-primary" id="gameAgain">Play again</button></div>`;
    document.getElementById("gameAgain").addEventListener("click", playAgain);
    QurioApp.refreshProgress().catch(error => QurioApp.toast(error.message, "error"));
    if (window.lucide) lucide.createIcons();
  }

  async function renderGame() {
    if (runTimer) clearInterval(runTimer);
    runTimer = null;
    stage.innerHTML = QurioApp.loading("Preparing a secure game session...");
    try {
      if (currentGame === "memory") await memoryGame();
      if (currentGame === "quick") await quickQuiz();
      if (currentGame === "scramble") await wordScramble();
      if (currentGame === "focus") await focusSprint();
      if (currentGame === "number") await numberChallenge();
    } catch (error) {
      showError(error);
    }
  }

  async function memoryGame() {
    const session = await begin("memory");
    let moves = 0;
    let busy = false;
    let mismatchPending = false;
    const revealed = new Set();
    stage.innerHTML = `<div class="game-toolbar"><div><strong>Moves:</strong> <span id="memoryMoves">0</span></div></div><div class="memory-grid">${Array.from({ length: session.card_count }, (_, index) => `<button class="memory-card" data-index="${index}" aria-label="Reveal card ${index + 1}">?</button>`).join("")}</div>`;
    stage.querySelectorAll(".memory-card").forEach(card => card.addEventListener("click", async () => {
      if (busy || mismatchPending || card.classList.contains("matched") || revealed.has(card.dataset.index)) return;
      busy = true;
      try {
        const index = Number(card.dataset.index);
        const response = await QurioAPI.flipGameCard(session.session_id, index);
        card.textContent = response.value;
        card.classList.add("flipped");
        revealed.add(card.dataset.index);
        if (response.revealed) {
          moves = response.moves;
          document.getElementById("memoryMoves").textContent = moves;
          const first = stage.querySelector(`[data-index="${response.revealed[0].index}"]`);
          const second = stage.querySelector(`[data-index="${response.revealed[1].index}"]`);
          if (response.match) {
            [first, second].forEach(item => item.classList.add("matched"));
            if (response.complete) {
              QurioApp.toast(`Memory game completed · +${response.xp_awarded} XP`, "success");
              setTimeout(() => finishCard({ summary: `Matched ${session.pair_count} pairs in ${moves} moves.`, xp_awarded: response.xp_awarded }, () => renderGame()), 500);
            }
          } else {
            mismatchPending = true;
            setTimeout(() => {
              [first, second].forEach(item => {
                item.textContent = "?";
                item.classList.remove("flipped");
                revealed.delete(item.dataset.index);
              });
              mismatchPending = false;
            }, 650);
          }
        }
      } catch (error) {
        QurioApp.toast(error.message, "error");
      } finally {
        busy = false;
      }
    }));
  }

  async function quickQuiz() {
    const session = await begin("quick");
    let selected = null;
    let index = 0;
    const answers = [];
    function showQuestion() {
      const item = session.questions[index];
      stage.innerHTML = `<div class="game-toolbar"><strong>Question ${index + 1}/${session.questions.length}</strong></div><h2>${QurioApp.escapeHtml(item.question)}</h2><div class="quiz-options">${item.options.map((option, i) => `<button class="btn btn-secondary game-answer" data-answer="${i}">${QurioApp.escapeHtml(option)}</button>`).join("")}</div>`;
      stage.querySelectorAll("[data-answer]").forEach(button => button.addEventListener("click", () => {
        if (selected) return;
        selected = button;
        answers.push(Number(button.dataset.answer));
        button.classList.add("active");
        setTimeout(async () => {
          selected = null;
          index += 1;
          if (index < session.questions.length) showQuestion();
          else {
            try {
              const result = await QurioAPI.completeGame(session.session_id, { answers, elapsed_seconds: Math.floor((Date.now() - gameStartedAt) / 1000) });
              finishCard(result, () => renderGame());
            } catch (error) { showError(error); }
          }
        }, 300);
      }));
    }
    showQuestion();
  }

  async function wordScramble() {
    const session = await begin("scramble");
    let index = 0;
    const answers = [];
    function showPuzzle() {
      const puzzle = session.puzzles[index];
      stage.innerHTML = `<div class="game-toolbar"><strong>Puzzle ${index + 1}/${session.puzzles.length}</strong></div><div class="scramble-word">${QurioApp.escapeHtml(puzzle.scrambled)}</div><div class="field" style="max-width:420px;margin:20px auto"><label for="scrambleInput">Unscramble the word</label><input id="scrambleInput" autocomplete="off"><small style="color:var(--muted)">Hint: ${QurioApp.escapeHtml(puzzle.hint)}</small></div><div style="text-align:center"><button class="btn btn-primary" id="scrambleSubmit">Submit</button></div>`;
      const submit = () => {
        const input = document.getElementById("scrambleInput");
        if (!input.value.trim()) return;
        answers.push(input.value.trim());
        index += 1;
        if (index < session.puzzles.length) showPuzzle();
        else complete();
      };
      document.getElementById("scrambleSubmit").addEventListener("click", submit);
      document.getElementById("scrambleInput").addEventListener("keydown", event => {
        if (event.key === "Enter") submit();
      });
    }
    async function complete() {
      try {
        const result = await QurioAPI.completeGame(session.session_id, { answers, elapsed_seconds: Math.floor((Date.now() - gameStartedAt) / 1000) });
        finishCard(result, () => renderGame());
      } catch (error) { showError(error); }
    }
    showPuzzle();
  }

  async function focusSprint() {
    const session = await begin("focus");
    let remaining = 25 * 60;
    let running = null;
    stage.innerHTML = `<div class="empty-state" style="min-height:380px"><span class="eyebrow" id="focusLabel">Focus session</span><div class="focus-time" id="focusTime">25:00</div><p id="focusMessage" style="color:var(--muted)">Stay with one task for 25 minutes.</p><div style="display:flex;gap:8px"><button class="btn btn-primary" id="focusStart"><i data-lucide="play"></i> Start</button><button class="btn btn-secondary" id="focusPause" disabled><i data-lucide="pause"></i> Pause</button><button class="btn btn-secondary" id="focusReset">Reset</button></div></div>`;
    const time = document.getElementById("focusTime");
    const start = document.getElementById("focusStart");
    const pause = document.getElementById("focusPause");
    function tick() {
      remaining -= 1;
      time.textContent = `${Math.floor(remaining / 60)}:${String(remaining % 60).padStart(2, "0")}`;
      if (remaining <= 0) {
        clearInterval(running);
        running = null;
        QurioAPI.completeGame(session.session_id, {
          answers: [],
          elapsed_seconds: Math.floor((Date.now() - gameStartedAt) / 1000)
        }).then(result => finishCard(result, () => renderGame())).catch(showError);
      }
    }
    start.addEventListener("click", async () => {
      if (running) return;
      start.disabled = true;
      try {
        await QurioAPI.startFocusTimer(session.session_id);
        gameStartedAt = Date.now();
        running = setInterval(tick, 1000);
        runTimer = running;
        pause.disabled = false;
      } catch (error) {
        start.disabled = false;
        QurioApp.toast(error.message, "error");
      }
    });
    pause.addEventListener("click", async () => {
      pause.disabled = true;
      try {
        await QurioAPI.pauseFocusTimer(session.session_id);
        clearInterval(running);
        running = null;
        runTimer = null;
        start.disabled = false;
      } catch (error) {
        pause.disabled = false;
        QurioApp.toast(error.message, "error");
      }
    });
    document.getElementById("focusReset").addEventListener("click", async () => {
      try {
        await QurioAPI.resetFocusTimer(session.session_id);
        clearInterval(running);
        running = null;
        runTimer = null;
        remaining = 25 * 60;
        time.textContent = "25:00";
        start.disabled = false;
        pause.disabled = true;
      } catch (error) {
        QurioApp.toast(error.message, "error");
      }
    });
    if (window.lucide) lucide.createIcons();
  }

  async function numberChallenge() {
    const session = await begin("number");
    const answers = [];
    let index = 0;
    function showProblem() {
      const problem = session.problems[index];
      stage.innerHTML = `<div class="game-toolbar"><strong>Problem ${index + 1}/${session.problems.length}</strong></div><div class="number-question">${QurioApp.escapeHtml(problem.question)}</div><div class="field" style="max-width:220px;margin:18px auto"><label for="numberAnswer">Your answer</label><input id="numberAnswer" type="number"></div><div style="text-align:center"><button class="btn btn-primary" id="numberSubmit">Submit</button></div>`;
      const submit = () => {
        const answer = document.getElementById("numberAnswer").value;
        if (answer === "") return;
        answers.push(Number(answer));
        index += 1;
        if (index < session.problems.length) showProblem();
        else complete();
      };
      document.getElementById("numberSubmit").addEventListener("click", submit);
      document.getElementById("numberAnswer").addEventListener("keydown", event => {
        if (event.key === "Enter") submit();
      });
    }
    async function complete() {
      try {
        const result = await QurioAPI.completeGame(session.session_id, { answers, elapsed_seconds: Math.floor((Date.now() - gameStartedAt) / 1000) });
        finishCard(result, () => renderGame());
      } catch (error) { showError(error); }
    }
    showProblem();
  }
});
