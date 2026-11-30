document.addEventListener("DOMContentLoaded", () => {
  QurioApp.init("settings");
  const theme = document.getElementById("themeSelect");
  const goal = document.getElementById("dailyGoal");
  const notifications = document.getElementById("notificationToggle");
  const sound = document.getElementById("soundToggle");
  const controls = [theme, goal, notifications, sound];
  let settings = null;
  let saveQueue = Promise.resolve();
  document.getElementById("apiUrl").value = API_BASE_URL;

  controls.forEach(control => { control.disabled = true; });

  function applySettings(value) {
    settings = value;
    theme.value = value.theme || "dark";
    QurioApp.setTheme(theme.value);
    goal.value = value.daily_study_target || 60;
    notifications.value = value.notifications_enabled === false ? "disabled" : "enabled";
    sound.value = value.sound_enabled === false ? "disabled" : "enabled";
  }

  function saveSettings(payload) {
    saveQueue = saveQueue.then(async () => {
      try {
        applySettings(await QurioAPI.updateSettings(payload));
        QurioApp.toast("Settings saved", "success");
      } catch (error) {
        if (settings) applySettings(settings);
        QurioApp.toast(error.message, "error");
      }
    });
  }

  QurioAPI.getSettings().then(value => {
    applySettings(value);
    controls.forEach(control => { control.disabled = false; });
  }).catch(error => QurioApp.toast(error.message, "error"));
  theme.addEventListener("change", () => saveSettings({ theme: theme.value }));
  goal.addEventListener("change", () => {
    const value = Number(goal.value);
    if (!Number.isInteger(value) || value < 15 || value > 480) {
      goal.value = settings?.daily_study_target || 60;
      QurioApp.toast("Daily goal must be between 15 and 480 minutes", "error");
      return;
    }
    saveSettings({ daily_study_target: value });
  });
  notifications.addEventListener("change", () => saveSettings({ notifications_enabled: notifications.value === "enabled" }));
  sound.addEventListener("change", () => saveSettings({ sound_enabled: sound.value === "enabled" }));

  document.getElementById("resetProgress").addEventListener("click", () => {
    if (!window.confirm("Clear saved favorite quotes from this browser? Account XP and progress will remain unchanged.")) return;
    localStorage.removeItem("qurio-favourite-quotes");
    QurioApp.toast("Saved quotes cleared from this browser", "success");
  });
  document.getElementById("testConnection").addEventListener("click", async () => {
    try { await QurioAPI.health(); QurioApp.toast("Backend connection successful", "success"); }
    catch (error) { QurioApp.toast(error.message, "error"); }
  });
});
