document.addEventListener("DOMContentLoaded", () => {
  QurioApp.init("quizzes");
  const select = document.getElementById("documentSelect"), area = document.getElementById("quizArea");
  let questions = [], quizId = "", submitted = false;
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
      questions = result?.questions || result?.quiz || [];
      quizId = result?.quiz_id || "";
      if (!quizId) throw new Error("The backend did not return a quiz session.");
      if (!Array.isArray(questions) || !questions.length) throw new Error("The backend did not return quiz questions.");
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
    document.getElementById("restartQuiz").addEventListener("click", () => { submitted = false; renderQuiz(); });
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
      const result = await QurioAPI.submitQuiz(quizId, { answers });
      submitted = true;
      QurioApp.refreshProgress().catch(error => QurioApp.toast(error.message, "error"));
      const score = result.score;
      result.results.forEach((answer, index) => {
      const labels = area.querySelectorAll(`input[name="question-${index}"]`);
      labels.forEach((radio, optionIndex) => {
        const label = radio.closest(".option-label");
        if (optionIndex === answer.correct_index) label.classList.add("correct");
        else if (radio.checked) label.classList.add("incorrect");
        radio.disabled = true;
      });
      const explanation = area.querySelector(`[data-explanation="${index}"]`);
      explanation.hidden = false;
      explanation.textContent = `Explanation: ${answer.explanation}`;
    });
      area.insertAdjacentHTML("afterbegin", `<article class="card score-card"><span class="eyebrow">Your score</span><strong>${result.percent}%</strong><p style="color:var(--muted)">${score} of ${result.total} answers correct</p></article>`);
    } catch (error) {
      QurioApp.toast(error.message, "error");
    } finally {
      if (!submitted && document.getElementById("submitQuiz")) submitButton.disabled = false;
    }
  }
});
