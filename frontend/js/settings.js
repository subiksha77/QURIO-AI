document.addEventListener("DOMContentLoaded", () => {
  QurioApp.init("settings");
  const theme = document.getElementById("themeSelect");
  theme.value = localStorage.getItem("qurio-theme") || "dark";
  theme.addEventListener("change", () => {
    const isLight = theme.value === "light";
    document.documentElement.classList.toggle("light-theme", isLight);
    localStorage.setItem("qurio-theme", theme.value);
  });
  const local = QurioApp.getLocalProgress();
  const goal = document.getElementById("dailyGoal");
  const notifications = document.getElementById("notificationToggle");
  const sound = document.getElementById("soundToggle");
  goal.value = local.dailyGoal || 60;
  notifications.value = local.notifications || "enabled";
  sound.value = local.sound || "enabled";
  goal.addEventListener("change", () => QurioApp.saveLocalProgress({ dailyGoal: Number(goal.value) || 60 }));
  notifications.addEventListener("change", () => QurioApp.saveLocalProgress({ notifications: notifications.value }));
  sound.addEventListener("change", () => QurioApp.saveLocalProgress({ sound: sound.value }));
  document.getElementById("resetProgress").addEventListener("click", () => {
    if (!window.confirm("Reset all locally stored XP, streak and game progress? Backend data will not be changed.")) return;
    localStorage.removeItem("qurio-local-progress");
    localStorage.removeItem("qurio-favourite-quotes");
    QurioApp.toast("Local game progress reset", "success");
  });
  document.getElementById("testConnection").addEventListener("click", async () => {
    try { await QurioAPI.health(); QurioApp.toast("Backend connection successful", "success"); }
    catch (error) { QurioApp.toast(error.message, "error"); }
  });
});
