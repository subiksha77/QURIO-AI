document.addEventListener("DOMContentLoaded", () => {
  QurioApp.init("mindmaps");
  const list = document.getElementById("mindList");
  const canvas = document.getElementById("mindCanvas");
  const modal = document.getElementById("mapModal");
  let maps = [];
  let activeId = null;

  async function load() {
    try {
      const result = await QurioAPI.listMindMaps();
      maps = result.mindmaps || [];
      render();
    } catch (error) { list.innerHTML = QurioApp.errorState(error.message); }
  }

  function render() {
    if (!maps.length) {
      list.innerHTML = QurioApp.empty("network", "No mind maps yet", "Generate one from a document or topic.");
      canvas.innerHTML = "";
      return;
    }
    if (!activeId) activeId = maps[0].id;
    list.innerHTML = maps.map(map => `<button class="mind-card${map.id === activeId ? " active" : ""}" data-map-id="${QurioApp.escapeHtml(map.id)}"><strong>${QurioApp.escapeHtml(map.title)}</strong></button>`).join("");
    list.querySelectorAll("[data-map-id]").forEach(button => button.addEventListener("click", () => {
      activeId = button.dataset.mapId;
      render();
    }));
    const map = maps.find(item => item.id === activeId);
    document.getElementById("mindTitle").textContent = map.title;
    const content = map.content || {};
    canvas.innerHTML = `<div class="mind-node root">${QurioApp.escapeHtml(content.label || map.title)}</div><div class="mind-branches">${(content.children || []).map(branch => `<div><div class="mind-node">${QurioApp.escapeHtml(branch.label)}</div><div class="mind-leaves">${(branch.children || []).map(leaf => `<span class="mind-leaf">${QurioApp.escapeHtml(leaf.label)}</span>`).join("")}</div></div>`).join("")}</div>`;
  }

  async function openModal() {
    try {
      const documents = await QurioAPI.listDocuments();
      document.getElementById("mapDocument").innerHTML =
        '<option value="">Topic-only map</option>' +
        documents.map(document => `<option value="${QurioApp.escapeHtml(document.id)}">${QurioApp.escapeHtml(document.filename)}</option>`).join("");
    } catch (error) { QurioApp.toast(error.message, "error"); }
    modal.hidden = false;
  }

  document.getElementById("createMapButton").addEventListener("click", openModal);
  document.getElementById("closeMapModal").addEventListener("click", () => modal.hidden = true);
  document.getElementById("cancelMap").addEventListener("click", () => modal.hidden = true);
  document.getElementById("mapForm").addEventListener("submit", async event => {
    event.preventDefault();
    const submit = event.target.querySelector("button[type='submit']");
    submit.disabled = true;
    try {
      const result = await QurioAPI.createMindMap({
        title: document.getElementById("mapName").value.trim(),
        document_id: document.getElementById("mapDocument").value || null
      });
      modal.hidden = true;
      event.target.reset();
      activeId = result.mindmap.id;
      QurioApp.toast("Mind map generated", "success");
      await load();
    } catch (error) { QurioApp.toast(error.message, "error"); }
    finally { submit.disabled = false; }
  });
  load();
});
