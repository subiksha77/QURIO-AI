document.addEventListener("DOMContentLoaded", () => {
  QurioApp.init("assistant");
  const messages = document.getElementById("chatMessages");
  const form = document.getElementById("chatForm");
  const input = document.getElementById("chatInput");
  const select = document.getElementById("documentSelect");
  let history = [];
  let conversationId = null;
  const learningPreferences = setupLearningControls();

  QurioAPI.getSettings().then(settings => {
    const languageSelect = document.getElementById("responseLanguage");
    const levelSelect = document.getElementById("learnerLevel");
    const textSizeSelect = document.getElementById("learningTextSize");
    const contrastToggle = document.getElementById("highContrast");
    const bandwidthToggle = document.getElementById("lowBandwidth");
    if (languageSelect && settings.language) {
      languageSelect.value = settings.language;
      localStorage.setItem("qurio-response-language", settings.language);
    }
    if (levelSelect && settings.learner_level) {
      levelSelect.value = settings.learner_level;
      localStorage.setItem("qurio-learner-level", settings.learner_level);
    }
    if (textSizeSelect) textSizeSelect.value = settings.text_size || "16px";
    if (contrastToggle) contrastToggle.checked = settings.high_contrast === true;
    if (bandwidthToggle) bandwidthToggle.checked = settings.low_bandwidth === true;
    QurioApp.applyAccessibilityPreferences();
  }).catch(() => {});

  window.QurioOfflineLessons.init();
  QurioAPI.getAIStatus().then(status => {
    if (!status.configured) {
      document.getElementById("chatStatus").textContent =
        "Local mode: AI provider not configured";
    }
  }).catch(() => {});
  renderEmpty();
  if (!learningPreferences.lowBandwidth.checked) loadHistory();
  loadDocuments();
  renderSuggestions();
  document.getElementById("clearChat").addEventListener("click", () => {
    history = [];
    conversationId = null;
    if (window.speechSynthesis) window.speechSynthesis.cancel();
    renderEmpty();
    QurioApp.toast("Conversation cleared");
  });
  const explainBackForm = document.getElementById("explainBackForm");
  if (explainBackForm) {
    explainBackForm.addEventListener("submit", async event => {
      event.preventDefault();
      const result = document.getElementById("explainBackResult");
      const submit = explainBackForm.querySelector("button[type='submit']");
      submit.disabled = true;
      try {
        const evaluation = await QurioAPI.explainBack({
          document_id: select.value || null,
          prompt: document.getElementById("explainPrompt").value.trim(),
          explanation: document.getElementById("explainText").value.trim()
        });
        const missing = evaluation.missing_terms?.length
          ? `<p><strong>Missing terms:</strong> ${evaluation.missing_terms.map(QurioApp.escapeHtml).join(", ")}</p>`
          : "";
        result.innerHTML = `<div class="badge badge-${evaluation.score >= 80 ? "success" : "warning"}">${evaluation.score}% understanding</div><p style="color:var(--muted);margin-bottom:0">${QurioApp.escapeHtml(evaluation.feedback)}</p>${missing}`;
        QurioApp.toast("Explain-back evaluation complete", evaluation.score >= 80 ? "success" : "info");
      } catch (error) {
        result.innerHTML = QurioApp.errorState(error.message);
      } finally {
        submit.disabled = false;
      }
    });
  }
  input.addEventListener("keydown", event => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      form.requestSubmit();
    }
  });
  form.addEventListener("submit", sendMessage);
  messages.setAttribute("role", "log");
  messages.setAttribute("aria-live", "polite");
  messages.setAttribute("aria-relevant", "additions text");
  document.getElementById("chatStatus").setAttribute("aria-live", "polite");

  function setupLearningControls() {
    const header = document.querySelector(".chat-header");
    const controls = document.createElement("div");
    controls.className = "learning-tools";
    controls.setAttribute("role", "group");
    controls.setAttribute("aria-label", "Learning and accessibility settings");
    controls.innerHTML = `
      <label>Response language
        <select id="responseLanguage" aria-label="Response language">
          <option value="en">English</option><option value="ta">Tamil</option><option value="hi">Hindi</option>
        </select>
      </label>
      <label>Explanation level
        <select id="learnerLevel" aria-label="Explanation level">
          <option value="beginner">Beginner</option><option value="intermediate">Intermediate</option><option value="advanced">Advanced</option>
        </select>
      </label>
      <label>Tutor mode
        <select id="tutorMode" aria-label="Tutor mode">
          <option value="personal_tutor">Personal tutor</option>
          <option value="teacher">Teacher</option>
          <option value="socratic">Socratic</option>
          <option value="examples">Worked examples</option>
          <option value="simplifier">Simplify</option>
          <option value="compare">Compare concepts</option>
          <option value="exam">Exam coach</option>
        </select>
      </label>
      <label>Text size
        <select id="learningTextSize" aria-label="Text size">
          <option value="16px">Standard</option><option value="18px">Large</option><option value="20px">Largest</option>
        </select>
      </label>
      <label class="learning-toggle"><input id="highContrast" type="checkbox"> High contrast</label>
      <label class="learning-toggle"><input id="lowBandwidth" type="checkbox"> Low-bandwidth mode</label>
      <button class="btn btn-secondary" id="voiceInput" type="button" aria-label="Dictate a question">Voice input</button>`;
    header.insertAdjacentElement("afterend", controls);

    const language = controls.querySelector("#responseLanguage");
    const level = controls.querySelector("#learnerLevel");
    const tutorMode = controls.querySelector("#tutorMode");
    const textSize = controls.querySelector("#learningTextSize");
    const highContrast = controls.querySelector("#highContrast");
    const lowBandwidth = controls.querySelector("#lowBandwidth");
    language.value = ["en", "ta", "hi"].includes(localStorage.getItem("qurio-response-language"))
      ? localStorage.getItem("qurio-response-language") : "en";
    level.value = ["beginner", "intermediate", "advanced"].includes(localStorage.getItem("qurio-learner-level"))
      ? localStorage.getItem("qurio-learner-level") : "intermediate";
    textSize.value = ["16px", "18px", "20px"].includes(localStorage.getItem("qurio-text-size"))
      ? localStorage.getItem("qurio-text-size") : "16px";
    highContrast.checked = localStorage.getItem("qurio-high-contrast") === "true";
    lowBandwidth.checked = localStorage.getItem("qurio-low-bandwidth") === "true";
    language.addEventListener("change", () => localStorage.setItem("qurio-response-language", language.value));
    level.addEventListener("change", () => localStorage.setItem("qurio-learner-level", level.value));
    textSize.addEventListener("change", () => {
      localStorage.setItem("qurio-text-size", textSize.value);
      QurioApp.applyAccessibilityPreferences();
    });
    highContrast.addEventListener("change", () => {
      localStorage.setItem("qurio-high-contrast", String(highContrast.checked));
      QurioApp.applyAccessibilityPreferences();
    });
    lowBandwidth.addEventListener("change", () => {
      localStorage.setItem("qurio-low-bandwidth", String(lowBandwidth.checked));
      QurioApp.applyAccessibilityPreferences();
    });

    const voiceButton = controls.querySelector("#voiceInput");
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRecognition) {
      voiceButton.disabled = true;
      voiceButton.title = "Voice input is not supported by this browser.";
    } else {
      voiceButton.addEventListener("click", () => {
        const recognition = new SpeechRecognition();
        recognition.lang = { en: "en-IN", ta: "ta-IN", hi: "hi-IN" }[language.value];
        recognition.continuous = false;
        recognition.interimResults = false;
        voiceButton.disabled = true;
        voiceButton.textContent = "Listening...";
        recognition.onresult = event => {
          const transcript = event.results?.[0]?.[0]?.transcript?.trim();
          if (transcript) input.value = [input.value.trim(), transcript].filter(Boolean).join(" ");
          input.focus();
        };
        recognition.onerror = event => {
          const message = event.error === "not-allowed"
            ? "Microphone permission was denied. Enable microphone access or type your question."
            : event.error === "no-speech"
              ? "No speech was detected. Try again or type your question."
              : `Voice input failed: ${event.error || "unknown error"}. You can type your question instead.`;
          QurioApp.toast(message, "error");
        };
        recognition.onend = () => {
          voiceButton.disabled = false;
          voiceButton.textContent = "Voice input";
        };
        recognition.start();
      });
    }

    return { language, level, tutorMode, highContrast, lowBandwidth };
  }

  async function loadDocuments() {
    try {
      const documents = await QurioAPI.listDocuments();
      select.innerHTML = '<option value="">No document selected</option>' + documents.map(document =>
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
      if (error.status !== 401 && navigator.onLine) QurioApp.toast(error.message, "error");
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
        conversation_id: conversationId,
        language: learningPreferences.language.value,
        learner_level: learningPreferences.level.value,
        tutor_mode: learningPreferences.tutorMode.value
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

  function renderAssistantContent(content) {
    const escaped = QurioApp.escapeHtml(String(content || ""));
    const codeBlocks = [];
    let withPlaceholders = escaped.replace(/```([a-zA-Z0-9_-]*)\n([\s\S]*?)```/g, (_match, _language, code) => {
      const placeholder = `\u0000CODE${codeBlocks.length}\u0000`;
      codeBlocks.push(`<pre><code>${code.trim()}</code></pre>`);
      return placeholder;
    });
    const lines = withPlaceholders.split(/\r?\n/);
    const html = [];
    let listType = null;
    const closeList = () => {
      if (listType) {
        html.push(`</${listType}>`);
        listType = null;
      }
    };
    lines.forEach(line => {
      if (/^\u0000CODE\d+\u0000$/.test(line.trim())) {
        closeList();
        const index = Number(line.trim().match(/(\d+)/)?.[1] || 0);
        html.push(codeBlocks[index] || "");
        return;
      }
      if (/^###\s/.test(line)) {
        closeList();
        html.push(`<h3>${line.replace(/^###\s/, "")}</h3>`);
        return;
      }
      if (/^##\s/.test(line)) {
        closeList();
        html.push(`<h2>${line.replace(/^##\s/, "")}</h2>`);
        return;
      }
      if (/^#\s/.test(line)) {
        closeList();
        html.push(`<h1>${line.replace(/^#\s/, "")}</h1>`);
        return;
      }
      if (/^[-*]\s/.test(line)) {
        if (listType !== "ul") {
          closeList();
          listType = "ul";
          html.push("<ul>");
        }
        html.push(`<li>${formatInline(line.replace(/^[-*]\s/, ""))}</li>`);
        return;
      }
      if (/^\d+\.\s/.test(line)) {
        if (listType !== "ol") {
          closeList();
          listType = "ol";
          html.push("<ol>");
        }
        html.push(`<li>${formatInline(line.replace(/^\d+\.\s/, ""))}</li>`);
        return;
      }
      closeList();
      if (!line.trim()) {
        html.push("");
        return;
      }
      html.push(`<p>${formatInline(line)}</p>`);
    });
    closeList();
    return html.join("").replace(/<\/p><p>/g, "</p><p>");
  }

  function formatInline(text) {
    return text
      .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
      .replace(/`([^`]+)`/g, "<code>$1</code>")
      .replace(/\[(.+?)\]\((https?:\/\/[^\s]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>');
  }

  function appendMessage(role, content, sources = [], isError = false) {
    if (messages.querySelector(".empty-state")) messages.innerHTML = "";
    const item = document.createElement("div");
    item.className = `message ${role}`;
    const avatar = role === "assistant" ? `<span class="message-avatar">${QurioApp.icon("sparkles")}</span>` : "";
    const sourceHtml = sources.length
      ? `<div class="source-list">${sources.map(source => {
        if (typeof source === "string") return `<span class="source-chip">${QurioApp.escapeHtml(source)}</span>`;
        const location = source.page_number
          ? ` — page ${source.page_number}`
          : source.section
            ? ` — ${source.section}`
            : "";
        const label = `${source.filename || source.title || source.name || "Document"}${location}`;
        return `<span class="source-chip" title="${QurioApp.escapeHtml(source.excerpt || "")}">${QurioApp.escapeHtml(label)}</span>`;
      }).join("")}</div>`
      : "";
    const readButton = role === "assistant" && !isError
      ? '<button type="button" class="btn btn-secondary read-aloud" aria-label="Read assistant response aloud">Read aloud</button><button type="button" class="btn btn-secondary replay-aloud" aria-label="Replay assistant response">Replay</button><button type="button" class="btn btn-secondary stop-aloud" aria-label="Stop spoken response">Stop</button><button type="button" class="btn btn-secondary copy-response" aria-label="Copy assistant response">Copy</button>'
      : "";
    const saveButton = role === "assistant" && !isError
      ? '<button type="button" class="btn btn-secondary save-offline" aria-label="Save assistant response on this device">Save offline</button>'
      : "";
    item.innerHTML = `${avatar}<div class="message-bubble${isError ? " error-state" : ""}" style="${isError ? "min-height:auto" : ""}">${role === "assistant" && !isError ? renderAssistantContent(content) : QurioApp.escapeHtml(content)}${sourceHtml}<div class="assistant-actions">${readButton}${saveButton}</div></div>`;
    const copyButton = item.querySelector(".copy-response");
    if (copyButton) copyButton.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(content);
        QurioApp.toast("Response copied", "success");
      } catch {
        QurioApp.toast("Could not copy the response", "error");
      }
    });
    const readAloud = item.querySelector(".read-aloud");
    const speak = () => {
      if (!window.speechSynthesis || !window.SpeechSynthesisUtterance) {
        QurioApp.toast("Text-to-speech is not supported by this browser.", "error");
        return;
      }
      window.speechSynthesis.cancel();
      const utterance = new SpeechSynthesisUtterance(content);
      utterance.lang = { en: "en-IN", ta: "ta-IN", hi: "hi-IN" }[learningPreferences.language.value];
      window.speechSynthesis.speak(utterance);
    };
    if (readAloud) readAloud.addEventListener("click", speak);
    const replayAloud = item.querySelector(".replay-aloud");
    if (replayAloud) replayAloud.addEventListener("click", speak);
    const stopAloud = item.querySelector(".stop-aloud");
    if (stopAloud) stopAloud.addEventListener("click", () => {
      if (window.speechSynthesis) window.speechSynthesis.cancel();
    });
    const saveOffline = item.querySelector(".save-offline");
    if (saveOffline) saveOffline.addEventListener("click", async () => {
      try {
        await window.QurioOfflineLessons.save(content, learningPreferences.language.value);
        QurioApp.toast("Lesson saved on this device");
      } catch (error) {
        QurioApp.toast(error.message, "error");
      }
    });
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
