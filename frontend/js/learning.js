document.addEventListener("DOMContentLoaded", () => {
  QurioApp.init("learning");
  const list = document.getElementById("pathList");
  const details = document.getElementById("pathDetails");
  const modal = document.getElementById("pathModal");
  let paths = [];
  let activePathId = null;

  async function load() {
    list.innerHTML = QurioApp.loading("Loading paths...");
    try {
      const result = await QurioAPI.listLearningPaths();
      paths = result.paths || [];
      renderList();
    } catch (error) {
      list.innerHTML = QurioApp.errorState(error.message);
    }
  }

  function renderList() {
    if (!paths.length) {
      list.innerHTML = QurioApp.empty("route", "No learning paths yet", "Create one to turn a goal into small milestones.");
      details.innerHTML = "";
      return;
    }
    if (!activePathId) activePathId = paths[0].id;
    list.innerHTML = paths.map(path => `<button class="path-card${path.id === activePathId ? " active" : ""}" data-path-id="${QurioApp.escapeHtml(path.id)}"><strong>${QurioApp.escapeHtml(path.title)}</strong><div class="path-progress"><span style="width:${Number(path.progress || 0)}%"></span></div><small style="color:var(--muted)">${path.progress || 0}% complete · ${QurioApp.escapeHtml(path.subject)}</small></button>`).join("");
    list.querySelectorAll("[data-path-id]").forEach(button => button.addEventListener("click", () => {
      activePathId = button.dataset.pathId;
      renderList();
    }));
    renderDetails();
  }

  function renderDetails() {
    const path = paths.find(item => item.id === activePathId);
    if (!path) return;
    document.getElementById("pathTitle").textContent = path.title;
    document.getElementById("pathProgressLabel").textContent = `${path.progress || 0}%`;
    details.innerHTML = `<p style="color:var(--muted);margin-top:0">${QurioApp.escapeHtml(path.goal || "Follow the milestones to complete this learning journey.")}</p><div class="path-progress"><span style="width:${path.progress || 0}%"></span></div>` +
      (path.milestones || []).map((milestone, index) => `<div class="milestone${milestone.completed ? " completed" : ""}"><span class="milestone-index">${milestone.completed ? QurioApp.icon("check") : index + 1}</span><div><strong>${QurioApp.escapeHtml(milestone.title)}</strong><p style="margin:5px 0 0;color:var(--muted);font-size:13px">${QurioApp.escapeHtml(milestone.description)}</p><small style="color:var(--muted)">${milestone.estimated_minutes} minutes</small></div><button class="btn ${milestone.completed ? "btn-secondary" : "btn-primary"} milestone-toggle" data-milestone-id="${QurioApp.escapeHtml(milestone.id)}">${milestone.completed ? "Undo" : "Complete"}</button></div>`).join("");
    if (window.lucide) lucide.createIcons();
    details.querySelectorAll(".milestone-toggle").forEach(button => button.addEventListener("click", async () => {
      const milestone = path.milestones.find(item => item.id === button.dataset.milestoneId);
      if (!milestone) return;
      try {
        await QurioAPI.updateLearningMilestone(path.id, milestone.id, !milestone.completed);
        QurioApp.toast(milestone.completed ? "Milestone reopened" : "Milestone completed", "success");
        await load();
        activePathId = path.id;
        renderList();
        await QurioApp.refreshProgress();
      } catch (error) { QurioApp.toast(error.message, "error"); }
    }));
  }

  async function openModal() {
    const documentSelect = document.getElementById("pathDocument");
    try {
      const settings = await QurioAPI.getSettings();
      document.getElementById("pathSubject").value = settings.primary_subject || "General";
      const documents = await QurioAPI.listDocuments();
      documentSelect.innerHTML = '<option value="">No document</option>' + documents.map(document => `<option value="${QurioApp.escapeHtml(document.id)}">${QurioApp.escapeHtml(document.filename)}</option>`).join("");
    } catch (error) { QurioApp.toast(error.message, "error"); }
    modal.hidden = false;
  }

  document.getElementById("createPathButton").addEventListener("click", openModal);
  document.getElementById("closePathModal").addEventListener("click", () => modal.hidden = true);
  document.getElementById("cancelPath").addEventListener("click", () => modal.hidden = true);
  document.getElementById("pathForm").onsubmit = async event => {
    event.preventDefault();
    const submit = event.target.querySelector("button[type='submit']");
    submit.disabled = true;
    try {
      const result = await QurioAPI.createLearningPath({
        title: document.getElementById("pathName").value.trim(),
        subject: document.getElementById("pathSubject").value.trim(),
        goal: document.getElementById("pathGoal").value.trim(),
        document_id: document.getElementById("pathDocument").value || null
      });
      modal.hidden = true;
      event.target.reset();
      activePathId = result.path.id;
      QurioApp.toast("Learning path created", "success");
      await load();
    } catch (error) { QurioApp.toast(error.message, "error"); }
    finally { submit.disabled = false; }
  };
  load();
});
