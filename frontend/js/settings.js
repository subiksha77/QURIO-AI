document.addEventListener("DOMContentLoaded", () => {
  QurioApp.init("settings");
  const theme = document.getElementById("themeSelect");
  const goal = document.getElementById("dailyGoal");
  const notifications = document.getElementById("notificationToggle");
  const sound = document.getElementById("soundToggle");
  const controls = [theme, goal, notifications, sound];
  const profileForm = document.getElementById("profileForm");
  const profileName = document.getElementById("profileName");
  const profileEmail = document.getElementById("profileEmail");
  let settings = null;
  let saveQueue = Promise.resolve();
  document.getElementById("apiUrl").value = API_BASE_URL;
  controls.forEach(control => { control.disabled = true; });

  function applySettings(value) {
    settings = value;
    theme.value = value.theme || "dark";
    QurioApp.setTheme(theme.value);
    goal.value = value.daily_goal || 60;
    notifications.value = value.notifications || "enabled";
    sound.value = value.sound || "enabled";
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

  QurioAPI.getAuthenticatedUser().then(user => {
    const profile = user?.user || user;
    profileName.value = profile.name || "";
    profileEmail.value = profile.email || "";
  }).catch(error => QurioApp.toast(error.message, "error"));

  QurioAPI.getSettings().then(value => {
    applySettings(value);
    controls.forEach(control => { control.disabled = false; });
  }).catch(error => QurioApp.toast(error.message, "error"));

  profileForm.addEventListener("submit", async event => {
    event.preventDefault();
    const name = profileName.value.trim();
    if (name.length < 2) {
      QurioApp.toast("Display name must contain at least two characters.", "error");
      return;
    }
    try {
      const updated = await QurioAPI.updateProfile({ name });
      profileName.value = updated.name;
      const avatar = document.getElementById("profileButton");
      if (avatar) avatar.textContent = updated.name.charAt(0).toUpperCase();
      QurioApp.toast("Profile updated", "success");
    } catch (error) {
      QurioApp.toast(error.message, "error");
    }
  });

  theme.addEventListener("change", () => saveSettings({ theme: theme.value }));
  goal.addEventListener("change", () => {
    const value = Number(goal.value);
    if (!Number.isInteger(value) || value < 15 || value > 480) {
      goal.value = settings?.daily_goal || 60;
      QurioApp.toast("Daily goal must be between 15 and 480 minutes", "error");
      return;
    }
    saveSettings({ daily_goal: value });
  });
  notifications.addEventListener("change", () => saveSettings({ notifications: notifications.value }));
  sound.addEventListener("change", () => saveSettings({ sound: sound.value }));

  document.getElementById("resetProgress").addEventListener("click", () => {
    if (!window.confirm("Clear saved favorite quotes from this browser? Account XP and progress will remain unchanged.")) return;
    localStorage.removeItem("qurio-favourite-quotes");
    QurioApp.toast("Saved quotes cleared from this browser", "success");
  });
  document.getElementById("testConnection").addEventListener("click", async () => {
    try {
      await QurioAPI.health();
      QurioApp.toast("Backend connection successful", "success");
    } catch (error) {
      QurioApp.toast(error.message, "error");
    }
  });
});
