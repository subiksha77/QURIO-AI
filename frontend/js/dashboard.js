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
      else QurioApp.toast(error.message, "error");
    });

  Promise.allSettled([
    QurioAPI.listDocuments(),
    QurioAPI.listNotes(),
    QurioAPI.listTasks(),
    QurioAPI.getTraces(),
    QurioAPI.listQuizzes()
  ]).then(([documentsResult, notesResult, tasksResult, tracesResult, quizzesResult]) => {
    const documents = documentsResult.status === "fulfilled" ? documentsResult.value : [];
    const notes = notesResult.status === "fulfilled" ? notesResult.value : [];
    const tasks = tasksResult.status === "fulfilled" ? tasksResult.value : [];
    const traces = tracesResult.status === "fulfilled" ? tracesResult.value : [];
    const quizzes = quizzesResult.status === "fulfilled" ? quizzesResult.value : [];

    document.getElementById("docCount").textContent = documentsResult.status === "fulfilled" ? documents.length : "—";
    document.getElementById("noteCount").textContent = notesResult.status === "fulfilled" ? notes.length : "—";
    document.getElementById("taskCount").textContent = tasksResult.status === "fulfilled"
      ? tasks.filter(task => !(task.completed || task.status === "completed")).length : "—";
    document.getElementById("quizCount").textContent = quizzesResult.status === "fulfilled" ? quizzes.length : "—";

    renderDocuments(documents);
    renderTasks(tasks);
    renderActivity(traces);
  });

  QurioAPI.getProgressOverview().then(progress => {
    const target = Number(progress.daily_study_target) || 60;
    const studied = Number(progress.today_minutes) || 0;
    const percent = Math.min(100, Math.round(studied / target * 100));
    document.getElementById("goalPercent").textContent = `${percent}%`;
    document.getElementById("goalText").textContent = `${studied} of ${target} minutes`;
    document.getElementById("goalRing").style.background =
      `conic-gradient(var(--primary) ${percent}%, var(--surface-3) ${percent}%)`;
  }).catch(error => QurioApp.toast(error.message, "error"));

  QurioAPI.getDailyMotivation().then(data => {
    if (data.quote) document.getElementById("dailyQuote").textContent = data.quote;
    if (data.explanation) document.getElementById("quoteThought").textContent = data.explanation;
    const challenge = data.challenge;
    if (!challenge) return;
    document.getElementById("dailyChallenge").textContent = challenge.description;
    const button = document.getElementById("completeDailyChallenge");
    const progress = document.getElementById("challengeProgress");
    const meta = document.getElementById("challengeMeta");
    if (challenge.completed) {
      progress.style.width = "100%";
      meta.textContent = "Completed today";
      button.disabled = true;
      button.textContent = "Completed";
      return;
    }
    button.addEventListener("click", async () => {
      button.disabled = true;
      try {
        const result = await QurioAPI.completeChallenge(challenge.id);
        progress.style.width = "100%";
        meta.textContent = "Completed today";
        button.textContent = "Completed";
        QurioApp.toast(result.awarded_xp ? `Challenge complete · +${result.awarded_xp} XP` : "Challenge complete", "success");
        await QurioApp.refreshProgress();
      } catch (error) {
        button.disabled = false;
        QurioApp.toast(error.message, "error");
      }
    });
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
      el.innerHTML = QurioApp.empty("activity", "No recent agent activity", "Backend-provided agent events will appear here.");
      return;
    }
    el.innerHTML = traces.slice(-6).reverse().map(event => `<div class="activity-row"><span class="activity-dot">${QurioApp.icon("workflow")}</span><div class="row-main"><strong>${QurioApp.escapeHtml(event.agent_name || event.agent || "Agent")}</strong><small>${QurioApp.escapeHtml(event.description || event.event || event.status || "")}</small></div><span class="row-meta">${event.timestamp || event.created_at ? QurioApp.escapeHtml(new Date(event.timestamp || event.created_at).toLocaleString()) : ""}</span></div>`).join("");
    if (window.lucide) lucide.createIcons();
  }
});
