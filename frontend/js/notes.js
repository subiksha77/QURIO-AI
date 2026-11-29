document.addEventListener("DOMContentLoaded", () => {
  QurioApp.init("notes");
  const select = document.getElementById("documentSelect");
  const output = document.getElementById("notesOutput");
  let currentNotes = "";

  document.getElementById("notesInitial").innerHTML = QurioApp.empty("notebook-tabs", "No notes generated", "Select a document and generate notes.");
  loadDocuments();
  document.getElementById("generateNotes").addEventListener("click", generate);
  document.getElementById("copyNotes").addEventListener("click", copyNotes);
  document.getElementById("downloadNotes").addEventListener("click", downloadNotes);

  async function loadDocuments() {
    try { const docs = await QurioAPI.listDocuments(); select.innerHTML = '<option value="">Choose a document</option>' + docs.map(d => `<option value="${QurioApp.escapeHtml(d.id)}">${QurioApp.escapeHtml(d.filename || d.name || "Document")}</option>`).join(""); }
    catch (error) { QurioApp.toast(error.message, "error"); }
  }

  async function generate() {
    if (!select.value) { QurioApp.toast("Select a document first", "error"); return; }
    const button = document.getElementById("generateNotes");
    button.disabled = true; output.innerHTML = QurioApp.loading("Generating structured notes...");
    try {
      const result = await QurioAPI.generateNotes({ document_id: select.value });
      currentNotes = result?.content || result?.notes || (typeof result === "string" ? result : "");
      if (!currentNotes) throw new Error("The backend did not return generated notes.");
      output.innerHTML = `<article class="notes-content">${formatNotes(currentNotes)}</article>`;
      document.getElementById("copyNotes").disabled = false; document.getElementById("downloadNotes").disabled = false;
    } catch (error) { output.innerHTML = QurioApp.errorState(error.message); }
    finally { button.disabled = false; }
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
