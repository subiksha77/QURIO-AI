document.addEventListener("DOMContentLoaded", () => {
  QurioApp.init("games");
  const stage = document.getElementById("gameStage");
  let currentGame = "memory";
  let timers = [];

  document.querySelectorAll(".game-tab").forEach(tab => tab.addEventListener("click", () => {
    timers.forEach(timer => {
      clearInterval(timer);
      clearTimeout(timer);
    });
    timers = [];
    document.querySelectorAll(".game-tab").forEach(item => item.classList.remove("active"));
    tab.classList.add("active");
    currentGame = tab.dataset.game;
    renderGame();
  }));
  renderGame();

  function startGameSession(gameType) {
    return QurioAPI.createGameSession(gameType).catch(error => {
      QurioApp.toast(`Could not start score tracking: ${error.message}`, "error");
      return null;
    });
  }

  async function submitGameResult(sessionPromise, score, details) {
    const session = await sessionPromise;
    if (!session) return;
    try {
      const result = await QurioAPI.submitGameSession(session.id, {
        score,
        details,
        idempotency_key: window.crypto?.randomUUID
          ? window.crypto.randomUUID()
          : `${Date.now()}-${Math.random().toString(36).slice(2)}`
      });
      if (result.awarded_xp) QurioApp.toast(`Game result saved · +${result.awarded_xp} XP`, "success");
      else QurioApp.toast("Game result saved", "success");
      await QurioApp.refreshProgress();
    } catch (error) {
      QurioApp.toast(`Could not save game result: ${error.message}`, "error");
    }
  }

  function renderGame() {
    if (currentGame === "memory") memoryGame();
    if (currentGame === "quick") quickQuiz();
    if (currentGame === "scramble") wordScramble();
    if (currentGame === "focus") focusSprint();
    if (currentGame === "number") numberChallenge();
  }

  function memoryGame() {
    const sessionPromise = startGameSession("memory");
    const symbols = ["A", "B", "C", "D", "E", "F", "G", "H"];
    const cards = [...symbols, ...symbols].sort(() => Math.random() - 0.5);
    let open = [], moves = 0, matched = 0, seconds = 0;
    stage.innerHTML = `<div class="game-toolbar"><div><strong>Moves:</strong> <span id="memoryMoves">0</span> · <strong>Time:</strong> <span id="memoryTime">0:00</span></div><button class="btn btn-secondary" id="memoryReset">Restart</button></div><div class="memory-grid">${cards.map((value, index) => `<button class="memory-card" data-index="${index}" data-value="${value}">${value}</button>`).join("")}</div>`;
    const timer = setInterval(() => {
      seconds++;
      document.getElementById("memoryTime").textContent = `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
    }, 1000);
    timers.push(timer);
    stage.querySelectorAll(".memory-card").forEach(card => card.addEventListener("click", () => {
      if (card.classList.contains("flipped") || card.classList.contains("matched") || open.length === 2) return;
      card.classList.add("flipped");
      open.push(card);
      if (open.length !== 2) return;
      moves++;
      document.getElementById("memoryMoves").textContent = moves;
      if (open[0].dataset.value === open[1].dataset.value) {
        open.forEach(item => item.classList.add("matched"));
        open = [];
        matched += 2;
        if (matched === cards.length) {
          clearInterval(timer);
          void submitGameResult(sessionPromise, 1, { moves, seconds });
          QurioApp.toast("Memory match completed", "success");
        }
      } else {
        const unmatched = open;
        const timeout = setTimeout(() => {
          unmatched.forEach(item => item.classList.remove("flipped"));
          open = [];
        }, 650);
        timers.push(timeout);
      }
    }));
    document.getElementById("memoryReset").addEventListener("click", () => {
      timers.forEach(timer => {
        clearInterval(timer);
        clearTimeout(timer);
      });
      timers = [];
      memoryGame();
    });
  }

  function quickQuiz() {
    const questions = [
      { q: "Which organelle is called the powerhouse of the cell?", o: ["Nucleus", "Mitochondria", "Ribosome", "Vacuole"], a: 1 },
      { q: "What is the chemical symbol for gold?", o: ["Go", "Gd", "Au", "Ag"], a: 2 },
      { q: "The square root of 144 is...", o: ["10", "11", "12", "14"], a: 2 },
      { q: "Which continent has the most countries?", o: ["Asia", "Europe", "Africa", "South America"], a: 2 }
    ];
    const sessionPromise = startGameSession("quick");
    let index = 0, score = 0, seconds = 20;
    const show = () => {
      const item = questions[index];
      stage.innerHTML = `<div class="game-toolbar"><strong>Question ${index + 1}/${questions.length}</strong><strong id="quickTime">${seconds}s</strong></div><h2>${item.q}</h2><div class="quiz-options">${item.o.map((option, optionIndex) => `<button class="btn btn-secondary game-answer" data-answer="${optionIndex}">${option}</button>`).join("")}</div>`;
      stage.querySelectorAll("[data-answer]").forEach(button => button.addEventListener("click", () => answer(Number(button.dataset.answer))));
    };
    let timer;
    const startTimer = () => {
      timer = setInterval(() => {
        seconds--;
        const element = document.getElementById("quickTime");
        if (element) element.textContent = `${seconds}s`;
        if (seconds <= 0) answer(-1);
      }, 1000);
      timers.push(timer);
    };
    function answer(choice) {
      clearInterval(timer);
      const item = questions[index];
      stage.querySelectorAll("[data-answer]").forEach(button => {
        const answerIndex = Number(button.dataset.answer);
        if (answerIndex === item.a) button.classList.add("correct");
        if (answerIndex === choice && answerIndex !== item.a) button.classList.add("wrong");
        button.disabled = true;
      });
      if (choice === item.a) score++;
      const timeout = setTimeout(() => {
        index++;
        if (index < questions.length) {
          seconds = 20;
          show();
          startTimer();
          return;
        }
        stage.innerHTML = `<div class="empty-state"><span class="empty-icon">${QurioApp.icon("trophy")}</span><h3>Quiz complete</h3><p>You scored ${score} / ${questions.length}</p><button class="btn btn-primary" id="quickAgain">Play again</button></div>`;
        void submitGameResult(sessionPromise, score, { total_questions: questions.length });
        document.getElementById("quickAgain").addEventListener("click", quickQuiz);
      }, 700);
      timers.push(timeout);
    }
    show();
    startTimer();
  }

  function wordScramble() {
    const words = [
      ["photosynthesis", "The process plants use to convert light into energy"],
      ["mitochondria", "A cell's energy-producing organelle"],
      ["gravity", "A force that pulls objects together"],
      ["hypothesis", "A testable scientific prediction"]
    ];
    let order = 0, score = 0, streak = 0, roundAttempts = 0, roundCorrect = 0;
    let sessionPromise = startGameSession("scramble");
    function scramble(word) {
      const letters = word.split("");
      do { letters.sort(() => Math.random() - 0.5); } while (letters.join("") === word);
      return letters.join("");
    }
    function show() {
      const [word, hint] = words[order % words.length];
      stage.innerHTML = `<div class="game-toolbar"><strong>Score: ${score}</strong><strong>Streak: ${streak}</strong></div><div class="scramble-word">${scramble(word)}</div><div class="field" style="max-width:420px;margin:20px auto"><label for="scrambleInput">Unscramble the word</label><input id="scrambleInput" autocomplete="off"><small style="color:var(--muted)">Hint: ${hint}</small></div><div style="display:flex;justify-content:center;gap:8px"><button class="btn btn-secondary" id="scrambleHint">New scramble</button><button class="btn btn-primary" id="scrambleSubmit">Submit</button></div>`;
      document.getElementById("scrambleSubmit").addEventListener("click", submit);
      document.getElementById("scrambleHint").addEventListener("click", show);
      document.getElementById("scrambleInput").addEventListener("keydown", event => {
        if (event.key === "Enter") submit();
      });
    }
    function submit() {
      const [word] = words[order % words.length];
      const guess = document.getElementById("scrambleInput").value.trim().toLowerCase();
      if (!guess) return;
      roundAttempts++;
      if (guess === word) {
        score += 10;
        streak++;
        roundCorrect++;
        order++;
        QurioApp.toast("Correct word", "success");
      } else {
        streak = 0;
        QurioApp.toast("Try again", "error");
      }
      if (roundAttempts === 3) {
        void submitGameResult(sessionPromise, roundCorrect, { attempts: roundAttempts });
        roundAttempts = 0;
        roundCorrect = 0;
        sessionPromise = startGameSession("scramble");
      }
      show();
    }
    show();
  }

  function focusSprint() {
    let remaining = 25 * 60, run = null, isFocus = true, sessionSubmitted = false;
    let sessionPromise = startGameSession("focus");
    stage.innerHTML = `<div class="empty-state" style="min-height:380px"><span class="eyebrow" id="focusLabel">Focus session</span><div class="focus-time" id="focusTime">25:00</div><p id="focusMessage" style="color:var(--muted)">Stay with one task for 25 minutes.</p><div style="display:flex;gap:8px"><button class="btn btn-primary" id="focusStart"><i data-lucide="play"></i> Start</button><button class="btn btn-secondary" id="focusPause" disabled><i data-lucide="pause"></i> Pause</button><button class="btn btn-secondary" id="focusReset"><i data-lucide="rotate-ccw"></i> Reset</button></div></div>`;
    const time = document.getElementById("focusTime");
    const start = document.getElementById("focusStart");
    const pause = document.getElementById("focusPause");
    function tick() {
      remaining--;
      time.textContent = `${Math.floor(remaining / 60)}:${String(remaining % 60).padStart(2, "0")}`;
      if (remaining > 0) return;
      clearInterval(run);
      run = null;
      if (isFocus) {
        isFocus = false;
        remaining = 5 * 60;
        document.getElementById("focusLabel").textContent = "Break session";
        document.getElementById("focusMessage").textContent = "Rest for five minutes.";
        void submitGameResult(sessionPromise, 25, { duration_minutes: 25 });
        sessionSubmitted = true;
        QurioApp.toast("Focus session complete", "success");
      } else {
        isFocus = true;
        remaining = 25 * 60;
        sessionPromise = startGameSession("focus");
        sessionSubmitted = false;
        document.getElementById("focusLabel").textContent = "Focus session";
        document.getElementById("focusMessage").textContent = "Stay with one task for 25 minutes.";
      }
      time.textContent = `${Math.floor(remaining / 60)}:${String(remaining % 60).padStart(2, "0")}`;
      start.disabled = false;
      pause.disabled = true;
    }
    start.addEventListener("click", () => {
      if (run) return;
      run = setInterval(tick, 1000);
      timers.push(run);
      start.disabled = true;
      pause.disabled = false;
    });
    pause.addEventListener("click", () => {
      clearInterval(run);
      run = null;
      start.disabled = false;
      pause.disabled = true;
    });
    document.getElementById("focusReset").addEventListener("click", () => {
      clearInterval(run);
      run = null;
      isFocus = true;
      remaining = 25 * 60;
      if (sessionSubmitted) {
        sessionPromise = startGameSession("focus");
        sessionSubmitted = false;
      }
      time.textContent = "25:00";
      start.disabled = false;
      pause.disabled = true;
      document.getElementById("focusLabel").textContent = "Focus session";
      document.getElementById("focusMessage").textContent = "Stay with one task for 25 minutes.";
    });
    if (window.lucide) lucide.createIcons();
  }

  function numberChallenge() {
    let score = 0, remaining = 30, level = "medium";
    const sessionPromise = startGameSession("number");
    stage.innerHTML = `<div class="game-toolbar"><strong>Score: <span id="numberScore">0</span></strong><select id="numberLevel" class="search-input" style="max-width:150px"><option value="easy">Easy</option><option value="medium" selected>Medium</option><option value="hard">Hard</option></select><strong id="numberTime">30s</strong></div><div id="numberQuestionArea"></div>`;
    const levelSelect = document.getElementById("numberLevel");
    levelSelect.addEventListener("change", () => { level = levelSelect.value; });
    function next() {
      const max = level === "easy" ? 10 : level === "medium" ? 25 : 100;
      const a = Math.ceil(Math.random() * max), b = Math.ceil(Math.random() * max);
      const operation = ["+", "-", "×"][Math.floor(Math.random() * 3)];
      const answer = operation === "+" ? a + b : operation === "-" ? a - b : a * b;
      stage.querySelector("#numberQuestionArea").innerHTML = `<div class="number-question">${a} ${operation} ${b}</div><div class="field" style="max-width:220px;margin:18px auto"><label for="numberAnswer">Your answer</label><input id="numberAnswer" type="number"></div><div style="text-align:center"><button class="btn btn-primary" id="numberSubmit">Submit</button></div>`;
      document.getElementById("numberSubmit").addEventListener("click", () => check(answer));
      document.getElementById("numberAnswer").addEventListener("keydown", event => {
        if (event.key === "Enter") check(answer);
      });
    }
    function check(answer) {
      const input = document.getElementById("numberAnswer");
      if (!input.value.trim()) return;
      document.getElementById("numberSubmit").disabled = true;
      if (Number(input.value) === answer) {
        score++;
        document.getElementById("numberScore").textContent = score;
        QurioApp.toast("Correct", "success");
      } else {
        QurioApp.toast(`The answer was ${answer}`, "error");
      }
      next();
    }
    const timer = setInterval(() => {
      remaining--;
      document.getElementById("numberTime").textContent = `${remaining}s`;
      if (remaining > 0) return;
      clearInterval(timer);
      stage.innerHTML = `<div class="empty-state"><span class="empty-icon">${QurioApp.icon("timer")}</span><h3>Time complete</h3><p>You solved ${score} problems.</p><button class="btn btn-primary" id="numberAgain">Play again</button></div>`;
      void submitGameResult(sessionPromise, score, { duration_seconds: 30, difficulty: level });
      document.getElementById("numberAgain").addEventListener("click", numberChallenge);
    }, 1000);
    timers.push(timer);
    next();
  }
});
