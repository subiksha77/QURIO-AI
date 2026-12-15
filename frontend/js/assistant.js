document.addEventListener("DOMContentLoaded", () => {
  QurioApp.init("assistant");
  const messages = document.getElementById("chatMessages");
  const form = document.getElementById("chatForm");
  const input = document.getElementById("chatInput");
  const select = document.getElementById("documentSelect");
  let history = [];
  let conversationId = null;

  renderEmpty();
  loadHistory();
  loadDocuments();
  renderSuggestions();
  document.getElementById("clearChat").addEventListener("click", () => {
    history = [];
    conversationId = null;
    renderEmpty();
    QurioApp.toast("Conversation cleared");
  });
  input.addEventListener("keydown", event => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      form.requestSubmit();
    }
  });
  form.addEventListener("submit", sendMessage);

  async function loadDocuments() {
    try {
      const documents = await QurioAPI.listDocuments();
      select.innerHTML = '<option value="">All uploaded documents</option>' + documents.map(document =>
        `<option value="${QurioApp.escapeHtml(document.id)}">${QurioApp.escapeHtml(document.filename || document.name || "Document")}</option>`
      ).join("");
    } catch {
      document.getElementById("chatStatus").textContent = "Document selection unavailable";
    }
  }

  async function loadHistory() {
    try {
      const result = await QurioAPI.getChatHistory();
      const saved = result.messages || [];
      if (!saved.length) return;
      conversationId = saved[saved.length - 1].conversation_id;
      history = saved.filter(item => item.conversation_id === conversationId)
        .map(item => ({ role: item.role, content: item.content }));
      messages.innerHTML = "";
      history.forEach(item => appendMessage(item.role, item.content));
    } catch (error) {
      if (error.status !== 401) QurioApp.toast(error.message, "error");
    }
  }

  function renderEmpty() {
    messages.innerHTML = QurioApp.empty("message-circle", "Start a study conversation", "Ask a question grounded in your uploaded documents.");
  }

  function renderSuggestions() {
    const suggestions = ["Summarise the key ideas", "Explain the most difficult concept", "What should I revise first?", "Create practice questions"];
    document.getElementById("suggestions").innerHTML = suggestions.map(text =>
      `<button class="quick-action suggestion" data-question="${QurioApp.escapeHtml(text)}">${QurioApp.escapeHtml(text)}</button>`
    ).join("");
    document.querySelectorAll("[data-question]").forEach(button =>
      button.addEventListener("click", () => {
        input.value = button.dataset.question;
        form.requestSubmit();
      })
    );
  }

  async function sendMessage(event) {
    event.preventDefault();
    const text = input.value.trim();
    if (!text) {
      QurioApp.toast("Enter a question first", "error");
      return;
    }
    const previousHistory = history.slice();
    appendMessage("user", text);
    input.value = "";
    const typing = appendTyping();
    document.getElementById("chatStatus").textContent = "Waiting for response";
    try {
      const response = await QurioAPI.chat({
        message: text,
        document_id: select.value || null,
        history: previousHistory,
        conversation_id: conversationId
      });
      typing.remove();
      const answer = response?.answer || response?.response || response?.message;
      if (typeof answer !== "string") throw new Error("The backend returned no valid assistant response.");
      appendMessage("assistant", answer, response?.sources || response?.references || []);
      history.push({ role: "user", content: text }, { role: "assistant", content: answer });
      conversationId = response?.conversation_id || conversationId;
      document.getElementById("chatStatus").textContent = "Response delivered";
    } catch (error) {
      typing.remove();
      history = previousHistory;
      appendMessage("assistant", `${error.message} You can retry your message.`, [], true);
      document.getElementById("chatStatus").textContent = "Connection unavailable";
      QurioApp.toast(error.message, "error");
    }
  }

  function appendMessage(role, content, sources = [], isError = false) {
    if (messages.querySelector(".empty-state")) messages.innerHTML = "";
    const item = document.createElement("div");
    item.className = `message ${role}`;
    const avatar = role === "assistant" ? `<span class="message-avatar">${QurioApp.icon("sparkles")}</span>` : "";
    const sourceHtml = sources.length
      ? `<div class="source-list">${sources.map(source => `<span class="source-chip">${QurioApp.escapeHtml(source.filename || source.title || source.name || String(source))}</span>`).join("")}</div>`
      : "";
    item.innerHTML = `${avatar}<div class="message-bubble${isError ? " error-state" : ""}" style="${isError ? "min-height:auto" : ""}">${QurioApp.escapeHtml(content)}${sourceHtml}</div>`;
    messages.appendChild(item);
    messages.scrollTop = messages.scrollHeight;
    if (window.lucide) lucide.createIcons();
  }

  function appendTyping() {
    if (messages.querySelector(".empty-state")) messages.innerHTML = "";
    const item = document.createElement("div");
    item.className = "message assistant";
    item.innerHTML = `<span class="message-avatar">${QurioApp.icon("sparkles")}</span><div class="message-bubble typing"><span></span><span></span><span></span></div>`;
    messages.appendChild(item);
    messages.scrollTop = messages.scrollHeight;
    if (window.lucide) lucide.createIcons();
    return item;
  }
});
