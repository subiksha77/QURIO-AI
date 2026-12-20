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
  show();

  QurioAPI.getDailyMotivation().then(data => {
    if (data.quote) currentQuote = [data.quote, data.explanation || data.reflection || currentQuote[1]];
    show();
    const challenge = data.challenge;
    const challengeText = typeof challenge === "object" ? challenge.description : data.challenge;
    document.getElementById("motivationChallenge").textContent = challengeText || "Complete one study task today.";
    const completed = Boolean(typeof challenge === "object" ? challenge.completed : data.challenge_completed);
    document.getElementById("motivationChallengeStatus").textContent = completed
      ? "Completed today."
      : "Complete one study task in your planner to finish today’s challenge and earn XP.";
    const button = document.getElementById("completeMotivationChallenge");
    button.textContent = completed ? "Completed" : "Open planner";
    button.disabled = completed;
    if (!completed) button.addEventListener("click", () => { window.location.href = "planner.html"; });
  }).catch(error => QurioApp.toast(error.message, "error"));

  document.getElementById("randomBoost").addEventListener("click", () => {
    let next = index;
    while (next === index) next = Math.floor(Math.random() * quotes.length);
    index = next;
    currentQuote = quotes[index];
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
  document.getElementById("saveBoost").addEventListener("click", () => {
    const saved = JSON.parse(localStorage.getItem("qurio-favourite-quotes") || "[]");
    if (!saved.includes(currentQuote[0])) saved.push(currentQuote[0]);
    localStorage.setItem("qurio-favourite-quotes", JSON.stringify(saved));
    QurioApp.toast("Quote saved on this device", "success");
  });

  function show() {
    document.getElementById("boostQuote").textContent = `“${currentQuote[0]}”`;
    document.getElementById("boostExplanation").textContent = currentQuote[1];
  }
});
