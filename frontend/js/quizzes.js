document.addEventListener("DOMContentLoaded", () => {
  QurioApp.init("quizzes");
  const select = document.getElementById("documentSelect");
  const area = document.getElementById("quizArea");
  let quizId = "";
  let questions = [];
  let submitted = false;
  loadDocuments();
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
      const result = await QurioAPI.generateQuiz({ document_id: select.value });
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
    area.innerHTML = questions.map((question, index) =>
      `<article class="card question-card"><div class="card-body"><strong>${index + 1}. ${QurioApp.escapeHtml(question.question)}</strong><div class="grid" style="gap:8px;margin-top:14px">${question.options.map((option, optionIndex) => `<label class="option-label"><input type="radio" name="question-${index}" value="${optionIndex}"><span>${QurioApp.escapeHtml(option)}</span></label>`).join("")}</div><div class="explanation" data-explanation="${index}" hidden></div></div></article>`
    ).join("") + '<div class="card"><div class="card-body" style="display:flex;justify-content:flex-end;gap:10px"><button class="btn btn-secondary" id="restartQuiz">Restart</button><button class="btn btn-primary" id="submitQuiz">Submit answers</button></div></div>';
    document.getElementById("submitQuiz").addEventListener("click", submitQuiz);
    document.getElementById("restartQuiz").addEventListener("click", generateQuiz);
  }

  async function submitQuiz() {
    if (submitted) return;
    const answers = questions.map((_, index) => {
      const selected = area.querySelector(`input[name="question-${index}"]:checked`);
      return selected ? Number(selected.value) : -1;
    });
    if (answers.includes(-1)) {
      QurioApp.toast("Answer every question before submitting.", "error");
      return;
    }

    const submitButton = document.getElementById("submitQuiz");
    submitButton.disabled = true;
    try {
      const result = await QurioAPI.submitQuiz(quizId, answers);
      const results = result?.results;
      const score = Number(result?.score);
      const total = Number(result?.total);
      const percent = Number(result?.percent);
      if (!Array.isArray(results) || results.length !== questions.length ||
          !Number.isFinite(score) || !Number.isFinite(total) || !Number.isFinite(percent) ||
          total !== questions.length || score < 0 || score > total || percent < 0 || percent > 100 ||
          results.some((item, index) => !item || !Number.isInteger(item.correct_index) ||
            item.correct_index < 0 || item.correct_index >= questions[index].options.length ||
            item.selected_index !== answers[index])) {
        throw new Error("The backend returned an invalid quiz result.");
      }

      submitted = true;
      results.forEach((answer, index) => {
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
      area.insertAdjacentHTML("afterbegin", `<article class="card score-card"><span class="eyebrow">Your score</span><strong>${percent}%</strong><p style="color:var(--muted)">${score} of ${total} answers correct</p><small style="color:var(--muted)">${score * 5} account XP awarded</small></article>`);
      await QurioApp.refreshProgress();
    } catch (error) {
      QurioApp.toast(error.message, "error");
    } finally {
      if (!submitted && document.getElementById("submitQuiz")) submitButton.disabled = false;
    }
  }
});
