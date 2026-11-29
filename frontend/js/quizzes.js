document.addEventListener("DOMContentLoaded", () => {
  QurioApp.init("quizzes");
  const select = document.getElementById("documentSelect"), area = document.getElementById("quizArea");
  let questions = [], submitted = false;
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

  function submitQuiz() {
    if (submitted) return;
    let score = 0;
    questions.forEach((question, index) => {
      const chosen = area.querySelector(`input[name="question-${index}"]:checked`);
      if (!chosen) return;
      const options = question.options || question.answers || [];
      const correctIndex = question.correct_index ?? question.correctAnswerIndex;
      const correctText = question.correct_answer || question.answer;
      let isCorrect = false;
      if (Number.isInteger(correctIndex)) isCorrect = Number(chosen.value) === correctIndex;
      else if (correctText != null) {
        const chosenOption = options[Number(chosen.value)];
        isCorrect = chosenOption === correctText || chosenOption?.text === correctText;
      }
      if (isCorrect) score++;
      const labels = area.querySelectorAll(`input[name="question-${index}"]`);
      labels.forEach((radio, optionIndex) => {
        const label = radio.closest(".option-label");
        let correct = Number.isInteger(correctIndex) ? optionIndex === correctIndex : (options[optionIndex] === correctText || options[optionIndex]?.text === correctText);
        if (correct) label.classList.add("correct");
        else if (radio.checked) label.classList.add("incorrect");
        radio.disabled = true;
      });
      const explanation = area.querySelector(`[data-explanation="${index}"]`);
      explanation.hidden = false;
      explanation.textContent = question.explanation ? `Explanation: ${question.explanation}` : (isCorrect ? "Correct answer." : "Review the selected and correct answer.");
    });
    submitted = true;
    const percent = questions.length ? Math.round(score / questions.length * 100) : 0;
    area.insertAdjacentHTML("afterbegin", `<article class="card score-card"><span class="eyebrow">Your score</span><strong>${percent}%</strong><p style="color:var(--muted)">${score} of ${questions.length} answers correct</p></article>`);
    if (percent === 100) QurioApp.saveLocalProgress({ quizPerfect: true });
    if (score > 0) QurioApp.addXp(score * 5);
  }
});
