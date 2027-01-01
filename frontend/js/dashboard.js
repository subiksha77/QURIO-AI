document.addEventListener("DOMContentLoaded", () => {
  QurioApp.init("dashboard");
  const hour = new Date().getHours();
  const greeting = hour < 12 ? "Good morning" : hour < 18 ? "Good afternoon" : "Good evening";
  document.getElementById("welcomeTitle").textContent = `${greeting}, learner`;

  const quotes = [
    ["Small progress every day creates extraordinary results.", "Keep your learning session small, focused and consistent."],
    ["You do not have to be perfect. Just keep going.", "One honest study block is enough to move today forward."],
    ["Your future self will thank you for what you study today.", "Choose one important concept and make it clear."]
  ];
  const quote = quotes[new Date().getDate() % quotes.length];
  document.getElementById("dailyQuote").textContent = quote[0];
  document.getElementById("quoteThought").textContent = quote[1];

  Promise.allSettled([
    QurioAPI.listDocuments(),
    QurioAPI.listNotes(),
    QurioAPI.listTasks(),
    QurioAPI.getTraces(),
    QurioAPI.getDashboard(),
    QurioAPI.getSettings()
  ]).then(([documentsResult, notesResult, tasksResult, tracesResult, dashboardResult, settingsResult]) => {
    const documents = documentsResult.status === "fulfilled" ? documentsResult.value : [];
    const notes = notesResult.status === "fulfilled" ? notesResult.value : [];
    const tasks = tasksResult.status === "fulfilled" ? tasksResult.value : [];
    const traces = tracesResult.status === "fulfilled" ? tracesResult.value : [];
    const dashboard = dashboardResult.status === "fulfilled" ? dashboardResult.value : null;
    const settings = settingsResult.status === "fulfilled" ? settingsResult.value : null;
    if (settings) {
      const companionText = document.getElementById("aiCompanionText");
      companionText.textContent = settings.primary_subject && settings.primary_subject !== "General"
        ? `Continue ${settings.primary_subject.toLowerCase()} learning: ${settings.learning_goal || "Build stronger understanding."}`
        : settings.learning_goal || "Upload a lesson or ask a question grounded in your learning history.";
    }

    document.getElementById("docCount").textContent = documentsResult.status === "fulfilled" ? documents.length : "—";
    document.getElementById("noteCount").textContent = notesResult.status === "fulfilled" ? notes.length : "—";
    document.getElementById("taskCount").textContent = tasksResult.status === "fulfilled"
      ? tasks.filter(task => !(task.completed || task.status === "completed")).length : "—";
    document.getElementById("quizCount").textContent = dashboard?.counts?.quizzes ?? "—";
    renderDocuments(documents);
    renderTasks(tasks);
    renderActivity(traces);

    if (!dashboard) {
      QurioApp.toast(dashboardResult.reason?.message || "Dashboard data is unavailable.", "error");
      return;
    }

    if (dashboard.user?.name) {
      document.getElementById("welcomeTitle").textContent = `${greeting}, ${dashboard.user.name}`;
    }

    const studied = Number(dashboard.studied_today || 0);
    const goal = Number(dashboard.daily_goal || 60);
    const percent = Math.min(100, Math.round(studied / goal * 100));
    document.getElementById("goalPercent").textContent = `${percent}%`;
    document.getElementById("goalText").textContent = `${studied} of ${goal} minutes`;
    document.getElementById("goalRing").style.background =
      `conic-gradient(var(--primary) ${percent}%, var(--surface-3) ${percent}%)`;

  });

  QurioAPI.getDailyMotivation().then(data => {
    if (data.quote) document.getElementById("dailyQuote").textContent = data.quote;
    if (data.reflection || data.explanation) document.getElementById("quoteThought").textContent = data.reflection || data.explanation;
    if (typeof data.challenge === "object") {
      document.getElementById("dailyChallenge").textContent = data.challenge.description;
      const completed = data.challenge.completed === true;
      document.getElementById("challengeProgress").style.width = completed ? "100%" : "0%";
      document.getElementById("challengeMeta").textContent = completed
        ? "Completed today"
        : "Complete a study task in your planner to finish today’s challenge.";
      const challengeButton = document.getElementById("completeDailyChallenge");
      challengeButton.textContent = completed ? "Completed" : "Open planner";
      challengeButton.disabled = completed;
      if (!completed) challengeButton.addEventListener("click", () => { window.location.href = "planner.html"; });
    }
    else if (data.challenge) document.getElementById("dailyChallenge").textContent = data.challenge;
  }).catch(error => QurioApp.toast(error.message, "error"));

  function renderDocuments(documents) {
    const el = document.getElementById("recentDocuments");
    if (!documents.length) {
      el.innerHTML = QurioApp.empty("files", "No documents yet", "Upload a study document to begin.");
      return;
    }
    el.innerHTML = documents.slice(0, 5).map(document => {
      const name = document.filename || document.name || "Untitled document";
      const date = document.created_at || document.uploaded_at || document.date;
      return `<div class="list-row"><span class="file-icon">${QurioApp.icon("file-text")}</span><div class="row-main"><strong>${QurioApp.escapeHtml(name)}</strong><small>${QurioApp.escapeHtml(document.file_type || document.format || "Document")}</small></div><span class="row-meta">${date ? QurioApp.escapeHtml(new Date(date).toLocaleDateString()) : ""}</span></div>`;
    }).join("");
    if (window.lucide) lucide.createIcons();
  }

  function renderTasks(tasks) {
    const el = document.getElementById("upcomingTasks");
    const pending = tasks.filter(task => !(task.completed || task.status === "completed"))
      .sort((a, b) => new Date(a.due_date || a.deadline || 0) - new Date(b.due_date || b.deadline || 0));
    if (!pending.length) {
      el.innerHTML = QurioApp.empty("calendar-check", "No pending tasks", "Your study plan is clear.");
      return;
    }
    el.innerHTML = pending.slice(0, 5).map(task => `<div class="list-row"><span class="file-icon">${QurioApp.icon("circle")}</span><div class="row-main"><strong>${QurioApp.escapeHtml(task.title || task.name)}</strong><small>${QurioApp.escapeHtml(task.priority || "Normal")} priority</small></div><span class="row-meta">${task.due_date || task.deadline ? QurioApp.escapeHtml(new Date(task.due_date || task.deadline).toLocaleDateString()) : "No date"}</span></div>`).join("");
    if (window.lucide) lucide.createIcons();
  }

  function renderActivity(traces) {
    const el = document.getElementById("recentActivity");
    if (!traces.length) {
      el.innerHTML = QurioApp.empty("activity", "No recent activity", "Your study and assistant activity will appear here.");
      return;
    }
    el.innerHTML = traces.slice(-6).reverse().map(event => `<div class="activity-row"><span class="activity-dot">${QurioApp.icon("workflow")}</span><div class="row-main"><strong>${QurioApp.escapeHtml(event.agent_name || event.agent || "Agent")}</strong><small>${QurioApp.escapeHtml(event.description || event.event || event.status || "")}</small></div><span class="row-meta">${event.timestamp || event.created_at ? QurioApp.escapeHtml(new Date(event.timestamp || event.created_at).toLocaleString()) : ""}</span></div>`).join("");
    if (window.lucide) lucide.createIcons();
  }
});
