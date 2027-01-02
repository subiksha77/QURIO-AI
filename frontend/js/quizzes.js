document.addEventListener("DOMContentLoaded", () => {
  QurioApp.init("quizzes");
  const select = document.getElementById("documentSelect");
  const area = document.getElementById("quizArea");
  let quizId = "";
  let questions = [];
  let submitted = false;
  let quizTopic = "General";
  let quizTimer = null;
  let remainingSeconds = 0;
  loadDocuments();
  QurioAPI.getSettings().then(settings => {
    const language = document.getElementById("quizLanguage");
    if (language && settings.language) language.value = settings.language;
    const level = document.getElementById("quizLearnerLevel");
    if (level && settings.learner_level) level.value = settings.learner_level;
  }).catch(() => {});
  document.getElementById("generateQuiz").addEventListener("click", generateQuiz);

  async function loadDocuments() {
    try {
      const documents = await QurioAPI.listDocuments();
      select.innerHTML = '<option value="">Choose a document</option>' + documents.map(document =>
        `<option value="${QurioApp.escapeHtml(document.id)}">${QurioApp.escapeHtml(document.filename || document.name || "Document")}</option>`
      ).join("");
    } catch (error) {
      QurioApp.toast(error.message, "error");
    }
  }

  async function generateQuiz() {
    if (!select.value) {
      QurioApp.toast("Select a document first", "error");
      return;
    }
    const button = document.getElementById("generateQuiz");
    button.disabled = true;
    area.innerHTML = QurioApp.loading("Generating quiz questions...");
    try {
      const topic = document.getElementById("quizTopic").value.trim() || "General";
      quizTopic = topic;
      const language = document.getElementById("quizLanguage").value;
      const difficulty = document.getElementById("quizDifficulty").value;
      const learnerLevelEl = document.getElementById("quizLearnerLevel");
      const learner_level = learnerLevelEl
        ? learnerLevelEl.value
        : (localStorage.getItem("qurio-learner-level") || "intermediate");
      const result = await QurioAPI.generateQuiz({
        document_id: select.value,
        topic,
        language,
        difficulty,
        learner_level
      });
      quizId = result?.quiz_id || "";
      questions = result?.questions || [];
      if (!quizId || !Array.isArray(questions) || !questions.length || questions.some(question =>
        !question || typeof question !== "object" || !question.id || typeof question.question !== "string" ||
        !Array.isArray(question.options) || question.options.some(option => typeof option !== "string") ||
        ["correct_index", "correct_answer", "answer", "explanation"].some(field => field in question)
      )) {
        throw new Error("The backend did not return a valid quiz.");
      }
      submitted = false;
      renderQuiz();
    } catch (error) {
      area.innerHTML = QurioApp.errorState(error.message);
    } finally {
      button.disabled = false;
    }
  }

  function renderQuiz() {
    if (quizTimer) clearInterval(quizTimer);
    remainingSeconds = Number(document.getElementById("quizDuration")?.value || 0);
    const timerHtml = remainingSeconds
      ? `<div class="card score-card" id="quizTimer" role="timer" aria-live="polite" style="margin-bottom:14px;padding:10px"><strong id="quizTimerValue" style="font-size:24px">${formatTime(remainingSeconds)}</strong></div>`
      : "";
    area.innerHTML = timerHtml + `<div class="card" id="questionNavigator" style="margin-bottom:14px"><div class="card-body" style="display:flex;flex-wrap:wrap;gap:8px">${questions.map((_, index) => `<button class="btn btn-secondary quiz-nav" type="button" data-question-index="${index}" aria-label="Go to question ${index + 1}">${index + 1}</button>`).join("")}</div></div>` + questions.map((question, index) => {
      const type = question.question_type || "multiple_choice";
      const answerControl = type === "short_answer"
        ? `<label class="field"><span>Answer</span><textarea name="question-${index}" maxlength="2000" aria-label="Answer to question ${index + 1}"></textarea></label>`
        : `<div class="grid" style="gap:8px;margin-top:14px">${question.options.map((option, optionIndex) => `<label class="option-label"><input type="radio" name="question-${index}" value="${optionIndex}"><span>${QurioApp.escapeHtml(option)}</span></label>`).join("")}</div>`;
      return `<article class="card question-card"><div class="card-body"><strong>${index + 1}. ${QurioApp.escapeHtml(question.question)}</strong><div style="margin-top:14px">${answerControl}</div><div class="explanation" data-explanation="${index}" hidden></div></div></article>`;
    }).join("") + '<div class="card"><div class="card-body" style="display:flex;justify-content:flex-end;gap:10px"><button class="btn btn-secondary" id="restartQuiz">Restart</button><button class="btn btn-primary" id="submitQuiz">Submit answers</button></div></div>';
    document.getElementById("submitQuiz").addEventListener("click", () => {
      if (!window.confirm("Submit this quiz now?")) return;
      submitQuiz();
    });
    document.getElementById("restartQuiz").addEventListener("click", generateQuiz);
    area.querySelectorAll(".quiz-nav").forEach(button => button.addEventListener("click", () => {
      const index = Number(button.dataset.questionIndex);
      area.querySelectorAll(".question-card")[index]?.scrollIntoView({ behavior: "smooth", block: "start" });
    }));
    area.querySelectorAll("input[type='radio'], textarea").forEach(control => control.addEventListener("change", () => {
      const index = control.name?.startsWith("question-")
        ? Number(control.name.split("-")[1])
        : null;
      if (index !== null) area.querySelector(`[data-question-index="${index}"]`)?.classList.add("btn-primary");
    }));
    if (remainingSeconds) {
      quizTimer = setInterval(() => {
        remainingSeconds -= 1;
        const timerValue = document.getElementById("quizTimerValue");
        if (timerValue) timerValue.textContent = formatTime(Math.max(0, remainingSeconds));
        if (remainingSeconds <= 0) {
          clearInterval(quizTimer);
          QurioApp.toast("Time is up. Submitting your quiz.", "error");
          submitQuiz();
        }
      }, 1000);
    }
  }

  function formatTime(seconds) {
    return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
  }

  async function submitQuiz() {
    if (submitted) return;
    const answers = questions.map((question, index) => {
      if ((question.question_type || "multiple_choice") === "short_answer") {
        const text = area.querySelector(`textarea[name="question-${index}"]`)?.value.trim() || "";
        return {
          question_id: question.id,
          selected_index: null,
          selected_text: text
        };
      }
      const selected = area.querySelector(`input[name="question-${index}"]:checked`);
      return {
        question_id: question.id,
        selected_index: selected ? Number(selected.value) : null,
        selected_text: null
      };
    });
    if (answers.some((answer, index) => {
      return (questions[index].question_type || "multiple_choice") === "short_answer"
        ? !answer.selected_text
        : answer.selected_index === null;
    })) {
      QurioApp.toast("Answer every question before submitting.", "error");
      return;
    }

    const submitButton = document.getElementById("submitQuiz");
    submitButton.disabled = true;
    try {
      const result = await QurioAPI.submitQuiz(quizId, answers);
      const results = result?.results;
      const score = Number(result?.score);
      const total = Number(result?.total_questions);
      const percent = Number(result?.percentage);
      const awardedXp = Number(result?.awarded_xp);
      if (!Array.isArray(results) || results.length !== questions.length ||
          !Number.isFinite(score) || !Number.isFinite(total) || !Number.isFinite(percent) ||
          !Number.isFinite(awardedXp) || awardedXp < 0 ||
          total !== questions.length || score < 0 || score > total || percent < 0 || percent > 100 ||
          results.some((item, index) => !item || item.question_id !== questions[index].id ||
            ((questions[index].question_type || "multiple_choice") !== "short_answer" &&
              (!Number.isInteger(item.correct_index) ||
              item.correct_index < 0 || item.correct_index >= questions[index].options.length ||
              item.selected_index !== answers[index].selected_index)))) {
        throw new Error("The backend returned an invalid quiz result.");
      }

      submitted = true;
      results.forEach((answer, index) => {
        if ((questions[index].question_type || "multiple_choice") === "short_answer") {
          const explanation = area.querySelector(`[data-explanation="${index}"]`);
          explanation.hidden = false;
          explanation.textContent = answer.explanation || (answer.is_correct ? "Correct answer." : "Review the suggested answer.");
          return;
        }
        const labels = area.querySelectorAll(`input[name="question-${index}"]`);
        labels.forEach((radio, optionIndex) => {
          const label = radio.closest(".option-label");
          if (optionIndex === answer.correct_index) label.classList.add("correct");
          else if (radio.checked) label.classList.add("incorrect");
          radio.disabled = true;
        });
        const explanation = area.querySelector(`[data-explanation="${index}"]`);
        explanation.hidden = false;
        explanation.textContent = answer.explanation || (answer.selected_index === answer.correct_index ? "Correct answer." : "Review the correct answer.");
      });
      area.insertAdjacentHTML("afterbegin", `<article class="card score-card"><span class="eyebrow">Your score</span><strong>${percent}%</strong><p style="color:var(--muted)">${score} of ${total} answers correct</p><small style="color:var(--muted)">${awardedXp} account XP awarded</small><div style="margin-top:14px;display:flex;justify-content:center;gap:8px"><button class="btn btn-secondary" id="recordPreAssessment">Record pre-learning</button><button class="btn btn-secondary" id="recordPostAssessment">Record post-learning</button></div></article>`);
      const recordAssessment = stage => async () => {
        try {
          await QurioAPI.recordComprehensionAssessment({
            quiz_id: quizId,
            document_id: select.value || null,
            topic: quizTopic,
            stage
          });
          QurioApp.toast(`${stage === "pre" ? "Pre-learning" : "Post-learning"} assessment recorded`, "success");
        } catch (error) {
          QurioApp.toast(error.message, "error");
        }
      };
      document.getElementById("recordPreAssessment").addEventListener("click", recordAssessment("pre"));
      document.getElementById("recordPostAssessment").addEventListener("click", recordAssessment("post"));
      await QurioApp.refreshProgress();
    } catch (error) {
      QurioApp.toast(error.message, "error");
    } finally {
      if (!submitted && document.getElementById("submitQuiz")) submitButton.disabled = false;
    }
  }
});
