window.QurioOfflineLessons = (() => {
  const databaseName = "qurio-offline-lessons";
  const storeName = "lessons";
  const maximumLessons = 25;
  let syncInProgress = null;

  function openDatabase() {
    return new Promise((resolve, reject) => {
      const request = indexedDB.open(databaseName, 1);
      request.onupgradeneeded = () => {
        request.result.createObjectStore(storeName, { keyPath: "client_id" });
      };
      request.onsuccess = () => resolve(request.result);
      request.onerror = () => reject(new Error("Could not open offline lesson storage."));
    });
  }

  async function transact(mode, operation) {
    const database = await openDatabase();
    return new Promise((resolve, reject) => {
      const transaction = database.transaction(storeName, mode);
      const request = operation(transaction.objectStore(storeName));
      let result;
      request.onsuccess = () => { result = request.result; };
      transaction.oncomplete = () => {
        database.close();
        resolve(result);
      };
      const fail = () => {
        database.close();
        reject(new Error("Could not update offline lesson storage."));
      };
      request.onerror = fail;
      transaction.onerror = fail;
      transaction.onabort = fail;
    });
  }

  function listLocal() {
    return transact("readonly", store => store.getAll());
  }

  function storeLocal(lesson) {
    return transact("readwrite", store => store.put(lesson));
  }

  function deleteLocal(clientId) {
    return transact("readwrite", store => store.delete(clientId));
  }

  function createId() {
    if (crypto.randomUUID) return crypto.randomUUID();
    const bytes = crypto.getRandomValues(new Uint8Array(16));
    return Array.from(bytes, value => value.toString(16).padStart(2, "0")).join("");
  }

  async function save(content, language) {
    const lessons = await listLocal();
    if (lessons.length >= maximumLessons) {
      throw new Error("Offline storage is full. Remove a saved lesson before adding another.");
    }
    const lesson = {
      client_id: createId(),
      title: `Study response - ${new Date().toLocaleDateString()}`,
      content,
      language,
      synced: false,
      updated_at: new Date().toISOString()
    };
    await storeLocal(lesson);
    await render();
  }

  async function loadRemote() {
    const remoteLessons = await QurioAPI.getOfflineLessons();
    const localLessons = await listLocal();
    const localById = new Map(localLessons.map(lesson => [lesson.client_id, lesson]));
    for (const lesson of remoteLessons) {
      const local = localById.get(lesson.client_id);
      if (!local || local.synced) {
        await storeLocal({ ...lesson, synced: true });
      }
    }
  }

  async function render() {
    const list = document.getElementById("offlineLessonList");
    const status = document.getElementById("offlineLessonStatus");
    if (!list || !status) return;
    const lessons = await listLocal();
    list.replaceChildren();
    for (const lesson of lessons.sort((left, right) => right.updated_at.localeCompare(left.updated_at))) {
      const item = document.createElement("li");
      item.innerHTML = `<details><summary>${QurioApp.escapeHtml(lesson.title)}${lesson.synced ? "" : " (not synced)"}</summary><p>${QurioApp.escapeHtml(lesson.content)}</p></details><button class="btn btn-secondary remove-offline-lesson" type="button" aria-label="Remove ${QurioApp.escapeHtml(lesson.title)}">Remove</button>`;
      item.querySelector(".remove-offline-lesson").addEventListener("click", async () => {
        try {
          if (lesson.synced) await QurioAPI.deleteOfflineLesson(lesson.client_id);
          await deleteLocal(lesson.client_id);
          await render();
        } catch (error) {
          status.textContent = error.message;
        }
      });
      list.appendChild(item);
    }
    status.textContent = lessons.length
      ? `${lessons.length} lesson${lessons.length === 1 ? "" : "s"} saved on this device.`
      : "No offline lessons saved yet.";
  }

  async function sync() {
    if (syncInProgress) return syncInProgress;
    syncInProgress = performSync();
    try {
      return await syncInProgress;
    } finally {
      syncInProgress = null;
    }
  }

  async function performSync() {
    const status = document.getElementById("offlineLessonStatus");
    if (!navigator.onLine) throw new Error("You are offline. Lessons will sync when connectivity returns.");
    const pending = (await listLocal()).filter(lesson => !lesson.synced);
    if (pending.length) {
      await QurioAPI.syncOfflineLessons(pending.map(({ client_id, title, content, language }) => ({
        client_id, title, content, language
      })));
      for (const lesson of pending) {
        lesson.synced = true;
        await storeLocal(lesson);
      }
    }
    await loadRemote();
    await render();
    if (status) status.textContent = pending.length
      ? `${pending.length} lesson${pending.length === 1 ? "" : "s"} synced to your account.`
      : "Your offline lessons are up to date.";
  }

  function init() {
    const syncButton = document.getElementById("syncOfflineLessons");
    if (syncButton) {
      syncButton.addEventListener("click", async () => {
        syncButton.disabled = true;
        try {
          await sync();
        } catch (error) {
          const status = document.getElementById("offlineLessonStatus");
          if (status) status.textContent = `${error.message} Lessons saved on this device remain available.`;
        } finally {
          syncButton.disabled = false;
        }
      });
    }
    window.addEventListener("online", async () => {
      try {
        await sync();
      } catch (error) {
        const status = document.getElementById("offlineLessonStatus");
        if (status) status.textContent = `${error.message} Lessons remain saved on this device.`;
      }
    });
    render()
      .then(loadRemote)
      .then(render)
      .catch(error => {
        const status = document.getElementById("offlineLessonStatus");
        if (status) status.textContent = navigator.onLine
          ? error.message
          : "Offline: showing lessons saved on this device.";
      });
  }

  return { init, save };
})();
