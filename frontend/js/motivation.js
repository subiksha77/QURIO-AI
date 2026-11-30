document.addEventListener("DOMContentLoaded", () => {
  QurioApp.init("motivation");
  const quotes = [
    ["Small progress every day creates extraordinary results.", "Use a short, repeatable study session instead of waiting for perfect conditions."],
    ["You do not have to be perfect. You just have to keep going.", "Return to the material after a pause; consistency matters more than a flawless run."],
    ["Your future self will thank you for what you study today.", "Choose one concept, understand it deeply, and make it easier to retrieve later."],
    ["One focused hour can change your entire day.", "Remove distractions and give one important question your full attention."]
  ];
  let index = new Date().getDate() % quotes.length;
  let currentQuote = quotes[index];
  let challenge = null;

  function show() {
    currentQuote = quotes[index];
    document.getElementById("boostQuote").textContent = `“${currentQuote[0]}”`;
    document.getElementById("boostExplanation").textContent = currentQuote[1];
  }
  show();
  QurioAPI.getDailyMotivation().then(data => {
    currentQuote = [data.quote, data.explanation];
    document.getElementById("boostQuote").textContent = `“${currentQuote[0]}”`;
    document.getElementById("boostExplanation").textContent = currentQuote[1];
    challenge = data.challenge;
    if (!challenge) return;
    document.getElementById("motivationChallenge").textContent = challenge.description;
    if (challenge.completed) setChallengeCompleted();
  }).catch(error => QurioApp.toast(error.message, "error"));

  document.getElementById("randomBoost").addEventListener("click", () => {
    let next = index;
    while (next === index) next = Math.floor(Math.random() * quotes.length);
    index = next;
    show();
    QurioApp.toast("A fresh boost for you");
  });
  document.getElementById("copyBoost").addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(`${currentQuote[0]} ${currentQuote[1]}`);
      QurioApp.toast("Quote copied", "success");
    } catch {
      QurioApp.toast("Could not access the clipboard", "error");
    }
  });
  document.getElementById("saveBoost").addEventListener("click", async () => {
    const saved = JSON.parse(localStorage.getItem("qurio-favourite-quotes") || "[]");
    if (!saved.includes(currentQuote[0])) saved.push(currentQuote[0]);
    localStorage.setItem("qurio-favourite-quotes", JSON.stringify(saved));
    const button = document.getElementById("saveBoost");
    button.disabled = true;
    try {
      const result = await QurioAPI.checkIn();
      QurioApp.toast(result.awarded_xp ? `Quote saved · +${result.awarded_xp} XP` : "Quote saved", "success");
      await QurioApp.refreshProgress();
    } catch (error) {
      QurioApp.toast(`Quote saved locally. ${error.message}`, "error");
    } finally {
      button.disabled = false;
    }
  });
  document.getElementById("completeMotivationChallenge").addEventListener("click", async event => {
    const button = event.currentTarget;
    if (!challenge) return;
    button.disabled = true;
    try {
      const result = await QurioAPI.completeChallenge(challenge.id);
      setChallengeCompleted();
      QurioApp.toast(result.awarded_xp ? `Challenge complete · +${result.awarded_xp} XP` : "Challenge complete", "success");
      await QurioApp.refreshProgress();
    } catch (error) {
      button.disabled = false;
      QurioApp.toast(error.message, "error");
    }
  });

  function setChallengeCompleted() {
    document.getElementById("motivationChallengeStatus").textContent = "Completed today.";
    const button = document.getElementById("completeMotivationChallenge");
    button.textContent = "Completed";
    button.disabled = true;
  }
});
