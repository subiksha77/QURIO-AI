document.addEventListener("DOMContentLoaded", () => {
  QurioApp.init("dashboard");
  QurioAPI.getAuthenticatedUser()
    .then(user => {
      const profile = user?.user || user;
      const name = profile?.name || profile?.full_name || profile?.username;
      if (name) {
        const hour = new Date().getHours();
        const greeting = hour < 12 ? "Good morning" : hour < 18 ? "Good afternoon" : "Good evening";
        document.getElementById("welcomeTitle").textContent = `${greeting}, ${name.split(" ")[0]}`;
      }
    })
    .catch(error => {
      if (error.status === 401) window.location.href = "login.html";
    });
  const hour = new Date().getHours();
  const greeting = hour < 12 ? "Good morning" : hour < 18 ? "Good afternoon" : "Good evening";
  document.getElementById("welcomeTitle").textContent = `${greeting}, learner`;
  const quotes = [
    ["Small progress every day creates extraordinary results.","Keep your learning session small, focused and consistent."],
    ["You do not have to be perfect. Just keep going.","One honest study block is enough to move today forward."],
    ["Your future self will thank you for what you study today.","Choose one important concept and make it clear."]
  ];
  const quote = quotes[new Date().getDate() % quotes.length];
  document.getElementById("dailyQuote").textContent = quote[0];
  document.getElementById("quoteThought").textContent = quote[1];
  const local = QurioApp.getLocalProgress();
  const goal = Number(local.dailyGoal || 60);
  const studied = Number(local.todayMinutes || 0);
  const goalPercent = Math.min(100, Math.round(studied / goal * 100));
  document.getElementById("goalPercent").textContent = `${goalPercent}%`;
  document.getElementById("goalText").textContent = `${studied} of ${goal} minutes`;
  document.getElementById("goalRing").style.background = `conic-gradient(var(--primary) ${goalPercent}%, var(--surface-3) ${goalPercent}%)`;

  Promise.allSettled([QurioAPI.listDocuments(), QurioAPI.listNotes(), QurioAPI.listTasks(), QurioAPI.getTraces()])
    .then(([documentsResult, notesResult, tasksResult, tracesResult]) => {
      const documents = documentsResult.status === "fulfilled" ? documentsResult.value : [];
      const notes = notesResult.status === "fulfilled" ? notesResult.value : [];
      const tasks = tasksResult.status === "fulfilled" ? tasksResult.value : [];
      const traces = tracesResult.status === "fulfilled" ? tracesResult.value : [];

      document.getElementById("docCount").textContent = documentsResult.status === "fulfilled" ? documents.length : "—";
      document.getElementById("noteCount").textContent = notesResult.status === "fulfilled" ? notes.length : "—";
      document.getElementById("taskCount").textContent = tasksResult.status === "fulfilled" ? tasks.filter(t => !(t.completed || t.status === "completed")).length : "—";
      document.getElementById("quizCount").textContent = "—";
      const completedTasks = tasks.filter(t => t.completed || t.status === "completed").length;
      const challengeDone = tasksResult.status === "fulfilled" ? Math.min(1, completedTasks) : 0;
      document.getElementById("challengeProgress").style.width = `${challengeDone * 100}%`;
      document.getElementById("challengeMeta").textContent = `${challengeDone} / 1 complete`;

      renderDocuments(documents);
      renderTasks(tasks);
      renderActivity(traces);
    });

  function renderDocuments(documents) {
    const el = document.getElementById("recentDocuments");
    if (!documents.length) {
      el.innerHTML = QurioApp.empty("files", "No documents yet", "Upload a study document to begin.");
      return;
    }
    el.innerHTML = documents.slice(0, 5).map(d => {
      const name = d.filename || d.name || "Untitled document";
      const date = d.created_at || d.uploaded_at || d.date;
      return `<div class="list-row"><span class="file-icon">${QurioApp.icon("file-text")}</span><div class="row-main"><strong>${QurioApp.escapeHtml(name)}</strong><small>${QurioApp.escapeHtml(d.file_type || d.format || "Document")}</small></div><span class="row-meta">${date ? QurioApp.escapeHtml(new Date(date).toLocaleDateString()) : ""}</span></div>`;
    }).join("");
    lucide.createIcons();
  }

  function renderTasks(tasks) {
    const el = document.getElementById("upcomingTasks");
    const pending = tasks.filter(t => !(t.completed || t.status === "completed")).sort((a,b) => new Date(a.due_date || a.deadline || 0) - new Date(b.due_date || b.deadline || 0));
    if (!pending.length) { el.innerHTML = QurioApp.empty("calendar-check", "No pending tasks", "Your study plan is clear."); return; }
    el.innerHTML = pending.slice(0,5).map(t => `<div class="list-row"><span class="file-icon">${QurioApp.icon("circle")}</span><div class="row-main"><strong>${QurioApp.escapeHtml(t.title || t.name)}</strong><small>${QurioApp.escapeHtml(t.priority || "Normal")} priority</small></div><span class="row-meta">${t.due_date || t.deadline ? QurioApp.escapeHtml(new Date(t.due_date || t.deadline).toLocaleDateString()) : "No date"}</span></div>`).join("");
    lucide.createIcons();
  }

  function renderActivity(traces) {
    const el = document.getElementById("recentActivity");
    if (!traces.length) { el.innerHTML = QurioApp.empty("activity", "No recent agent activity", "Backend-provided agent events will appear here."); return; }
    el.innerHTML = traces.slice(-6).reverse().map(e => `<div class="activity-row"><span class="activity-dot">${QurioApp.icon("workflow")}</span><div class="row-main"><strong>${QurioApp.escapeHtml(e.agent_name || e.agent || "Agent")}</strong><small>${QurioApp.escapeHtml(e.description || e.event || e.status || "")}</small></div><span class="row-meta">${e.timestamp || e.created_at ? QurioApp.escapeHtml(new Date(e.timestamp || e.created_at).toLocaleString()) : ""}</span></div>`).join("");
    lucide.createIcons();
  }
});
