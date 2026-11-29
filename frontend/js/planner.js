document.addEventListener("DOMContentLoaded", () => {
  QurioApp.init("planner");
  const modal = document.getElementById("taskModal"), form = document.getElementById("taskForm"), list = document.getElementById("taskList");
  let tasks = [];
  loadTasks();
  document.getElementById("addTask").addEventListener("click", () => openModal());
  document.getElementById("closeTaskModal").addEventListener("click", closeModal);
  document.getElementById("cancelTask").addEventListener("click", closeModal);
  document.getElementById("taskFilter").addEventListener("change", render);
  form.addEventListener("submit", saveTask);

  async function loadTasks() {
    list.innerHTML = QurioApp.loading("Loading study tasks...");
    try { tasks = await QurioAPI.listTasks(); render(); }
    catch (error) { list.innerHTML = QurioApp.errorState(error.message); document.getElementById("plannerProgress").textContent = "Progress unavailable"; }
  }
  function openModal(task = null) {
    document.getElementById("taskModalTitle").textContent = task ? "Edit study task" : "Add study task";
    document.getElementById("taskId").value = task?.id || "";
    document.getElementById("taskTitle").value = task?.title || task?.name || "";
    document.getElementById("taskDescription").value = task?.description || "";
    document.getElementById("taskDue").value = (task?.due_date || task?.deadline || "").slice(0,10);
    document.getElementById("taskPriority").value = task?.priority || "medium";
    modal.hidden = false;
  }
  function closeModal() { modal.hidden = true; form.reset(); }
  async function saveTask(event) {
    event.preventDefault();
    const id = document.getElementById("taskId").value;
    const payload = { title: document.getElementById("taskTitle").value.trim(), description: document.getElementById("taskDescription").value.trim(), due_date: document.getElementById("taskDue").value || null, priority: document.getElementById("taskPriority").value };
    if (!payload.title) { QurioApp.toast("Task title is required", "error"); return; }
    try {
      if (id) await QurioAPI.updateTask(id, payload); else await QurioAPI.createTask(payload);
      closeModal(); QurioApp.toast(id ? "Task updated" : "Task added", "success"); await loadTasks();
    } catch (error) { QurioApp.toast(error.message, "error"); }
  }
  function render() {
    const filter = document.getElementById("taskFilter").value;
    const visible = tasks.filter(t => { const done = Boolean(t.completed || t.status === "completed"); return filter === "all" || (filter === "completed" ? done : !done); });
    const doneCount = tasks.filter(t => t.completed || t.status === "completed").length;
    const percent = tasks.length ? Math.round(doneCount / tasks.length * 100) : 0;
    document.getElementById("plannerProgress").textContent = `${doneCount} of ${tasks.length} tasks completed · ${percent}% progress`;
    if (!visible.length) { list.innerHTML = `<div style="grid-column:1/-1">${QurioApp.empty("calendar-check", "No study tasks", tasks.length ? "No tasks match this filter." : "Add your first study task.")}</div>`; return; }
    list.innerHTML = visible.map(t => {
      const id = t.id, completed = Boolean(t.completed || t.status === "completed"), priority = t.priority || "medium";
      return `<article class="card task-card ${completed ? "completed" : ""}"><div class="task-top"><div><strong>${QurioApp.escapeHtml(t.title || t.name)}</strong><p style="margin:6px 0 0;color:var(--muted)">${QurioApp.escapeHtml(t.description || "No description")}</p></div><div class="task-actions"><button class="icon-button" data-edit="${QurioApp.escapeHtml(id)}" aria-label="Edit task">${QurioApp.icon("pencil")}</button><button class="icon-button" data-delete="${QurioApp.escapeHtml(id)}" aria-label="Delete task">${QurioApp.icon("trash-2")}</button></div></div><div class="task-meta"><span class="badge badge-info">${t.due_date || t.deadline ? QurioApp.escapeHtml(new Date(t.due_date || t.deadline).toLocaleDateString()) : "No due date"}</span><span class="priority-${priority}">${QurioApp.escapeHtml(priority)} priority</span></div><button class="btn ${completed ? "btn-secondary" : "btn-primary"}" style="margin-top:14px;width:100%" data-toggle="${QurioApp.escapeHtml(id)}">${completed ? "Mark pending" : "Mark complete"}</button></article>`;
    }).join("");
    if (window.lucide) lucide.createIcons();
    list.querySelectorAll("[data-edit]").forEach(b => b.addEventListener("click", () => openModal(tasks.find(t => String(t.id) === b.dataset.edit))));
    list.querySelectorAll("[data-delete]").forEach(b => b.addEventListener("click", () => deleteTask(b.dataset.delete)));
    list.querySelectorAll("[data-toggle]").forEach(b => b.addEventListener("click", () => toggleTask(b.dataset.toggle)));
  }
  async function toggleTask(id) {
    const task = tasks.find(t => String(t.id) === String(id)); if (!task) return;
    const completed = !(task.completed || task.status === "completed");
    try {
      await QurioAPI.updateTask(id, { ...task, completed, status: completed ? "completed" : "pending" });
      if (completed) {
        const local = QurioApp.getLocalProgress();
        QurioApp.saveLocalProgress({ firstTask: true, todayMinutes: (local.todayMinutes || 0) + 10 });
        QurioApp.addXp(10);
      }
      await loadTasks();
    }
    catch (error) { QurioApp.toast(error.message, "error"); }
  }
  async function deleteTask(id) {
    if (!window.confirm("Delete this study task?")) return;
    try { await QurioAPI.deleteTask(id); QurioApp.toast("Task deleted", "success"); await loadTasks(); }
    catch (error) { QurioApp.toast(error.message, "error"); }
  }
});
