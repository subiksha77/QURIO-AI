document.addEventListener("DOMContentLoaded", () => {
  QurioApp.init("security");
  Promise.allSettled([QurioAPI.getSecurityEvents(), QurioAPI.getTraces(), QurioAPI.getSessions()])
    .then(([eventsResult, tracesResult, sessionsResult]) => {
      const events = eventsResult.status === "fulfilled" ? eventsResult.value : null;
      const traces = tracesResult.status === "fulfilled" ? tracesResult.value : null;
      const sessions = sessionsResult.status === "fulfilled" ? sessionsResult.value : null;
      renderEvents(events);
      renderTimeline(traces);
      renderSessions(sessions);
    });

  function renderEvents(events) {
    const el = document.getElementById("securityEvents");
    if (eventsResultError(events)) { el.innerHTML = QurioApp.errorState("The security event endpoint is unavailable."); setCounts(null); return; }
    if (!events.length) { el.innerHTML = QurioApp.empty("shield-check", "No security events", "No suspicious or blocked activity has been reported by the backend."); setCounts([]); return; }
    setCounts(events);
    el.innerHTML = events.map(e => {
      const severity = (e.severity || e.level || "info").toLowerCase();
      const cls = severity === "critical" || severity === "high" || severity === "blocked" ? "badge-danger" : severity === "warning" || severity === "medium" ? "badge-warning" : "badge-info";
      return `<div class="list-row"><span class="file-icon">${QurioApp.icon("shield")}</span><div class="row-main"><strong>${QurioApp.escapeHtml(e.title || e.type || "Security event")}</strong><small>${QurioApp.escapeHtml(e.description || e.message || "")}</small></div><span class="badge ${cls}">${QurioApp.escapeHtml(severity)}</span></div>`;
    }).join("");
    lucide.createIcons();
  }

  function renderTimeline(traces) {
    const el = document.getElementById("agentTimeline");
    if (tracesResultError(traces)) { el.innerHTML = QurioApp.errorState("The agent trace endpoint is unavailable."); return; }
    if (!traces.length) { el.innerHTML = QurioApp.empty("workflow", "No agent activity", "Backend-provided execution traces will appear here."); return; }
    el.innerHTML = traces.map(t => {
      const status = (t.status || t.state || "pending").toLowerCase();
      const dot = status.includes("fail") || status.includes("error") ? "failed" : status.includes("warn") ? "warning" : status.includes("success") || status.includes("complete") ? "success" : "";
      const time = t.timestamp || t.created_at;
      const duration = t.duration_ms != null ? `${t.duration_ms} ms` : t.duration;
      return `<div class="trace-item"><span class="trace-dot ${dot}"></span><strong>${QurioApp.escapeHtml(t.agent_name || t.agent || "Agent")}</strong><p style="margin:4px 0;color:var(--muted)">${QurioApp.escapeHtml(t.description || t.event || t.message || "")}</p><div class="trace-meta"><span class="badge ${dot === "failed" ? "badge-danger" : dot === "warning" ? "badge-warning" : "badge-info"}">${QurioApp.escapeHtml(status)}</span>${time ? `<span>${QurioApp.escapeHtml(new Date(time).toLocaleString())}</span>` : ""}${duration ? `<span>${QurioApp.escapeHtml(duration)}</span>` : ""}</div></div>`;
    }).join("");
  }
  function renderSessions(sessions) {
    const el = document.getElementById("activeSessions");
    if (!sessions) { el.innerHTML = QurioApp.errorState("Session information is unavailable."); return; }
    if (!sessions.length) { el.innerHTML = QurioApp.empty("monitor", "No active sessions", "Sign in again to create a session."); return; }
    el.innerHTML = sessions.map(session => `<div class="list-row"><span class="file-icon">${QurioApp.icon(session.current ? "laptop" : "monitor")}</span><div class="row-main"><strong>${session.current ? "This session" : "Other session"}</strong><small>Last active ${QurioApp.escapeHtml(new Date(session.last_seen_at).toLocaleString())} · Expires ${QurioApp.escapeHtml(new Date(session.expires_at).toLocaleString())}</small></div><button class="btn btn-secondary" data-revoke-session="${QurioApp.escapeHtml(session.id)}">Revoke</button></div>`).join("");
    el.querySelectorAll("[data-revoke-session]").forEach(button => button.addEventListener("click", async () => {
      try {
        await QurioAPI.revokeSession(button.dataset.revokeSession);
        QurioApp.toast("Session revoked", "success");
        if (sessions.find(item => item.id === button.dataset.revokeSession)?.current) {
          window.location.href = "login.html";
          return;
        }
        const refreshed = await QurioAPI.getSessions();
        renderSessions(refreshed);
      } catch (error) { QurioApp.toast(error.message, "error"); }
    }));
    if (window.lucide) lucide.createIcons();
  }
  function setCounts(events) {
    document.getElementById("eventCount").textContent = events ? events.length : "—";
    if (!events) { document.getElementById("warningCount").textContent = "—"; document.getElementById("blockedCount").textContent = "—"; return; }
    document.getElementById("warningCount").textContent = events.filter(e => /warn|medium|high|critical/i.test(e.severity || e.level || "")).length;
    document.getElementById("blockedCount").textContent = events.filter(e => /block|deny|prevent/i.test(`${e.title || ""} ${e.type || ""} ${e.description || ""}`)).length;
  }
  function eventsResultError(value) { return value === null; }
  function tracesResultError(value) { return value === null; }
});
