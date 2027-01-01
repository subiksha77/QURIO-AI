window.QurioApp = (() => {
  const icon = (name, size = 18) => `<i data-lucide="${name}" width="${size}" height="${size}"></i>`;

  function getPresentationMode() {
    return window.QURIO_PRESENTATION_MODE || "standard";
  }

  function renderPresentationMode() {
    const mode = getPresentationMode();
    const label = window.QURIO_PRESENTATION_MODES?.[mode];
    let badge = document.getElementById("presentationModeBadge");
    document.documentElement.dataset.presentationMode = mode;
    if (!label || mode === "standard") {
      if (badge) badge.remove();
      return;
    }
    if (!badge) {
      badge = document.createElement("div");
      badge.id = "presentationModeBadge";
      badge.className = "presentation-mode-badge";
      badge.setAttribute("role", "status");
      document.body.appendChild(badge);
    }
    badge.textContent = label;
  }

  function setPresentationMode(mode) {
    if (!Object.prototype.hasOwnProperty.call(window.QURIO_PRESENTATION_MODES, mode)) {
      throw new Error("Choose a supported presentation mode.");
    }
    window.QURIO_PRESENTATION_MODE = mode;
    localStorage.setItem("qurio-presentation-mode", mode);
    renderPresentationMode();
  }

  function renderShell(activePage) {
    const nav = [
      ["dashboard", "layout-dashboard", "Dashboard"],
      ["assistant", "message-square-text", "AI Assistant"],
      ["learning", "route", "Learning Paths"],
      ["flashcards", "layers", "Flashcards"],
      ["mindmaps", "network", "Mind Maps"],
      ["exams", "clipboard-check", "Exam Center"],
      ["coding", "braces", "Coding Lab"],
      ["career", "briefcase-business", "Career Guidance"],
      ["rooms", "users-round", "Study Rooms"],
      ["community", "messages-square", "Community"],
      ["twin", "brain", "AI Learning Twin"],
      ["classrooms", "graduation-cap", "Teacher Portal"],
      ["admin", "shield-check", "Admin"],
      ["documents", "files", "My Documents"],
      ["notes", "notebook-tabs", "Notes"],
      ["planner", "calendar-days", "Study Planner"],
      ["quizzes", "swords", "Quiz Arena"],
      ["games", "gamepad-2", "Brain Games"],
      ["motivation", "sun", "Daily Boost"],
      ["progress", "chart-no-axes-combined", "Progress"],
      ["security", "shield-check", "Security"]
    ];
    const navHtml = nav.map(([page, lucide, label]) =>
      `<a class="nav-link${activePage === page ? " active" : ""}" href="${page}.html">${icon(lucide)}<span>${label}</span></a>`
    ).join("");

    document.body.insertAdjacentHTML("afterbegin", `
      <aside class="sidebar" id="sidebar">
        <a class="brand" href="index.html" aria-label="QURIO AI home">
          <span class="brand-mark"><img src="assets/logo.svg" alt=""></span>
          <span>QURIO <b>AI</b></span>
        </a>
        <nav class="nav-list" aria-label="Main navigation">${navHtml}</nav>
        <div class="sidebar-footer">
          <a class="nav-link" href="settings.html">${icon("settings")}<span>Settings</span></a>
          <div class="backend-status" id="backendStatus"><span class="status-dot"></span><span>Checking backend</span></div>
        </div>
      </aside>
      <div class="sidebar-overlay" id="sidebarOverlay"></div>
      <header class="topbar">
        <button class="icon-button menu-button" id="menuButton" aria-label="Open menu">${icon("menu")}</button>
        <button class="icon-button sidebar-toggle" id="sidebarToggle" aria-label="Collapse sidebar">${icon("panel-left-close")}</button>
        <label class="top-search" aria-label="Search QURIO AI">
          ${icon("search", 16)}
          <input id="globalSearch" type="search" placeholder="Search workspace..." autocomplete="off">
        </label>
        <div class="topbar-actions">
          <div class="top-stat" title="Current study streak">${icon("flame", 16)} <span id="topStreak">0</span></div>
          <div class="top-stat xp-stat" title="Account XP">${icon("zap", 16)} <span id="topXp">0 XP</span></div>
          <button class="icon-button" id="notificationButton" aria-label="Notifications">${icon("bell")}</button>
          <button class="icon-button" id="themeButton" aria-label="Toggle colour theme">${icon("moon")}</button>
          <div class="profile-menu">
            <button class="avatar" id="profileButton" aria-label="Open profile menu">Q</button>
            <div class="profile-dropdown" id="profileDropdown">
              <a href="progress.html">${icon("chart-no-axes-combined")} Progress & achievements</a>
              <a href="settings.html">${icon("settings")} Settings</a>
              <button type="button" id="logoutButton">${icon("log-out")} Sign out</button>
            </div>
          </div>
        </div>
      </header>
      <nav class="mobile-nav" aria-label="Mobile navigation">
        <a class="${activePage === "dashboard" ? "active" : ""}" href="dashboard.html">${icon("layout-dashboard")}<span>Home</span></a>
        <a class="${activePage === "assistant" ? "active" : ""}" href="assistant.html">${icon("message-square-text")}<span>AI</span></a>
        <a class="${activePage === "documents" ? "active" : ""}" href="documents.html">${icon("files")}<span>Docs</span></a>
        <a class="${activePage === "planner" ? "active" : ""}" href="planner.html">${icon("calendar-days")}<span>Plan</span></a>
        <a class="${activePage === "progress" ? "active" : ""}" href="progress.html">${icon("chart-no-axes-combined")}<span>Progress</span></a>
      </nav>
    `);

    QurioAPI.getPlatformStatus()
      .then(status => {
        if (!status.permissions?.teacher) {
          document.querySelector('a.nav-link[href="classrooms.html"]')?.remove();
          document.querySelector('a.nav-link[href="admin.html"]')?.remove();
        } else if (!status.permissions?.admin) {
          document.querySelector('a.nav-link[href="admin.html"]')?.remove();
        }
      })
      .catch(() => {});

    const sidebar = document.getElementById("sidebar");
    const overlay = document.getElementById("sidebarOverlay");
    document.getElementById("menuButton").addEventListener("click", () => {
      sidebar.classList.add("open");
      overlay.classList.add("visible");
    });
    overlay.addEventListener("click", () => {
      sidebar.classList.remove("open");
      overlay.classList.remove("visible");
    });
    document.getElementById("sidebarToggle").addEventListener("click", () => {
      document.body.classList.toggle("sidebar-collapsed");
      localStorage.setItem("qurio-sidebar", document.body.classList.contains("sidebar-collapsed") ? "collapsed" : "expanded");
    });
    if (localStorage.getItem("qurio-sidebar") === "collapsed" && window.innerWidth > 820) document.body.classList.add("sidebar-collapsed");
    const profileButton = document.getElementById("profileButton");
    const profileDropdown = document.getElementById("profileDropdown");
    profileButton.addEventListener("click", event => {
      event.stopPropagation();
      profileDropdown.classList.toggle("open");
    });
    document.addEventListener("click", () => profileDropdown.classList.remove("open"));
    const logoutButton = document.getElementById("logoutButton");
    logoutButton.addEventListener("click", async () => {
      try {
        await QurioAPI.logout();
        window.location.href = "login.html";
      } catch (error) {
        toast(error.message || "Could not sign out", "error");
      }
    });
    document.getElementById("notificationButton").addEventListener("click", () => toast("No new notifications"));
    const search = document.getElementById("globalSearch");
    search.addEventListener("keydown", event => {
      if (event.key === "Enter") {
        const term = search.value.trim().toLowerCase();
        const routes = [
          ["document","documents"],["note","notes"],["quiz","quizzes"],["plan","planner"],
          ["task","planner"],["game","games"],["motivation","motivation"],["progress","progress"],["security","security"],
          ["flashcard","flashcards"],["mind map","mindmaps"],["learning path","learning"],
          ["exam","exams"],["coding","coding"],["career","career"]
        ];
        const match = routes.find(([key]) => term.includes(key));
        if (match) window.location.href = `${match[1]}.html`;
      }
    });
    setTheme(localStorage.getItem("qurio-theme") || "dark");
    document.getElementById("themeButton").addEventListener("click", async () => {
      const previous = document.documentElement.classList.contains("light-theme") ? "light" : "dark";
      const next = previous === "light" ? "dark" : "light";
      setTheme(next);
      try {
        const settings = await QurioAPI.updateSettings({ theme: next });
        setTheme(settings.theme);
      } catch (error) {
        setTheme(previous);
        toast(error.message, "error");
      }
    });
  }

  function checkBackend() {
    const el = document.getElementById("backendStatus");
    if (!el) return;
    QurioAPI.health()
      .then(() => {
        el.className = "backend-status online";
        el.innerHTML = '<span class="status-dot"></span><span>Backend connected</span>';
      })
      .catch(() => {
        el.className = "backend-status offline";
        el.innerHTML = '<span class="status-dot"></span><span>Backend unavailable</span>';
      });
  }

  function toast(message, type = "info") {
    let region = document.querySelector(".toast-region");
    if (!region) {
      region = document.createElement("div");
      region.className = "toast-region";
      region.setAttribute("role", "status");
      region.setAttribute("aria-live", "polite");
      region.setAttribute("aria-atomic", "true");
      document.body.appendChild(region);
    }
    const item = document.createElement("div");
    item.className = `toast ${type}`;
    item.setAttribute("role", "alert");
    item.innerHTML = `<span aria-hidden="true">${type === "success" ? icon("circle-check") : type === "error" ? icon("circle-alert") : icon("info")}</span><span>${escapeHtml(message)}</span>`;
    region.appendChild(item);
    setTimeout(() => item.remove(), 4500);
    // Also push to the dedicated screen-reader live region if present
    announce(message);
  }

  /**
   * Announce a message to screen readers via a visually-hidden live region.
   * The region is created once and reused.
   */
  function announce(message, priority = "polite") {
    let liveRegion = document.getElementById("qurio-sr-announcer");
    if (!liveRegion) {
      liveRegion = document.createElement("div");
      liveRegion.id = "qurio-sr-announcer";
      liveRegion.setAttribute("aria-live", priority);
      liveRegion.setAttribute("aria-atomic", "true");
      // Visually hidden but accessible to screen readers
      liveRegion.style.cssText =
        "position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;border:0;";
      document.body.appendChild(liveRegion);
    }
    // Clear then set so the same message triggers a re-announcement
    liveRegion.textContent = "";
    requestAnimationFrame(() => { liveRegion.textContent = message; });
  }

  function escapeHtml(value) {
    return String(value ?? "").replace(/[&<>"']/g, char => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#039;" }[char]));
  }

  function loading(text = "Loading...") {
    return `<div class="loading-state"><span class="spinner"></span><span>${escapeHtml(text)}</span></div>`;
  }

  function empty(iconName, title, message) {
    return `<div class="empty-state"><span class="empty-icon">${icon(iconName, 24)}</span><h3>${escapeHtml(title)}</h3><p>${escapeHtml(message)}</p></div>`;
  }

  function errorState(message) {
    return `<div class="error-state">${icon("cloud-off", 22)}<div><strong>Unable to load data</strong><p>${escapeHtml(message)}</p></div></div>`;
  }

  function init(activePage) {
    if (!document.querySelector(".skip-link")) {
      document.body.insertAdjacentHTML("afterbegin",
        '<a class="skip-link" href="#main-content">Skip to main content</a>');
    }
    const main = document.querySelector("main");
    if (main && !main.id) main.id = "main-content";
    renderPresentationMode();
    applyAccessibilityPreferences();
    if (activePage) renderShell(activePage);
    if (window.lucide) lucide.createIcons();
    checkBackend();
    if (activePage && activePage !== "settings") {
      QurioAPI.getSettings()
        .then(settings => setTheme(settings.theme))
        .catch(error => {
          if (activePage && error.status === 401) window.location.href = "login.html";
          else if (error.status !== 401 && navigator.onLine) toast(error.message, "error");
        });
    }
    QurioAPI.getAuthenticatedUser()
      .then(user => {
        const profile = user?.user || user;
        const name = profile?.name || profile?.full_name || profile?.username;
        if (name) {
          const avatar = document.getElementById("profileButton");
          if (avatar) avatar.textContent = name.trim().charAt(0).toUpperCase();
          const welcome = document.getElementById("welcomeTitle");
          if (welcome) {
            const hour = new Date().getHours();
            const greeting = hour < 12 ? "Good morning" : hour < 18 ? "Good afternoon" : "Good evening";
            welcome.textContent = `${greeting}, ${name.split(" ")[0]}`;
          }
        }
      })
      .catch(error => {
        if (activePage && error.status === 401) window.location.href = "login.html";
        else if (error.status !== 401 && navigator.onLine) toast(error.message, "error");
      });
    refreshProgress().catch(error => {
      if (activePage && error.status === 401) window.location.href = "login.html";
      else if (error.status !== 401 && navigator.onLine) toast(error.message, "error");
    });
  }

  async function refreshProgress() {
    const progress = await QurioAPI.getProgress();
      const streakEl = document.getElementById("topStreak");
      const xpEl = document.getElementById("topXp");
      if (streakEl) streakEl.textContent = String(progress.streak || 0);
      if (xpEl) xpEl.textContent = `${progress.xp || 0} XP`;
    return progress;
  }

  function setTheme(theme) {
    const isLight = theme === "light";
    document.documentElement.classList.toggle("light-theme", isLight);
    localStorage.setItem("qurio-theme", isLight ? "light" : "dark");
    const button = document.getElementById("themeButton");
    if (button) button.innerHTML = icon(isLight ? "sun" : "moon");
    if (window.lucide) lucide.createIcons();
  }

  function applyAccessibilityPreferences() {
    const textSize = localStorage.getItem("qurio-text-size");
    document.documentElement.style.fontSize = ["16px", "18px", "20px"].includes(textSize) ? textSize : "";
    document.documentElement.classList.toggle("qurio-high-contrast", localStorage.getItem("qurio-high-contrast") === "true");
    document.documentElement.classList.toggle("qurio-low-bandwidth", localStorage.getItem("qurio-low-bandwidth") === "true");
  }

  document.addEventListener("DOMContentLoaded", () => {
    renderPresentationMode();
    if ("serviceWorker" in navigator) {
      navigator.serviceWorker.register("./service-worker.js")
        .catch(error => console.error("Offline app shell registration failed.", error));
    }
  });

  return {
    init,
    refreshProgress,
    setTheme,
    setPresentationMode,
    getPresentationMode,
    applyAccessibilityPreferences,
    toast,
    announce,
    escapeHtml,
    loading,
    empty,
    errorState,
    icon
  };
})();
