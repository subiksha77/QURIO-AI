window.QurioAPI = (() => {
  async function request(path, options = {}) {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 30000);
    const headers = { ...(options.headers || {}) };
    const requestOptions = { ...options, headers, credentials: "include", signal: controller.signal };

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
    getTraces: async () => unwrapArray(await request(API_ENDPOINTS.traces), ["traces", "events", "items"]),
    listNotes: async () => unwrapArray(await request(API_ENDPOINTS.notes), ["notes", "items"]),
    generateNotes: (payload) => request(API_ENDPOINTS.generateNotes, { method: "POST", body: JSON.stringify(payload) }),
    listTasks: async () => unwrapArray(await request(API_ENDPOINTS.tasks), ["tasks", "items"]),
    createTask: (payload) => request(API_ENDPOINTS.tasks, { method: "POST", body: JSON.stringify(payload) }),
    updateTask: (id, payload) => request(`${API_ENDPOINTS.tasks}/${encodeURIComponent(id)}`, { method: "PUT", body: JSON.stringify(payload) }),
    deleteTask: (id) => request(`${API_ENDPOINTS.tasks}/${encodeURIComponent(id)}`, { method: "DELETE" }),
    generateQuiz: (payload) => request(API_ENDPOINTS.generateQuiz, { method: "POST", body: JSON.stringify(payload) }),
    getSecurityEvents: async () => unwrapArray(await request(API_ENDPOINTS.securityEvents), ["events", "items"]),
    register: payload => request(API_ENDPOINTS.authRegister, { method: "POST", body: JSON.stringify(payload) }),
    login: payload => request(API_ENDPOINTS.authLogin, { method: "POST", body: JSON.stringify(payload) }),
    logout: () => request(API_ENDPOINTS.authLogout, { method: "POST" }),
    getAuthenticatedUser: () => request(API_ENDPOINTS.authMe),
    forgotPassword: payload => request(API_ENDPOINTS.authForgotPassword, { method: "POST", body: JSON.stringify(payload) }),
  };
})();
