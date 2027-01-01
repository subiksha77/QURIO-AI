document.addEventListener("DOMContentLoaded", () => {
  QurioApp.init("settings");
  const theme = document.getElementById("themeSelect");
  const goal = document.getElementById("dailyGoal");
  const notifications = document.getElementById("notificationToggle");
  const sound = document.getElementById("soundToggle");
  const language = document.getElementById("languageSelect");
  const learnerLevel = document.getElementById("learnerLevelSelect");
  const textSize = document.getElementById("textSizeSelect");
  const contrast = document.getElementById("contrastToggle");
  const bandwidth = document.getElementById("bandwidthToggle");
  const primarySubject = document.getElementById("primarySubject");
  const learningGoal = document.getElementById("learningGoal");
  const presentationMode = document.getElementById("presentationMode");
  const controls = [theme, goal, notifications, sound, language, learnerLevel, textSize, contrast, bandwidth, primarySubject, learningGoal];
  const profileForm = document.getElementById("profileForm");
  const profileName = document.getElementById("profileName");
  const profileEmail = document.getElementById("profileEmail");
  let settings = null;
  let saveQueue = Promise.resolve();
  document.getElementById("apiUrl").value = API_BASE_URL;
  presentationMode.value = QurioApp.getPresentationMode();
  controls.forEach(control => { control.disabled = true; });

  function applySettings(value) {
    settings = value;
    theme.value = value.theme || "dark";
    QurioApp.setTheme(theme.value);
    goal.value = value.daily_goal ?? value.daily_study_target ?? 60;
    notifications.value = value.notifications || (value.notifications_enabled ? "enabled" : "disabled");
    sound.value = value.sound || (value.sound_enabled ? "enabled" : "disabled");
    language.value = value.language || "en";
    learnerLevel.value = value.learner_level || "intermediate";
    textSize.value = value.text_size || "16px";
    contrast.value = value.high_contrast ? "enabled" : "disabled";
    bandwidth.value = value.low_bandwidth ? "enabled" : "disabled";
    primarySubject.value = value.primary_subject || "General";
    learningGoal.value = value.learning_goal || "Build a consistent study habit";
    localStorage.setItem("qurio-response-language", language.value);
    localStorage.setItem("qurio-learner-level", learnerLevel.value);
    localStorage.setItem("qurio-text-size", textSize.value);
    localStorage.setItem("qurio-high-contrast", contrast.value === "enabled" ? "true" : "false");
    localStorage.setItem("qurio-low-bandwidth", bandwidth.value === "enabled" ? "true" : "false");
    QurioApp.applyAccessibilityPreferences();
  }

  function saveSettings(payload) {
    const mapped = { ...payload };
    if ("daily_goal" in mapped) {
      mapped.daily_study_target = mapped.daily_goal;
      delete mapped.daily_goal;
    }
    if ("notifications" in mapped) {
      mapped.notifications_enabled = mapped.notifications === "enabled";
      delete mapped.notifications;
    }
    if ("sound" in mapped) {
      mapped.sound_enabled = mapped.sound === "enabled";
      delete mapped.sound;
    }
    saveQueue = saveQueue.then(async () => {
      try {
        applySettings(await QurioAPI.updateSettings(mapped));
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
  language.addEventListener("change", () => saveSettings({ language: language.value }));
  learnerLevel.addEventListener("change", () => saveSettings({ learner_level: learnerLevel.value }));
  textSize.addEventListener("change", () => saveSettings({ text_size: textSize.value }));
  contrast.addEventListener("change", () => saveSettings({ high_contrast: contrast.value === "enabled" }));
  bandwidth.addEventListener("change", () => saveSettings({ low_bandwidth: bandwidth.value === "enabled" }));
  primarySubject.addEventListener("change", () => saveSettings({ primary_subject: primarySubject.value }));
  learningGoal.addEventListener("change", () => {
    if (learningGoal.value.trim().length < 1) {
      learningGoal.value = settings?.learning_goal || "Build a consistent study habit";
      QurioApp.toast("Learning goal cannot be blank", "error");
      return;
    }
    saveSettings({ learning_goal: learningGoal.value.trim() });
  });
  presentationMode.addEventListener("change", () => {
    try {
      QurioApp.setPresentationMode(presentationMode.value);
      QurioApp.toast(`${window.QURIO_PRESENTATION_MODES[presentationMode.value]} enabled`, "success");
    } catch (error) {
      presentationMode.value = QurioApp.getPresentationMode();
      QurioApp.toast(error.message, "error");
    }
  });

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

  document.getElementById("exportAccount").addEventListener("click", async () => {
    try {
      const blob = await QurioAPI.exportAccount();
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = "qurio-account-export.json";
      link.click();
      URL.revokeObjectURL(url);
      QurioApp.toast("Account export downloaded", "success");
    } catch (error) {
      QurioApp.toast(error.message, "error");
    }
  });

  document.getElementById("deleteAccount").addEventListener("click", async () => {
    if (!window.confirm("Permanently delete this account and all associated learning data? This cannot be undone.")) return;
    try {
      await QurioAPI.deleteAccount();
      localStorage.clear();
      window.location.href = "register.html";
    } catch (error) {
      QurioApp.toast(error.message, "error");
    }
  });
});
