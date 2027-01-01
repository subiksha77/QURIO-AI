const API_BASE_URL = window.QURIO_API_BASE_URL || (
  window.location.hostname === "127.0.0.1"
    ? "http://127.0.0.1:8000"
    : "http://localhost:8000"
);

window.QURIO_PRESENTATION_MODES = {
  standard: "Standard",
  ghci27: "GHCI 27 Demo",
  aws_winter_league: "AWS Winter League Demo"
};
const configuredPresentationMode = window.QURIO_DEFAULT_PRESENTATION_MODE || "standard";
const storedPresentationMode = localStorage.getItem("qurio-presentation-mode");
window.QURIO_PRESENTATION_MODE = Object.prototype.hasOwnProperty.call(
  window.QURIO_PRESENTATION_MODES,
  storedPresentationMode || configuredPresentationMode
) ? storedPresentationMode || configuredPresentationMode : "standard";

const API_ENDPOINTS = {
  health: "/api/health",
  documents: "/api/documents",
  uploadDocument: "/api/documents/upload",
  chat: "/api/agent/chat",
  chatHistory: "/api/agent/history",
  traces: "/api/agents/tasks",
  analyze: "/api/agent/analyze",
  notes: "/api/notes",
  generateNotes: "/api/notes/generate",
  tasks: "/api/planner/tasks",
  generateQuiz: "/api/quizzes/generate",
  quizzes: "/api/quizzes",
  quizHistory: "/api/quizzes/history",
  securityEvents: "/api/security/events",
  sessions: "/api/security/sessions",
  settings: "/api/settings",
  profile: "/api/auth/profile",
  dashboard: "/api/dashboard",
  progress: "/api/progress",
  progressOverview: "/api/progress/overview",
  progressTopics: "/api/progress/topics",
  progressGaps: "/api/progress/gaps",
  motivation: "/api/motivation/daily",
  gameSessions: "/api/games/sessions",
  authRegister: "/api/auth/register",
  authLogin: "/api/auth/login",
  authLogout: "/api/auth/logout",
  authMe: "/api/auth/me",
  authCsrf: "/api/auth/csrf",
  authForgotPassword: "/api/auth/forgot-password",
  authResetPassword: "/api/auth/reset-password"
};
