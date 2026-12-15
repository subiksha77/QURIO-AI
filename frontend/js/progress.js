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
    renderActivity(progress.weekly_minutes || []);
    renderAchievements(progress.achievements || []);
  }).catch(error => {
    QurioApp.toast(error.message, "error");
    document.getElementById("activityChart").innerHTML = QurioApp.errorState("Progress data is unavailable.");
  });

  function renderActivity(minutesByDay) {
    const days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
    const values = days.map((_, index) => Number(minutesByDay[index]) || 0);
    const max = Math.max(1, ...values);
    document.getElementById("activityChart").innerHTML = days.map((day, index) => {
      const height = values[index] ? Math.max(5, Math.round(values[index] / max * 100)) : 3;
      return `<div class="chart-bar" style="height:${height}%" title="${values[index]} minutes"><span>${day}</span></div>`;
    }).join("");
  }

  function renderAchievements(earned) {
    const unlocked = new Set(earned.map(item => item.code));
    const achievements = [
      ["footprints", "First completed task", "first_task"],
      ["files", "First document", "first_document"],
      ["telescope", "Knowledge explorer", "five_documents"],
      ["trophy", "First quiz", "first_quiz"],
      ["zap", "100 XP", "100_xp"],
      ["timer", "Focus hero", "focus_sessions"]
    ];
    document.getElementById("achievementGrid").innerHTML = achievements.map(([icon, name, code]) => `
      <article class="achievement ${unlocked.has(code) ? "" : "locked"}">
        <span>${QurioApp.icon(icon)}</span>
        <strong style="display:block;margin-top:10px">${QurioApp.escapeHtml(name)}</strong>
        <small style="color:var(--muted)">${unlocked.has(code) ? "Unlocked" : "Not yet unlocked"}</small>
      </article>
    `).join("");
    if (window.lucide) lucide.createIcons();
  }
});
