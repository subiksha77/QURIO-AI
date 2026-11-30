document.addEventListener("DOMContentLoaded", () => {
  QurioApp.init("settings");
  const theme = document.getElementById("themeSelect");
  const goal = document.getElementById("dailyGoal");
  const notifications = document.getElementById("notificationToggle");
  const sound = document.getElementById("soundToggle");
  const profileForm = document.getElementById("profileForm");
  const profileName = document.getElementById("profileName");
  const profileEmail = document.getElementById("profileEmail");
  document.getElementById("apiUrl").value = API_BASE_URL;

  QurioAPI.getAuthenticatedUser().then(user => {
    profileName.value = user.name || "";
    profileEmail.value = user.email || "";
  }).catch(error => QurioApp.toast(error.message, "error"));
  QurioAPI.getSettings().then(settings => {
    theme.value = settings.theme || "dark";
    goal.value = settings.daily_goal || 60;
    notifications.value = settings.notifications || "enabled";
    sound.value = settings.sound || "enabled";
    document.documentElement.classList.toggle("light-theme", theme.value === "light");
    localStorage.setItem("qurio-theme", theme.value);
  }).catch(error => QurioApp.toast(error.message, "error"));

  async function saveSetting(patch) {
    try { await QurioAPI.updateSettings(patch); }
    catch (error) { QurioApp.toast(error.message, "error"); }
  }

  profileForm.addEventListener("submit", async event => {
    event.preventDefault();
    const name = profileName.value.trim();
    if (name.length < 2) { QurioApp.toast("Display name must contain at least two characters.", "error"); return; }
    try {
      const updated = await QurioAPI.updateProfile({ name });
      profileName.value = updated.name;
      const avatar = document.getElementById("profileButton");
      if (avatar) avatar.textContent = updated.name.charAt(0).toUpperCase();
      QurioApp.toast("Profile updated", "success");
    } catch (error) { QurioApp.toast(error.message, "error"); }
  });

  theme.addEventListener("change", () => {
    const isLight = theme.value === "light";
    document.documentElement.classList.toggle("light-theme", isLight);
    localStorage.setItem("qurio-theme", theme.value);
    saveSetting({ theme: theme.value });
  });
  goal.addEventListener("change", () => {
    const dailyGoal = Number(goal.value);
    if (!Number.isInteger(dailyGoal) || dailyGoal < 15 || dailyGoal > 480) {
      QurioApp.toast("Daily goal must be between 15 and 480 minutes.", "error");
      return;
    }
    saveSetting({ daily_goal: dailyGoal });
  });
  notifications.addEventListener("change", () => saveSetting({ notifications: notifications.value }));
  sound.addEventListener("change", () => saveSetting({ sound: sound.value }));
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
