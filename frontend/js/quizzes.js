document.addEventListener("DOMContentLoaded", () => {
  QurioApp.init("quizzes");
  const select = document.getElementById("documentSelect"), area = document.getElementById("quizArea");
  let quizId = null, questions = [], submitted = false;
  loadDocuments();
  document.getElementById("generateQuiz").addEventListener("click", generateQuiz);

  async function loadDocuments() {
    try { const docs = await QurioAPI.listDocuments(); select.innerHTML = '<option value="">Choose a document</option>' + docs.map(d => `<option value="${QurioApp.escapeHtml(d.id)}">${QurioApp.escapeHtml(d.filename || d.name || "Document")}</option>`).join(""); }
    catch (error) { QurioApp.toast(error.message, "error"); }
  }

  async function generateQuiz() {
    if (!select.value) { QurioApp.toast("Select a document first", "error"); return; }
    const button = document.getElementById("generateQuiz"); button.disabled = true;
    area.innerHTML = QurioApp.loading("Generating quiz questions...");
    try {
      const result = await QurioAPI.generateQuiz({ document_id: select.value });
      quizId = result?.quiz_id;
      questions = result?.questions;
      if (!quizId || !Array.isArray(questions) || !questions.length || questions.some(question =>
        !question || typeof question !== "object" || !question.id || typeof question.question !== "string" ||
        !Array.isArray(question.options) || question.options.some(option => typeof option !== "string") ||
        ["correct_index", "correct_answer", "answer", "explanation"].some(field => field in question)
      )) {
        throw new Error("The backend did not return a valid quiz.");
      }
      submitted = false; renderQuiz();
    } catch (error) { area.innerHTML = QurioApp.errorState(error.message); }
    finally { button.disabled = false; }
  }

  function renderQuiz() {
    area.innerHTML = questions.map((question, index) => {
      const options = question.options || question.answers || [];
      return `<article class="card question-card"><div class="card-body"><strong>${index + 1}. ${QurioApp.escapeHtml(question.question || question.prompt || "")}</strong><div class="grid" style="gap:8px;margin-top:14px">${options.map((option, optionIndex) => `<label class="option-label"><input type="radio" name="question-${index}" value="${optionIndex}"><span>${QurioApp.escapeHtml(typeof option === "string" ? option : option.text || "")}</span></label>`).join("")}</div><div class="explanation" data-explanation="${index}" hidden></div></div></article>`;
    }).join("") + `<div class="card"><div class="card-body" style="display:flex;justify-content:flex-end;gap:10px"><button class="btn btn-secondary" id="restartQuiz">Restart</button><button class="btn btn-primary" id="submitQuiz">Submit answers</button></div></div>`;
    document.getElementById("submitQuiz").addEventListener("click", submitQuiz);
    document.getElementById("restartQuiz").addEventListener("click", generateQuiz);
  }

  async function submitQuiz() {
    if (submitted) return;
    const answers = questions.map((question, index) => {
      const chosen = area.querySelector(`input[name="question-${index}"]:checked`);
      return { question_id: question.id, selected_index: chosen ? Number(chosen.value) : null };
    });
    const submitButton = document.getElementById("submitQuiz");
    submitButton.disabled = true;
    submitted = true;
    try {
      const result = await QurioAPI.submitQuiz(quizId, answers);
      const results = result?.results;
      const score = Number(result?.score);
      const total = Number(result?.total_questions);
      const percent = Number(result?.percentage);
      if (!Array.isArray(results) || results.length !== questions.length ||
          !Number.isFinite(score) || !Number.isFinite(total) || !Number.isFinite(percent) ||
          total !== questions.length || score < 0 || score > total || percent < 0 || percent > 100) {
        throw new Error("The backend returned an invalid quiz result.");
      }
      const resultsByQuestion = new Map(results.map(item => [String(item.question_id), item]));
      if (resultsByQuestion.size !== questions.length || questions.some(question => {
        const answerResult = resultsByQuestion.get(String(question.id));
        return !answerResult || typeof answerResult.is_correct !== "boolean" ||
          !Number.isInteger(answerResult.correct_index) ||
          answerResult.correct_index < 0 || answerResult.correct_index >= question.options.length;
      })) {
        throw new Error("The backend returned an incomplete quiz result.");
      }
      questions.forEach((question, index) => {
        const answerResult = resultsByQuestion.get(String(question.id));
        const correctIndex = answerResult.correct_index;
        const labels = area.querySelectorAll(`input[name="question-${index}"]`);
        labels.forEach((radio, optionIndex) => {
          const label = radio.closest(".option-label");
          if (optionIndex === correctIndex) label.classList.add("correct");
          else if (radio.checked) label.classList.add("incorrect");
          radio.disabled = true;
        });
        const explanation = area.querySelector(`[data-explanation="${index}"]`);
        explanation.hidden = false;
        explanation.textContent = answerResult.explanation || (answerResult.is_correct ? "Correct answer." : "Review the selected and correct answer.");
      });
      const awardedXp = Number(result.awarded_xp) || 0;
      area.insertAdjacentHTML("afterbegin", `<article class="card score-card"><span class="eyebrow">Your score</span><strong>${percent}%</strong><p style="color:var(--muted)">${score} of ${total} answers correct</p><small style="color:var(--muted)">${awardedXp} account XP awarded</small></article>`);
      await QurioApp.refreshProgress();
    } catch (error) {
      submitted = false;
      submitButton.disabled = false;
      QurioApp.toast(error.message, "error");
      return;
    }
  }
});
