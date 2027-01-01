document.addEventListener("DOMContentLoaded", () => {
  QurioApp.init("exams");
  const list = document.getElementById("examList");
  const details = document.getElementById("examDetails");
  const modal = document.getElementById("examModal");
  let exams = [];
  let activeId = null;
  async function load() {
    try { exams = (await QurioAPI.listExams()).exams || []; render(); }
    catch (error) { list.innerHTML = QurioApp.errorState(error.message); }
  }
  function render() {
    if (!exams.length) { list.innerHTML = QurioApp.empty("calendar-clock","No exam plans","Create an exam plan to begin preparation."); details.innerHTML = ""; return; }
    if (!activeId) activeId = exams[0].id;
    list.innerHTML = exams.map(exam => `<button class="exam-card${exam.id === activeId ? " active" : ""}" data-exam-id="${exam.id}"><strong>${QurioApp.escapeHtml(exam.title)}</strong><div style="margin-top:8px;color:var(--muted);font-size:12px">${exam.readiness}% ready${exam.exam_date ? " · " + QurioApp.escapeHtml(exam.exam_date) : ""}</div></button>`).join("");
    list.querySelectorAll("[data-exam-id]").forEach(button => button.addEventListener("click", () => { activeId = button.dataset.examId; render(); }));
    const exam = exams.find(item => item.id === activeId);
    document.getElementById("examTitle").textContent = exam.title;
    document.getElementById("examStatus").textContent = `${exam.readiness}% ready`;
    details.innerHTML = `<div class="readiness-ring" style="background:conic-gradient(var(--success) ${exam.readiness}%,var(--surface-3) ${exam.readiness}%)" id="readinessRing"><strong>${exam.readiness}%</strong></div>` +
      (exam.chapters || []).map((chapter,index) => `<div class="chapter-row"><span class="milestone-index">${chapter.completed ? QurioApp.icon("check") : index+1}</span><div><strong>${QurioApp.escapeHtml(chapter.title)}</strong><small style="display:block;color:var(--muted)">Practice score: ${chapter.practice_score}%</small></div><input type="number" min="0" max="100" value="${chapter.practice_score}" aria-label="Practice score for ${QurioApp.escapeHtml(chapter.title)}"><button class="btn ${chapter.completed ? "btn-secondary" : "btn-primary"} chapter-toggle" data-chapter-id="${chapter.id}">${chapter.completed ? "Undo" : "Complete"}</button></div>`).join("");
    if (window.lucide) lucide.createIcons();
    details.querySelectorAll(".chapter-row").forEach(row => {
      row.querySelector(".chapter-toggle").addEventListener("click", async event => {
        const chapterId = event.currentTarget.dataset.chapterId;
        const chapter = exam.chapters.find(item => item.id === chapterId);
        const score = Number(row.querySelector("input").value || 0);
        try { await QurioAPI.updateExamChapter(exam.id, chapterId, {completed:!chapter.completed,practice_score:score}); await load(); activeId=exam.id; }
        catch(error){QurioApp.toast(error.message,"error")}
      });
    });
  }
  async function openModal(){try{const docs=await QurioAPI.listDocuments();document.getElementById("examDocument").innerHTML='<option value="">No document</option>'+docs.map(doc=>`<option value="${doc.id}">${QurioApp.escapeHtml(doc.filename)}</option>`).join("")}catch(error){QurioApp.toast(error.message,"error")}modal.hidden=false}
  document.getElementById("createExamButton").addEventListener("click",openModal);
  document.getElementById("closeExamModal").addEventListener("click",()=>modal.hidden=true);
  document.getElementById("cancelExam").addEventListener("click",()=>modal.hidden=true);
  document.getElementById("examForm").addEventListener("submit",async event=>{event.preventDefault();try{const result=await QurioAPI.createExam({title:document.getElementById("examName").value.trim(),subject:document.getElementById("examSubject").value.trim(),exam_date:document.getElementById("examDate").value||null,document_id:document.getElementById("examDocument").value||null});modal.hidden=true;event.target.reset();activeId=result.exam.id;await load();QurioApp.toast("Exam plan created","success")}catch(error){QurioApp.toast(error.message,"error")}});
  load();
});
