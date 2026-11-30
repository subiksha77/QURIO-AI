window.QurioAPI = (() => {
  let csrfToken = null;
  let csrfTokenRequest = null;

  async function request(path, options = {}) {
    const method = (options.method || "GET").toUpperCase();
    const headers = { ...(options.headers || {}) };
    if (!["GET", "HEAD", "OPTIONS"].includes(method)) {
      headers["X-CSRF-Token"] = await getCsrfToken();
    }

    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 30000);
    const requestOptions = { ...options, method, headers, credentials: "include", signal: controller.signal };

    if (requestOptions.body && !(requestOptions.body instanceof FormData)) {
      headers["Content-Type"] = headers["Content-Type"] || "application/json";
    }

    try {
      const response = await fetch(`${API_BASE_URL}${path}`, requestOptions);
      let data = null;
      const contentType = response.headers.get("content-type") || "";
      if (contentType.includes("application/json")) {
        data = await response.json();
      } else {
        const text = await response.text();
        data = text ? { detail: text } : null;
      }

      if (!response.ok) {
        if (response.status === 401 || response.status === 403) csrfToken = null;
        const message = data?.detail || data?.message || `Request failed (${response.status})`;
        const error = new Error(typeof message === "string" ? message : "Request failed");
        error.status = response.status;
        error.data = data;
        throw error;
      }
      if (path === API_ENDPOINTS.authLogin || path === API_ENDPOINTS.authLogout) csrfToken = null;
      return data;
    } catch (error) {
      if (error.name === "AbortError") throw new Error("The request timed out.");
      if (error instanceof TypeError) throw new Error("Cannot connect to the QURIO AI backend.");
      throw error;
    } finally {
      clearTimeout(timeout);
    }
  }

  function getCsrfToken() {
    if (csrfToken) return Promise.resolve(csrfToken);
    if (!csrfTokenRequest) {
      csrfTokenRequest = request(API_ENDPOINTS.authCsrf)
        .then(data => {
          if (typeof data?.csrf_token !== "string" || !data.csrf_token) {
            throw new Error("The backend did not return a valid CSRF token.");
          }
          csrfToken = data.csrf_token;
          return csrfToken;
        })
        .finally(() => { csrfTokenRequest = null; });
    }
    return csrfTokenRequest;
  }

  const unwrapArray = (data, keys = []) => {
    if (Array.isArray(data)) return data;
    for (const key of keys) {
      if (Array.isArray(data?.[key])) return data[key];
    }
    throw new Error(`The backend returned an invalid list response${keys.length ? ` for ${keys.join("/")}` : ""}.`);
  };

  return {
    health: () => request(API_ENDPOINTS.health),
    listDocuments: async () => unwrapArray(await request(API_ENDPOINTS.documents), ["documents", "items"]),
    uploadDocument: (formData) => request(API_ENDPOINTS.uploadDocument, { method: "POST", body: formData }),
    deleteDocument: (id) => request(`${API_ENDPOINTS.deleteDocument}/${encodeURIComponent(id)}`, { method: "DELETE" }),
    analyzeDocument: (id, payload = {}) => request(`${API_ENDPOINTS.analyze}/${encodeURIComponent(id)}`, { method: "POST", body: JSON.stringify(payload) }),
    chat: (payload) => request(API_ENDPOINTS.chat, { method: "POST", body: JSON.stringify(payload) }),
    getTraces: async () => unwrapArray(await request(API_ENDPOINTS.traces), ["tasks", "traces", "events", "items"]),
    getAgentTaskTrace: id => request(`${API_ENDPOINTS.agentTasks}/${encodeURIComponent(id)}/trace`),
    listNotes: async () => unwrapArray(await request(API_ENDPOINTS.notes), ["notes", "items"]),
    generateNotes: (payload) => request(API_ENDPOINTS.generateNotes, { method: "POST", body: JSON.stringify(payload) }),
    listTasks: async () => unwrapArray(await request(API_ENDPOINTS.tasks), ["tasks", "items"]),
    listQuizzes: async () => unwrapArray(await request(API_ENDPOINTS.quizzes), ["quizzes", "items"]),
    createTask: (payload) => request(API_ENDPOINTS.tasks, { method: "POST", body: JSON.stringify(payload) }),
    updateTask: (id, payload) => request(`${API_ENDPOINTS.tasks}/${encodeURIComponent(id)}`, { method: "PUT", body: JSON.stringify(payload) }),
    deleteTask: (id) => request(`${API_ENDPOINTS.tasks}/${encodeURIComponent(id)}`, { method: "DELETE" }),
    generateQuiz: (payload) => request(API_ENDPOINTS.generateQuiz, { method: "POST", body: JSON.stringify(payload) }),
    submitQuiz: (id, answers) => request(`${API_ENDPOINTS.quizzes}/${encodeURIComponent(id)}/submit`, { method: "POST", body: JSON.stringify({ answers }) }),
    getSecurityEvents: async () => unwrapArray(await request(API_ENDPOINTS.securityEvents), ["events", "items"]),
    getSecuritySummary: () => request(API_ENDPOINTS.securitySummary),
    getSettings: () => request(API_ENDPOINTS.settings),
    updateSettings: payload => request(API_ENDPOINTS.settings, { method: "PUT", body: JSON.stringify(payload) }),
    getProgressOverview: () => request(API_ENDPOINTS.progressOverview),
    getProgressStreak: () => request(API_ENDPOINTS.progressStreak),
    getProgressAchievements: async () => unwrapArray(await request(API_ENDPOINTS.progressAchievements), ["achievements", "items"]),
    getProgressActivity: async () => unwrapArray(await request(API_ENDPOINTS.progressActivity), ["activity", "items"]),
    getDailyMotivation: () => request(API_ENDPOINTS.motivationDaily),
    checkIn: () => request(API_ENDPOINTS.motivationCheckIn, { method: "POST" }),
    completeChallenge: challengeId => request(API_ENDPOINTS.motivationChallenge, { method: "POST", body: JSON.stringify({ challenge_id: challengeId }) }),
    createGameSession: gameType => request(API_ENDPOINTS.gameSessions, { method: "POST", body: JSON.stringify({ game_type: gameType }) }),
    submitGameSession: (id, payload) => request(`${API_ENDPOINTS.gameSessions}/${encodeURIComponent(id)}/submit`, { method: "POST", body: JSON.stringify(payload) }),
    listGameSessions: () => request(API_ENDPOINTS.gameSessions),
    register: payload => request(API_ENDPOINTS.authRegister, { method: "POST", body: JSON.stringify(payload) }),
    login: payload => request(API_ENDPOINTS.authLogin, { method: "POST", body: JSON.stringify(payload) }),
    logout: () => request(API_ENDPOINTS.authLogout, { method: "POST" }),
    getAuthenticatedUser: () => request(API_ENDPOINTS.authMe),
    forgotPassword: payload => request(API_ENDPOINTS.authForgotPassword, { method: "POST", body: JSON.stringify(payload) }),
    resetPassword: payload => request(API_ENDPOINTS.authResetPassword, { method: "POST", body: JSON.stringify(payload) }),
  };
})();
