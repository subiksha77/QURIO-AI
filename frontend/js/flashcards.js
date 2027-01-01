document.addEventListener("DOMContentLoaded", () => {
  QurioApp.init("flashcards");
  const deckList = document.getElementById("deckList");
  const deckArea = document.getElementById("flashcardArea");
  const modal = document.getElementById("deckModal");
  let decks = [];
  let activeDeckId = null;
  let cards = [];
  let cardIndex = 0;
  let flipped = false;

  async function load() {
    try {
      const result = await QurioAPI.listFlashcardDecks();
      decks = result.decks || [];
      renderDecks();
    } catch (error) { deckList.innerHTML = QurioApp.errorState(error.message); }
  }

  function renderDecks() {
    if (!decks.length) {
      deckList.innerHTML = QurioApp.empty("layers", "No flashcard decks", "Create one to begin spaced review.");
      return;
    }
    if (!activeDeckId) activeDeckId = decks[0].id;
    deckList.innerHTML = decks.map(deck => `<button class="deck-card${deck.id === activeDeckId ? " active" : ""}" data-deck-id="${QurioApp.escapeHtml(deck.id)}"><strong>${QurioApp.escapeHtml(deck.title)}</strong><div style="margin-top:8px;color:var(--muted);font-size:12px">${deck.card_count} cards · ${deck.due_count} due</div></button>`).join("");
    deckList.querySelectorAll("[data-deck-id]").forEach(button => button.addEventListener("click", () => {
      activeDeckId = button.dataset.deckId;
      cardIndex = 0;
      flipped = false;
      renderDecks();
    }));
    loadCards();
  }

  async function loadCards() {
    const deck = decks.find(item => item.id === activeDeckId);
    if (!deck) return;
    document.getElementById("deckTitle").textContent = deck.title;
    try {
      const result = await QurioAPI.getFlashcardDeck(activeDeckId);
      cards = result.cards || [];
      cardIndex = 0;
      flipped = false;
      document.getElementById("reviewCount").textContent = `${cards.length} cards`;
      renderCard();
    } catch (error) { deckArea.innerHTML = QurioApp.errorState(error.message); }
  }

  function renderCard() {
    if (!cards.length) {
      deckArea.innerHTML = QurioApp.empty("circle-check", "Deck complete", "Add more cards or return when scheduled cards are due.");
      return;
    }
    const card = cards[cardIndex];
    deckArea.innerHTML = `<div class="flashcard-wrap"><div class="study-card${flipped ? " flipped" : ""}" id="studyCard" role="button" tabindex="0" aria-label="${flipped ? "Flashcard answer" : "Flashcard question"}"><strong>${QurioApp.escapeHtml(flipped ? card.back : card.front)}</strong></div><div class="review-actions">${flipped ? `<button class="btn btn-danger" data-rating="again">Again</button><button class="btn btn-secondary" data-rating="hard">Hard</button><button class="btn btn-primary" data-rating="good">Good</button><button class="btn btn-primary" data-rating="easy">Easy</button>` : `<button class="btn btn-primary" id="showAnswer">Show answer</button>`}</div></div>`;
    const studyCard = document.getElementById("studyCard");
    const reveal = () => { flipped = true; renderCard(); };
    document.getElementById("showAnswer")?.addEventListener("click", reveal);
    studyCard.addEventListener("click", reveal);
    studyCard.addEventListener("keydown", event => {
      if (event.key === "Enter" || event.key === " ") reveal();
    });
    deckArea.querySelectorAll("[data-rating]").forEach(button => button.addEventListener("click", async () => {
      try {
        await QurioAPI.reviewFlashcard(card.id, button.dataset.rating);
        cardIndex += 1;
        flipped = false;
        if (cardIndex >= cards.length) await load();
        else renderCard();
        await QurioApp.refreshProgress();
      } catch (error) { QurioApp.toast(error.message, "error"); }
    }));
  }

  async function openModal() {
    const select = document.getElementById("deckDocument");
    try {
      const settings = await QurioAPI.getSettings();
      document.getElementById("deckSubject").value = settings.primary_subject || "General";
      const documents = await QurioAPI.listDocuments();
      select.innerHTML = '<option value="">Start with no cards</option>' + documents.map(document => `<option value="${QurioApp.escapeHtml(document.id)}">${QurioApp.escapeHtml(document.filename)}</option>`).join("");
    } catch (error) { QurioApp.toast(error.message, "error"); }
    modal.hidden = false;
  }

  document.getElementById("createDeckButton").addEventListener("click", openModal);
  document.getElementById("closeDeckModal").addEventListener("click", () => modal.hidden = true);
  document.getElementById("cancelDeck").addEventListener("click", () => modal.hidden = true);
  document.getElementById("deckForm").addEventListener("submit", async event => {
    event.preventDefault();
    const submit = event.target.querySelector("button[type='submit']");
    submit.disabled = true;
    try {
      const result = await QurioAPI.createFlashcardDeck({
        title: document.getElementById("deckName").value.trim(),
        subject: document.getElementById("deckSubject").value.trim(),
        document_id: document.getElementById("deckDocument").value || null
      });
      modal.hidden = true;
      event.target.reset();
      activeDeckId = result.deck.id;
      QurioApp.toast("Flashcard deck created", "success");
      await load();
    } catch (error) { QurioApp.toast(error.message, "error"); }
    finally { submit.disabled = false; }
  });
  load();
});
