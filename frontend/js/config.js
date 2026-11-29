const API_BASE_URL = "http://127.0.0.1:8000";

const API_ENDPOINTS = {
  health: "/api/health",
  documents: "/api/documents",
  uploadDocument: "/api/documents/upload",
  deleteDocument: "/api/documents",
  chat: "/api/agent/chat",
  traces: "/api/agent/traces",
  analyze: "/api/agent/analyze",
  notes: "/api/notes",
  generateNotes: "/api/notes/generate",
  tasks: "/api/tasks",
  generateQuiz: "/api/quizzes/generate",
  securityEvents: "/api/security/events",
  authRegister: "/api/auth/register",
  authLogin: "/api/auth/login",
  authLogout: "/api/auth/logout",
  authMe: "/api/auth/me",
  authForgotPassword: "/api/auth/forgot-password"
};
