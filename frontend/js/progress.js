document.addEventListener("DOMContentLoaded", () => {
  QurioApp.init("progress");
  QurioAPI.getProgress().then(progress => {
    const xp = Number(progress.xp || 0);
    const level = Number(progress.level || Math.floor(xp / 100) + 1);
    const levelProgress = xp % 100;
    document.getElementById("xpValue").textContent = `${xp} XP`;
    document.getElementById("levelNumber").textContent = level;
    document.getElementById("levelRing").style.background =
      `conic-gradient(var(--primary) 0 ${levelProgress}%, var(--surface-3) ${levelProgress}% 100%)`;
    document.getElementById("tasksDone").textContent = progress.tasks_completed ?? "—";
    document.getElementById("documentsDone").textContent = progress.documents ?? "—";
    renderActivity(progress.weekly_activity || progress.weekly_minutes || []);
    renderAchievements(progress.achievements || []);
  }).catch(error => {
    QurioApp.toast(error.message, "error");
    document.getElementById("activityChart").innerHTML = QurioApp.errorState("Progress data is unavailable.");
  });

  QurioAPI.getTopicProgress().then(data => renderTopics(data.topics || [], data.weak_topics || []))
    .catch(error => document.getElementById("topicProgress").innerHTML = QurioApp.errorState(error.message));
  QurioAPI.listComprehensionAssessments().then(data => renderAssessments(data.paired_improvements || [], data.assessments || []))
    .catch(error => document.getElementById("assessmentProgress").innerHTML = QurioApp.errorState(error.message));

  function renderTopics(topics, weakTopics) {
    const el = document.getElementById("topicProgress");
    if (!topics.length) {
      el.innerHTML = QurioApp.empty("chart-no-axes-combined", "No topic results yet", "Complete topic-labelled quizzes to build measured progress.");
      return;
    }
    el.innerHTML = topics.map(topic => `
      <div class="list-row">
        <div class="row-main"><strong>${QurioApp.escapeHtml(topic.topic)}</strong><small>${QurioApp.escapeHtml(topic.recommendation)}</small></div>
        <span class="badge ${topic.status === "needs_revision" ? "badge-danger" : "badge-success"}">${topic.accuracy}%</span>
      </div>`).join("");
  }

  function renderAssessments(paired, assessments) {
    const el = document.getElementById("assessmentProgress");
    if (!paired.length) {
      el.innerHTML = QurioApp.empty("trending-up", "No paired assessments yet",
        assessments.length ? "Record both pre-learning and post-learning attempts for the same topic." : "Submit quizzes and record pre/post assessments.");
      return;
    }
    el.innerHTML = paired.map(item => `
      <div class="list-row">
        <div class="row-main"><strong>${QurioApp.escapeHtml(item.topic)}</strong><small>${item.pre_percentage}% before → ${item.post_percentage}% after</small></div>
        <span class="badge ${item.improvement_percentage_points >= 0 ? "badge-success" : "badge-danger"}">${item.improvement_percentage_points >= 0 ? "+" : ""}${item.improvement_percentage_points} points</span>
      </div>`).join("");
  }

  function renderActivity(activity) {
    const values = activity.map(item => Number(typeof item === "object" ? item.minutes : item) || 0);
    const max = Math.max(1, ...values);
    document.getElementById("activityChart").innerHTML = activity.map((item, index) => {
      const day = typeof item === "object" && item.date
        ? new Date(`${item.date}T00:00:00`).toLocaleDateString(undefined, { weekday: "short" })
        : ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"][index] || "";
      const height = values[index] ? Math.max(5, Math.round(values[index] / max * 100)) : 3;
      return `<div class="chart-bar" style="height:${height}%" title="${values[index]} minutes"><span>${day}</span></div>`;
    }).join("");
  }

  function renderAchievements(earned) {
    const icons = {
      first_step: "footprints",
      document_explorer: "files",
      quiz_champion: "trophy",
      perfect_score: "award",
      three_day_streak: "flame",
      seven_day_streak: "calendar-check",
      note_master: "notebook-tabs",
      brain_game_explorer: "gamepad-2"
    };
    document.getElementById("achievementGrid").innerHTML = earned.map(item => `
      <article class="achievement ${item.unlocked ? "" : "locked"}">
        <span>${QurioApp.icon(icons[item.code] || "award")}</span>
        <strong style="display:block;margin-top:10px">${QurioApp.escapeHtml(item.name)}</strong>
        <small style="color:var(--muted)">${item.unlocked ? "Unlocked" : "Not yet unlocked"}</small>
      </article>
    `).join("");
    if (window.lucide) lucide.createIcons();
  }
});
