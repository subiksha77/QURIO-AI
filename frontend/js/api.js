window.QurioAPI = (() => {
  let csrfRequest;

  function readCsrfCookie() {
    const cookie = document.cookie.split("; ").find(item => item.startsWith("qurio_csrf="));
    return cookie ? decodeURIComponent(cookie.slice("qurio_csrf=".length)) : "";
  }

  async function ensureCsrf() {
    csrfRequest ||= fetch(`${API_BASE_URL}/api/auth/csrf`, {
      credentials: "include",
      cache: "no-store"
    })
      .then(async response => {
        if (!response.ok) throw new Error("Could not initialize a secure API session.");
        const data = await response.json();
        const token = data.csrf_token || readCsrfCookie();
        if (!token) throw new Error("Could not initialize a secure API session.");
        return token;
      })
      .finally(() => { csrfRequest = null; });
    return csrfRequest;
  }

  async function request(path, options = {}) {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 30000);
    const headers = { ...(options.headers || {}) };
    try {
      const method = (options.method || "GET").toUpperCase();
      if (!["GET", "HEAD", "OPTIONS"].includes(method)) {
        headers["X-CSRF-Token"] = await ensureCsrf();
      }
      const requestOptions = { ...options, headers, credentials: "include", signal: controller.signal };
      if (requestOptions.body && !(requestOptions.body instanceof FormData)) {
        headers["Content-Type"] = headers["Content-Type"] || "application/json";
      }

      const response = await fetch(`${API_BASE_URL}${path}`, requestOptions);
      let data = null;
      const contentType = response.headers.get("content-type") || "";
      if (options.responseType === "blob") {
        if (!response.ok) {
          const error = new Error(`Request failed (${response.status})`);
          error.status = response.status;
          throw error;
        }
        return await response.blob();
      }
      if (contentType.includes("application/json")) {
        data = await response.json();
      } else {
        const text = await response.text();
        data = text ? { detail: text } : null;
      }

      if (!response.ok) {
        const message = data?.detail || data?.message || `Request failed (${response.status})`;
        const error = new Error(typeof message === "string" ? message : "Request failed");
        error.status = response.status;
        error.data = data;
        throw error;
      }
      return data;
    } catch (error) {
      if (error.name === "AbortError") throw new Error("The request timed out.");
      if (error instanceof TypeError) throw new Error("Cannot connect to the QURIO AI backend.");
      throw error;
    } finally {
      clearTimeout(timeout);
    }
  }

  const unwrapArray = (data, keys = []) => {
    if (Array.isArray(data)) return data;
    for (const key of keys) {
      if (Array.isArray(data?.[key])) return data[key];
    }
    return [];
  };

  return {
    health: () => request(API_ENDPOINTS.health),
    listDocuments: async () => unwrapArray(await request(API_ENDPOINTS.documents), ["documents", "items"]),
    uploadDocument: (formData) => request(API_ENDPOINTS.uploadDocument, { method: "POST", body: formData }),
    deleteDocument: (id) => request(`${API_ENDPOINTS.deleteDocument}/${encodeURIComponent(id)}`, { method: "DELETE" }),
    analyzeDocument: (id, payload = {}) => request(`${API_ENDPOINTS.analyze}/${encodeURIComponent(id)}`, { method: "POST", body: JSON.stringify(payload) }),
    chat: (payload) => request(API_ENDPOINTS.chat, { method: "POST", body: JSON.stringify(payload) }),
    getChatHistory: () => request(API_ENDPOINTS.chatHistory),
    getTraces: async () => unwrapArray(await request(API_ENDPOINTS.traces), ["traces", "events", "items"]),
    listNotes: async search => unwrapArray(await request(`${API_ENDPOINTS.notes}${search ? `?search=${encodeURIComponent(search)}` : ""}`), ["notes", "items"]),
    generateNotes: (payload) => request(API_ENDPOINTS.generateNotes, { method: "POST", body: JSON.stringify(payload) }),
    listTasks: async () => unwrapArray(await request(API_ENDPOINTS.tasks), ["tasks", "items"]),
    createTask: (payload) => request(API_ENDPOINTS.tasks, { method: "POST", body: JSON.stringify(payload) }),
    updateTask: (id, payload) => request(`${API_ENDPOINTS.tasks}/${encodeURIComponent(id)}`, { method: "PUT", body: JSON.stringify(payload) }),
    deleteTask: (id) => request(`${API_ENDPOINTS.tasks}/${encodeURIComponent(id)}`, { method: "DELETE" }),
    generateQuiz: (payload) => request(API_ENDPOINTS.generateQuiz, { method: "POST", body: JSON.stringify(payload) }),
    getSecurityEvents: async () => unwrapArray(await request(API_ENDPOINTS.securityEvents), ["events", "items"]),
    getSessions: async () => unwrapArray(await request(API_ENDPOINTS.sessions), ["sessions"]),
    revokeSession: id => request(`${API_ENDPOINTS.sessions}/${encodeURIComponent(id)}`, { method: "DELETE" }),
    getSettings: () => request(API_ENDPOINTS.settings),
    updateSettings: payload => request(API_ENDPOINTS.settings, { method: "PUT", body: JSON.stringify(payload) }),
    updateProfile: payload => request(API_ENDPOINTS.profile, { method: "PATCH", body: JSON.stringify(payload) }),
    getDashboard: () => request(API_ENDPOINTS.dashboard),
    getProgress: () => request(API_ENDPOINTS.progress),
    getDailyMotivation: () => request(API_ENDPOINTS.motivation),
    downloadDocument: id => request(`${API_ENDPOINTS.documents}/${encodeURIComponent(id)}/download`, { responseType: "blob" }),
    getNote: id => request(`${API_ENDPOINTS.notes}/${encodeURIComponent(id)}`),
    createNote: payload => request(API_ENDPOINTS.notes, { method: "POST", body: JSON.stringify(payload) }),
    updateNote: (id, payload) => request(`${API_ENDPOINTS.notes}/${encodeURIComponent(id)}`, { method: "PUT", body: JSON.stringify(payload) }),
    deleteNote: id => request(`${API_ENDPOINTS.notes}/${encodeURIComponent(id)}`, { method: "DELETE" }),
    register: payload => request(API_ENDPOINTS.authRegister, { method: "POST", body: JSON.stringify(payload) }),
    login: payload => request(API_ENDPOINTS.authLogin, { method: "POST", body: JSON.stringify(payload) }),
    logout: () => request(API_ENDPOINTS.authLogout, { method: "POST" }),
    getAuthenticatedUser: () => request(API_ENDPOINTS.authMe),
    forgotPassword: payload => request(API_ENDPOINTS.authForgotPassword, { method: "POST", body: JSON.stringify(payload) }),
    resetPassword: payload => request(API_ENDPOINTS.authResetPassword, { method: "POST", body: JSON.stringify(payload) }),
    submitQuiz: (id, payload) => request(`${API_ENDPOINTS.quizzes}/${encodeURIComponent(id)}/submit`, { method: "POST", body: JSON.stringify(payload) }),
    startGame: payload => request(API_ENDPOINTS.gameSessions, { method: "POST", body: JSON.stringify(payload) }),
    completeGame: (id, payload) => request(`${API_ENDPOINTS.gameSessions}/${encodeURIComponent(id)}/complete`, { method: "POST", body: JSON.stringify(payload) }),
    flipGameCard: (id, cardIndex) => request(`${API_ENDPOINTS.gameSessions}/${encodeURIComponent(id)}/flip`, { method: "POST", body: JSON.stringify({ card_index: cardIndex }) }),
    startFocusTimer: id => request(`${API_ENDPOINTS.gameSessions}/${encodeURIComponent(id)}/start`, { method: "POST" }),
  };
})();
