document.addEventListener("DOMContentLoaded", () => {
  QurioApp.init("documents");
  const list = document.getElementById("documentList");
  const search = document.getElementById("documentSearch");
  const input = document.getElementById("fileInput");
  let documents = [];

  loadDocuments();
  document.getElementById("browseButton").addEventListener("click", () => input.click());
  document.getElementById("uploadZone").addEventListener("click", event => { if (event.target.id !== "browseButton") input.click(); });
  ["dragenter","dragover"].forEach(type => document.getElementById("uploadZone").addEventListener(type, event => { event.preventDefault(); event.currentTarget.style.borderColor = "var(--primary)"; }));
  ["dragleave","drop"].forEach(type => document.getElementById("uploadZone").addEventListener(type, event => { event.preventDefault(); event.currentTarget.style.borderColor = ""; }));
  document.getElementById("uploadZone").addEventListener("drop", event => uploadFiles(event.dataTransfer.files));
  input.addEventListener("change", () => uploadFiles(input.files));
  search.addEventListener("input", render);
  document.getElementById("closePreview").addEventListener("click", () => document.getElementById("previewModal").hidden = true);

  async function loadDocuments() {
    list.innerHTML = QurioApp.loading("Loading documents...");
    try { documents = await QurioAPI.listDocuments(); render(); }
    catch (error) { list.innerHTML = QurioApp.errorState(error.message); }
  }

  async function uploadFiles(files) {
    if (!files.length) return;
    for (const file of Array.from(files)) {
      const extension = file.name.split(".").pop().toLowerCase();
      if (!["pdf","docx","txt"].includes(extension)) { QurioApp.toast(`${file.name} is not a supported format`, "error"); continue; }
      const formData = new FormData();
      formData.append("file", file);
      try {
        await QurioAPI.uploadDocument(formData);
        QurioApp.toast(`${file.name} uploaded successfully`, "success");
      } catch (error) { QurioApp.toast(error.message, "error"); }
    }
    input.value = "";
    await loadDocuments();
  }

  function render() {
    const term = search.value.trim().toLowerCase();
    const filtered = documents.filter(d => (d.filename || d.name || "").toLowerCase().includes(term));
    if (!filtered.length) { list.innerHTML = QurioApp.empty(documents.length ? "search-x" : "files", documents.length ? "No matching documents" : "No documents yet", documents.length ? "Try another search term." : "Upload a PDF, DOCX or TXT file to get started."); return; }
    list.innerHTML = filtered.map(d => {
      const id = d.id;
      const name = d.filename || d.name || "Untitled document";
      const format = d.file_type || d.format || name.split(".").pop().toUpperCase();
      const date = d.created_at || d.uploaded_at;
      const status = d.status || d.processing_status || "uploaded";
      return `<div class="list-row"><span class="file-icon">${QurioApp.icon("file-text")}</span><div class="row-main"><strong>${QurioApp.escapeHtml(name)}</strong><small>${QurioApp.escapeHtml(format)} · ${date ? new Date(date).toLocaleDateString() : "Upload date unavailable"}</small></div><span class="badge ${status === "failed" ? "badge-danger" : status === "processing" ? "badge-warning" : "badge-success"}">${QurioApp.escapeHtml(status)}</span><button class="icon-button" data-preview="${QurioApp.escapeHtml(id)}" aria-label="Preview ${QurioApp.escapeHtml(name)}">${QurioApp.icon("eye")}</button><button class="icon-button" data-delete="${QurioApp.escapeHtml(id)}" aria-label="Delete ${QurioApp.escapeHtml(name)}">${QurioApp.icon("trash-2")}</button></div>`;
    }).join("");
    if (window.lucide) lucide.createIcons();

    list.querySelectorAll("[data-preview]").forEach(button => button.addEventListener("click", () => preview(button.dataset.preview)));
    list.querySelectorAll("[data-delete]").forEach(button => button.addEventListener("click", () => removeDocument(button.dataset.delete)));
  }

  function preview(id) {
    const documentData = documents.find(d => String(d.id) === String(id));
    if (!documentData) return;
    document.getElementById("previewTitle").textContent = documentData.filename || documentData.name || "Document details";
    document.getElementById("previewBody").innerHTML = `<div class="field"><label>Document information</label><pre style="white-space:pre-wrap;color:var(--muted);margin:0">${QurioApp.escapeHtml(JSON.stringify(documentData, null, 2))}</pre></div>`;
    document.getElementById("previewModal").hidden = false;
  }

  async function removeDocument(id) {
    if (!window.confirm("Delete this document? This cannot be undone.")) return;
    try { await QurioAPI.deleteDocument(id); QurioApp.toast("Document deleted", "success"); await loadDocuments(); }
    catch (error) { QurioApp.toast(error.message, "error"); }
  }
});
