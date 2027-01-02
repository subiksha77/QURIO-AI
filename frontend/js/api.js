window.QurioAPI = (() => {
  let csrfToken = "";
  let csrfRequest = null;

  function readCsrfCookie() {
    const cookie = document.cookie.split("; ").find(item => item.startsWith("qurio_csrf="));
    return cookie ? decodeURIComponent(cookie.slice("qurio_csrf=".length)) : "";
  }

  async function ensureCsrf() {
    if (csrfToken) return csrfToken;
    if (!csrfRequest) {
      csrfRequest = fetch(`${API_BASE_URL}${API_ENDPOINTS.authCsrf}`, {
        credentials: "include",
        cache: "no-store"
      }).then(async response => {
        if (!response.ok) throw new Error("Could not initialize a secure API session.");
        const data = await response.json();
        const token = data.csrf_token || readCsrfCookie();
        if (!token) throw new Error("Could not initialize a secure API session.");
        csrfToken = token;
        return token;
      }).finally(() => { csrfRequest = null; });
    }
    return csrfRequest;
  }

  function clearCsrf() {
    csrfToken = "";
    csrfRequest = null;
  }

  async function request(path, options = {}) {
    const method = (options.method || "GET").toUpperCase();
    const headers = { ...(options.headers || {}) };
    if (!["GET", "HEAD", "OPTIONS"].includes(method)) {
      headers["X-CSRF-Token"] = await ensureCsrf();
    }

    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 30000);
    const requestOptions = {
      ...options,
      method,
      headers,
      credentials: "include",
      signal: controller.signal
    };
    if (requestOptions.body && !(requestOptions.body instanceof FormData)) {
      headers["Content-Type"] = headers["Content-Type"] || "application/json";
    }

    try {
      const response = await fetch(`${API_BASE_URL}${path}`, requestOptions);
      if (options.responseType === "blob") {
        if (!response.ok) {
          const error = new Error(`Request failed (${response.status})`);
          error.status = response.status;
          throw error;
        }
        return await response.blob();
      }

      const contentType = response.headers.get("content-type") || "";
      const data = contentType.includes("application/json")
        ? await response.json()
        : await response.text().then(text => text ? { detail: text } : null);
      if (!response.ok) {
        if (response.status === 401 || response.status === 403) clearCsrf();
        const message = data?.detail || data?.message || `Request failed (${response.status})`;
        const error = new Error(typeof message === "string" ? message : "Request failed");
        error.status = response.status;
        error.data = data;
        throw error;
      }
      if (path === API_ENDPOINTS.authLogin || path === API_ENDPOINTS.authLogout) clearCsrf();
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
    throw new Error(`The backend returned an invalid list response${keys.length ? ` for ${keys.join("/")}` : ""}.`);
  };

  return {
    health: () => request(API_ENDPOINTS.health),
    listDocuments: async () => unwrapArray(await request(API_ENDPOINTS.documents), ["documents", "items"]),
    uploadDocument: formData => request(API_ENDPOINTS.uploadDocument, { method: "POST", body: formData }),
    downloadDocument: id => request(`${API_ENDPOINTS.documents}/${encodeURIComponent(id)}/download`, { responseType: "blob" }),
    deleteDocument: id => request(`${API_ENDPOINTS.documents}/${encodeURIComponent(id)}`, { method: "DELETE" }),
    analyzeDocument: (id, payload = {}) => request(`${API_ENDPOINTS.analyze}/${encodeURIComponent(id)}`, { method: "POST", body: JSON.stringify(payload) }),
    chat: payload => request(API_ENDPOINTS.chat, { method: "POST", body: JSON.stringify(payload) }),
    getChatHistory: () => request(API_ENDPOINTS.chatHistory),
    getTraces: async () => unwrapArray(await request(API_ENDPOINTS.traces), ["traces", "items", "tasks"]),
    getAIStatus: () => request("/api/ai/status"),
    getAgentCatalog: () => request("/api/agents/catalog"),
    explainBack: payload => request("/api/agent/explain-back", { method: "POST", body: JSON.stringify(payload) }),
    getLearningMistakes: () => request("/api/agent/mistakes"),
    listNotes: async search => unwrapArray(await request(`${API_ENDPOINTS.notes}${search ? `?search=${encodeURIComponent(search)}` : ""}`), ["notes", "items"]),
    getNote: id => request(`${API_ENDPOINTS.notes}/${encodeURIComponent(id)}`),
    createNote: payload => request(API_ENDPOINTS.notes, { method: "POST", body: JSON.stringify(payload) }),
    updateNote: (id, payload) => request(`${API_ENDPOINTS.notes}/${encodeURIComponent(id)}`, { method: "PUT", body: JSON.stringify(payload) }),
    deleteNote: id => request(`${API_ENDPOINTS.notes}/${encodeURIComponent(id)}`, { method: "DELETE" }),
    generateNotes: payload => request(API_ENDPOINTS.generateNotes, { method: "POST", body: JSON.stringify(payload) }),
    listTasks: async () => unwrapArray(await request(API_ENDPOINTS.tasks), ["tasks", "items"]),
    createTask: payload => request(API_ENDPOINTS.tasks, { method: "POST", body: JSON.stringify(payload) }),
    updateTask: (id, payload) => request(`${API_ENDPOINTS.tasks}/${encodeURIComponent(id)}`, { method: "PUT", body: JSON.stringify(payload) }),
    deleteTask: id => request(`${API_ENDPOINTS.tasks}/${encodeURIComponent(id)}`, { method: "DELETE" }),
    listQuizzes: async () => unwrapArray(await request(API_ENDPOINTS.quizzes), ["quizzes", "items"]),
    generateQuiz: payload => request(API_ENDPOINTS.generateQuiz, { method: "POST", body: JSON.stringify(payload) }),
    submitQuiz: (id, answers) => request(`${API_ENDPOINTS.quizzes}/${encodeURIComponent(id)}/submit`, { method: "POST", body: JSON.stringify({ answers }) }),
    getSecurityEvents: async () => unwrapArray(await request(API_ENDPOINTS.securityEvents), ["events", "items"]),
    getSessions: async () => unwrapArray(await request(API_ENDPOINTS.sessions), ["sessions", "items"]),
    revokeSession: id => request(`${API_ENDPOINTS.sessions}/${encodeURIComponent(id)}`, { method: "DELETE" }),
    getSettings: () => request(API_ENDPOINTS.settings),
    updateSettings: payload => request(API_ENDPOINTS.settings, { method: "PUT", body: JSON.stringify(payload) }),
    updateProfile: payload => request(API_ENDPOINTS.profile, { method: "PATCH", body: JSON.stringify(payload) }),
    getDashboard: () => request(API_ENDPOINTS.dashboard),
    getProgress: () => request(API_ENDPOINTS.progress),
    getProgressOverview: () => request(API_ENDPOINTS.progressOverview),
    getTopicProgress: () => request("/api/progress/topics"),
    getLearningGaps: () => request("/api/progress/gaps"),
    recordComprehensionAssessment: payload => request("/api/learning/assessments", { method: "POST", body: JSON.stringify(payload) }),
    listComprehensionAssessments: () => request("/api/learning/assessments"),
    listLearningPaths: () => request("/api/learning/paths"),
    createLearningPath: payload => request("/api/learning/paths", { method: "POST", body: JSON.stringify(payload) }),
    updateLearningMilestone: (pathId, milestoneId, completed) => request(`/api/learning/paths/${encodeURIComponent(pathId)}/milestones/${encodeURIComponent(milestoneId)}`, { method: "PUT", body: JSON.stringify({ completed }) }),
    listFlashcardDecks: () => request("/api/learning/flashcards/decks"),
    createFlashcardDeck: payload => request("/api/learning/flashcards/decks", { method: "POST", body: JSON.stringify(payload) }),
    getFlashcardDeck: deckId => request(`/api/learning/flashcards/decks/${encodeURIComponent(deckId)}/cards`),
    addFlashcard: (deckId, payload) => request(`/api/learning/flashcards/decks/${encodeURIComponent(deckId)}/cards`, { method: "POST", body: JSON.stringify(payload) }),
    reviewFlashcard: (cardId, rating) => request(`/api/learning/flashcards/cards/${encodeURIComponent(cardId)}/review`, { method: "POST", body: JSON.stringify({ rating }) }),
    listMindMaps: () => request("/api/learning/mindmaps"),
    createMindMap: payload => request("/api/learning/mindmaps", { method: "POST", body: JSON.stringify(payload) }),
    listExams: () => request("/api/exams"),
    createExam: payload => request("/api/exams", { method: "POST", body: JSON.stringify(payload) }),
    updateExamChapter: (examId, chapterId, payload) => request(`/api/exams/${encodeURIComponent(examId)}/chapters/${encodeURIComponent(chapterId)}`, { method: "PUT", body: JSON.stringify(payload) }),
    listCodingChallenges: () => request("/api/coding/challenges"),
    submitCodingAttempt: payload => request("/api/coding/attempts", { method: "POST", body: JSON.stringify(payload) }),
    listCodingAttempts: () => request("/api/coding/attempts"),
    getCareerProfile: () => request("/api/career/profile"),
    saveCareerProfile: payload => request("/api/career/profile", { method: "PUT", body: JSON.stringify(payload) }),
    getLearningTwin: () => request("/api/twin"),
    recordLearningTwinFeedback: payload => request("/api/twin/feedback", { method: "POST", body: JSON.stringify(payload) }),
    listStudyRooms: () => request("/api/study-rooms"),
    createStudyRoom: payload => request("/api/study-rooms", { method: "POST", body: JSON.stringify(payload) }),
    joinStudyRoom: inviteCode => request("/api/study-rooms/join", { method: "POST", body: JSON.stringify({ invite_code: inviteCode }) }),
    getStudyRoom: roomId => request(`/api/study-rooms/${encodeURIComponent(roomId)}`),
    sendStudyRoomMessage: (roomId, content) => request(`/api/study-rooms/${encodeURIComponent(roomId)}/messages`, { method: "POST", body: JSON.stringify({ content }) }),
    endStudyRoom: roomId => request(`/api/study-rooms/${encodeURIComponent(roomId)}/end`, { method: "POST" }),
    listCommunityQuestions: () => request("/api/community/questions"),
    createCommunityQuestion: payload => request("/api/community/questions", { method: "POST", body: JSON.stringify(payload) }),
    reportCommunityQuestion: questionId => request(`/api/community/questions/${encodeURIComponent(questionId)}/report`, { method: "POST" }),
    getPlatformStatus: () => request("/api/platform/status"),
    listClassrooms: () => request("/api/classrooms"),
    createClassroom: payload => request("/api/classrooms", { method: "POST", body: JSON.stringify(payload) }),
    addClassroomMember: (classroomId, email) => request(`/api/classrooms/${encodeURIComponent(classroomId)}/members`, { method: "POST", body: JSON.stringify({ email }) }),
    createClassroomAssignment: (classroomId, payload) => request(`/api/classrooms/${encodeURIComponent(classroomId)}/assignments`, { method: "POST", body: JSON.stringify(payload) }),
    getAdminSummary: () => request("/api/admin/summary"),
    getOfflineLessons: async () => unwrapArray(await request("/api/offline/lessons"), ["lessons"]),
    syncOfflineLessons: lessons => request("/api/offline/lessons/sync", { method: "POST", body: JSON.stringify({ lessons }) }),
    deleteOfflineLesson: clientId => request(`/api/offline/lessons/${encodeURIComponent(clientId)}`, { method: "DELETE" }),
    getDailyMotivation: () => request(API_ENDPOINTS.motivation),
    register: payload => request(API_ENDPOINTS.authRegister, { method: "POST", body: JSON.stringify(payload) }),
    login: payload => request(API_ENDPOINTS.authLogin, { method: "POST", body: JSON.stringify(payload) }),
    logout: () => request(API_ENDPOINTS.authLogout, { method: "POST" }),
    getAuthenticatedUser: () => request(API_ENDPOINTS.authMe),
    exportAccount: () => request("/api/auth/export", { responseType: "blob" }),
    deleteAccount: () => request("/api/auth/account", { method: "DELETE" }),
    forgotPassword: payload => request(API_ENDPOINTS.authForgotPassword, { method: "POST", body: JSON.stringify(payload) }),
    resetPassword: payload => request(API_ENDPOINTS.authResetPassword, { method: "POST", body: JSON.stringify(payload) }),
    startGame: payload => request(API_ENDPOINTS.gameSessions, { method: "POST", body: JSON.stringify(payload) }),
    flipGameCard: (id, cardIndex) => request(`${API_ENDPOINTS.gameSessions}/${encodeURIComponent(id)}/flip`, { method: "POST", body: JSON.stringify({ card_index: cardIndex }) }),
    startFocusTimer: id => request(`${API_ENDPOINTS.gameSessions}/${encodeURIComponent(id)}/start`, { method: "POST" }),
    pauseFocusTimer: id => request(`${API_ENDPOINTS.gameSessions}/${encodeURIComponent(id)}/pause`, { method: "POST" }),
    resetFocusTimer: id => request(`${API_ENDPOINTS.gameSessions}/${encodeURIComponent(id)}/reset`, { method: "POST" }),
    completeGame: (id, payload) => request(`${API_ENDPOINTS.gameSessions}/${encodeURIComponent(id)}/complete`, { method: "POST", body: JSON.stringify(payload) }),
    submitPuzzle: (id, payload) => request(`${API_ENDPOINTS.gameSessions}/${encodeURIComponent(id)}/puzzle-submit`, { method: "POST", body: JSON.stringify(payload) })
  };
})();
