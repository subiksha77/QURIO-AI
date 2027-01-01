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
        QurioApp.refreshProgress().catch(error => QurioApp.toast(error.message, "error"));
        QurioApp.toast(`${file.name} uploaded successfully`, "success");
      } catch (error) { QurioApp.toast(error.message, "error"); }
    }
    input.value = "";
    await loadDocuments();
  }

  function render() {
    const term = search.value.trim().toLowerCase();
    const filtered = documents.filter(d => (d.filename || d.name || "").toLowerCase().includes(term));
    if (!filtered.length) { list.className = "card-body"; list.innerHTML = QurioApp.empty(documents.length ? "search-x" : "files", documents.length ? "No matching documents" : "No documents yet", documents.length ? "Try another search term." : "Upload a PDF, DOCX or TXT file to get started."); return; }
    list.className = "card-body document-grid";
    list.innerHTML = filtered.map(d => {
      const id = d.id;
      const name = d.filename || d.name || "Untitled document";
      const format = d.file_type || d.format || name.split(".").pop().toUpperCase();
      const date = d.created_at || d.uploaded_at;
      const status = d.status || d.processing_status || "uploaded";
      return `<article class="document-card">
        <div class="document-card-head">
          <span class="file-icon">${QurioApp.icon("file-text")}</span>
          <span class="badge ${status === "failed" ? "badge-danger" : status === "processing" ? "badge-warning" : "badge-success"}">${QurioApp.escapeHtml(status)}</span>
        </div>
        <div class="document-card-name" title="${QurioApp.escapeHtml(name)}">${QurioApp.escapeHtml(name)}</div>
        <div class="document-card-meta">${QurioApp.escapeHtml(format)} · ${date ? new Date(date).toLocaleDateString() : "Upload date unavailable"}</div>
        <div class="document-card-actions">
          <button class="icon-button" data-preview="${QurioApp.escapeHtml(id)}" aria-label="Preview ${QurioApp.escapeHtml(name)}">${QurioApp.icon("eye")}</button>
          <button class="icon-button" data-download="${QurioApp.escapeHtml(id)}" aria-label="Download ${QurioApp.escapeHtml(name)}">${QurioApp.icon("download")}</button>
          <button class="icon-button" data-delete="${QurioApp.escapeHtml(id)}" aria-label="Delete ${QurioApp.escapeHtml(name)}">${QurioApp.icon("trash-2")}</button>
        </div>
      </article>`;
    }).join("");
    if (window.lucide) lucide.createIcons();

    list.querySelectorAll("[data-preview]").forEach(button => button.addEventListener("click", () => preview(button.dataset.preview)));
    list.querySelectorAll("[data-download]").forEach(button => button.addEventListener("click", () => downloadDocument(button.dataset.download)));
    list.querySelectorAll("[data-delete]").forEach(button => button.addEventListener("click", () => removeDocument(button.dataset.delete)));
  }

  async function downloadDocument(id) {
    try {
      const file = await QurioAPI.downloadDocument(id);
      const documentData = documents.find(item => String(item.id) === String(id));
      const url = URL.createObjectURL(file);
      const link = document.createElement("a");
      link.href = url;
      link.download = documentData?.filename || "qurio-document";
      link.click();
      URL.revokeObjectURL(url);
    } catch (error) { QurioApp.toast(error.message, "error"); }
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
