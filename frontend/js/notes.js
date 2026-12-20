document.addEventListener("DOMContentLoaded", () => {
  QurioApp.init("notes");
  const select = document.getElementById("documentSelect");
  const output = document.getElementById("notesOutput");
  const savedNotes = document.getElementById("savedNotes");
  const search = document.getElementById("notesSearch");
  const noteModal = document.getElementById("noteModal");
  const noteForm = document.getElementById("noteForm");
  let currentNotes = "";

  document.getElementById("notesInitial").innerHTML = QurioApp.empty("notebook-tabs", "No notes generated", "Select a document and generate notes.");
  loadDocuments();
  loadSavedNotes();
  QurioAPI.getSettings().then(settings => {
    const language = document.getElementById("notesLanguage");
    const level = document.getElementById("notesLearnerLevel");
    if (language && settings.language) language.value = settings.language;
    if (level && settings.learner_level) level.value = settings.learner_level;
  }).catch(() => {});
  document.getElementById("generateNotes").addEventListener("click", generate);
  document.getElementById("copyNotes").addEventListener("click", copyNotes);
  document.getElementById("downloadNotes").addEventListener("click", downloadNotes);
  document.getElementById("createNote").addEventListener("click", createNote);
  document.getElementById("closeNoteModal").addEventListener("click", closeNoteModal);
  document.getElementById("cancelNote").addEventListener("click", closeNoteModal);
  noteForm.addEventListener("submit", saveNote);
  let searchTimer;
  search.addEventListener("input", () => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => loadSavedNotes(search.value.trim()), 250);
  });

  async function loadDocuments() {
    try { const docs = await QurioAPI.listDocuments(); select.innerHTML = '<option value="">Choose a document</option>' + docs.map(d => `<option value="${QurioApp.escapeHtml(d.id)}">${QurioApp.escapeHtml(d.filename || d.name || "Document")}</option>`).join(""); }
    catch (error) { QurioApp.toast(error.message, "error"); }
  }

  async function generate() {
    if (!select.value) { QurioApp.toast("Select a document first", "error"); return; }
    const button = document.getElementById("generateNotes");
    button.disabled = true; output.innerHTML = QurioApp.loading("Generating structured notes...");
    try {
      const result = await QurioAPI.generateNotes({
        document_id: select.value,
        language: document.getElementById("notesLanguage").value,
        learner_level: document.getElementById("notesLearnerLevel").value
      });
      currentNotes = result?.content || result?.notes || (typeof result === "string" ? result : "");
      if (!currentNotes) throw new Error("The backend did not return generated notes.");
      showNotes(currentNotes);
      await loadSavedNotes(search.value.trim());
    } catch (error) { output.innerHTML = QurioApp.errorState(error.message); }
    finally { button.disabled = false; }
  }

  function showNotes(text) {
    currentNotes = text;
    output.innerHTML = `<article class="notes-content">${formatNotes(text)}</article>`;
    document.getElementById("copyNotes").disabled = false;
    document.getElementById("downloadNotes").disabled = false;
  }

  async function loadSavedNotes(term = "") {
    savedNotes.innerHTML = QurioApp.loading("Loading saved notes...");
    try {
      const notes = await QurioAPI.listNotes(term);
      if (!notes.length) {
        savedNotes.innerHTML = QurioApp.empty("notebook-tabs", "No saved notes", "Generate notes or create one to get started.");
        return;
      }
      savedNotes.innerHTML = notes.map(note => `<div class="list-row"><span class="file-icon">${QurioApp.icon("notebook-tabs")}</span><div class="row-main"><strong>${QurioApp.escapeHtml(note.title)}</strong><small>${QurioApp.escapeHtml(new Date(note.updated_at).toLocaleString())}</small></div><button class="btn btn-secondary" data-open-note="${QurioApp.escapeHtml(note.id)}">Open</button><button class="icon-button" data-edit-note="${QurioApp.escapeHtml(note.id)}" aria-label="Edit note">${QurioApp.icon("pencil")}</button><button class="icon-button" data-delete-note="${QurioApp.escapeHtml(note.id)}" aria-label="Delete note">${QurioApp.icon("trash-2")}</button></div>`).join("");
      savedNotes.querySelectorAll("[data-open-note]").forEach(button => button.addEventListener("click", () => openNote(button.dataset.openNote)));
      savedNotes.querySelectorAll("[data-edit-note]").forEach(button => button.addEventListener("click", () => editNote(button.dataset.editNote)));
      savedNotes.querySelectorAll("[data-delete-note]").forEach(button => button.addEventListener("click", () => deleteNote(button.dataset.deleteNote)));
      if (window.lucide) lucide.createIcons();
    } catch (error) { savedNotes.innerHTML = QurioApp.errorState(error.message); }
  }

  async function openNote(id) {
    try {
      const note = await QurioAPI.getNote(id);
      showNotes(note.content);
    } catch (error) { QurioApp.toast(error.message, "error"); }
  }

  async function createNote() {
    document.getElementById("noteModalTitle").textContent = "New note";
    noteForm.reset();
    noteModal.hidden = false;
    document.getElementById("noteTitle").focus();
  }

  async function editNote(id) {
    try {
      const note = await QurioAPI.getNote(id);
      document.getElementById("noteModalTitle").textContent = "Edit note";
      document.getElementById("noteId").value = note.id;
      document.getElementById("noteDocumentId").value = note.document_id || "";
      document.getElementById("noteTitle").value = note.title;
      document.getElementById("noteContent").value = note.content;
      noteModal.hidden = false;
      document.getElementById("noteTitle").focus();
    } catch (error) { QurioApp.toast(error.message, "error"); }
  }

  function closeNoteModal() {
    noteModal.hidden = true;
    noteForm.reset();
  }

  async function saveNote(event) {
    event.preventDefault();
    const id = document.getElementById("noteId").value;
    const payload = {
      title: document.getElementById("noteTitle").value.trim(),
      content: document.getElementById("noteContent").value.trim(),
      document_id: document.getElementById("noteDocumentId").value || null
    };
    const button = noteForm.querySelector('button[type="submit"]');
    button.disabled = true;
    try {
      const saved = id ? await QurioAPI.updateNote(id, payload) : await QurioAPI.createNote(payload);
      showNotes(saved.content);
      closeNoteModal();
      await loadSavedNotes(search.value.trim());
      QurioApp.toast(id ? "Note updated" : "Note saved", "success");
    } catch (error) { QurioApp.toast(error.message, "error"); }
    finally { button.disabled = false; }
  }

  async function deleteNote(id) {
    if (!window.confirm("Delete this note? This cannot be undone.")) return;
    try {
      await QurioAPI.deleteNote(id);
      await loadSavedNotes(search.value.trim());
      QurioApp.toast("Note deleted", "success");
    } catch (error) { QurioApp.toast(error.message, "error"); }
  }

  function formatNotes(text) {
    return QurioApp.escapeHtml(text).split(/\n+/).map(line => {
      const clean = line.trim();
      if (!clean) return "";
      if (/^#{1,3}\s/.test(clean)) return `<h3>${clean.replace(/^#{1,3}\s/, "")}</h3>`;
      if (/^[-*]\s/.test(clean)) return `<div>• ${clean.replace(/^[-*]\s/, "")}</div>`;
      return `<p>${clean}</p>`;
    }).join("");
  }

  async function copyNotes() {
    try { await navigator.clipboard.writeText(currentNotes); QurioApp.toast("Notes copied", "success"); }
    catch { QurioApp.toast("Could not access the clipboard", "error"); }
  }

  function downloadNotes() {
    const blob = new Blob([currentNotes], { type:"text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob); const link = document.createElement("a");
    link.href = url; link.download = "qurio-notes.md"; link.click(); URL.revokeObjectURL(url);
  }
});
