document.addEventListener("DOMContentLoaded", () => {
  QurioApp.init("progress");

  Promise.all([
    QurioAPI.getProgressOverview(),
    QurioAPI.getProgressActivity(),
    QurioAPI.getProgressAchievements()
  ]).then(([progress, activity, achievements]) => {
    const xp = Number(progress.xp) || 0;
    const levelProgress = Number(progress.xp_in_level) || 0;
    document.getElementById("xpValue").textContent = `${xp} XP`;
    document.getElementById("levelNumber").textContent = progress.level || Math.floor(xp / 100) + 1;
    document.getElementById("levelRing").style.background =
      `conic-gradient(var(--primary) 0 ${levelProgress}%, var(--surface-3) ${levelProgress}% 100%)`;
    document.getElementById("tasksDone").textContent = progress.tasks_completed ?? "—";
    document.getElementById("documentsDone").textContent = progress.documents ?? "—";
    renderActivity(activity);
    renderAchievements(achievements);
  }).catch(error => {
    QurioApp.toast(error.message, "error");
    document.getElementById("activityChart").innerHTML = QurioApp.errorState("Progress data is unavailable.");
  });

  function renderActivity(activity) {
    const maxMinutes = Math.max(1, ...activity.map(day => Number(day.minutes) || 0));
    document.getElementById("activityChart").innerHTML = activity.map(day => {
      const minutes = Number(day.minutes) || 0;
      const height = minutes ? Math.max(5, Math.round(minutes / maxMinutes * 100)) : 3;
      const label = new Date(`${day.date}T12:00:00`).toLocaleDateString(undefined, { weekday: "short" });
      return `<div class="chart-bar" style="height:${height}%" title="${minutes} minutes"><span>${QurioApp.escapeHtml(label)}</span></div>`;
    }).join("");
  }

  function renderAchievements(achievements) {
    const icons = {
      first_step: "footprints",
      document_explorer: "files",
      quiz_champion: "clipboard-check",
      perfect_score: "trophy",
      three_day_streak: "flame",
      seven_day_streak: "award",
      note_master: "notebook-tabs",
      brain_game_explorer: "brain"
    };
    document.getElementById("achievementGrid").innerHTML = achievements.map(achievement => `
      <article class="achievement ${achievement.unlocked ? "" : "locked"}">
        <span>${QurioApp.icon(icons[achievement.code] || "award")}</span>
        <strong style="display:block;margin-top:10px">${QurioApp.escapeHtml(achievement.name)}</strong>
        <small style="color:var(--muted)">${achievement.unlocked ? "Unlocked" : "Not yet unlocked"}</small>
      </article>
    `).join("");
    if (window.lucide) lucide.createIcons();
  }
});
