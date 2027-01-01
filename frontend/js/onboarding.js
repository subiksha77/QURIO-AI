document.addEventListener("DOMContentLoaded", () => {
  QurioAPI.getSettings()
    .then(settings => {
      if (settings.onboarding_completed && !localStorage.getItem("qurio-onboarding-pending")) {
        window.location.href = "dashboard.html";
      }
    })
    .catch(error => {
      if (error.status === 401) window.location.href = "login.html";
    });
  const state = {
    step: 0,
    subject: "General",
    language: "en",
    level: "intermediate",
    goal: "Build a consistent study habit",
    dailyGoal: 45
  };
  const steps = [
    {
      title: "What do you want to study?",
      description: "This helps organize your first recommendations.",
      choices: ["General", "Science", "Mathematics", "Technology", "Languages", "Career skills"]
    },
    {
      title: "Choose your preferred language",
      description: "You can change this anytime in Settings.",
      choices: ["English", "Tamil", "Hindi"]
    },
    {
      title: "How advanced should explanations be?",
      description: "QURIO will adjust the depth of answers and practice.",
      choices: ["Beginner", "Intermediate", "Advanced"]
    },
    {
      title: "Set a daily study goal",
      description: "Start with a pace you can maintain.",
      choices: ["30 minutes", "45 minutes", "60 minutes"]
    },
    {
      title: "What is your main goal?",
      description: "Choose the outcome that matters most right now.",
      choices: ["Build a consistent study habit", "Prepare for an exam", "Improve weak topics", "Learn a new skill"]
    }
  ];
  const stepContainer = document.getElementById("onboardingStep");
  const title = document.getElementById("onboardingTitle");
  const description = document.getElementById("onboardingDescription");
  const back = document.getElementById("onboardingBack");
  const next = document.getElementById("onboardingNext");

  function render() {
    const step = steps[state.step];
    title.textContent = step.title;
    description.textContent = step.description;
    document.getElementById("stepProgress").innerHTML =
      steps.map((_, index) => `<span class="${index <= state.step ? "active" : ""}"></span>`).join("");
    stepContainer.innerHTML = `<div class="choice-grid">${step.choices.map(choice => {
      const selected = state.step === 0 ? state.subject === choice
        : state.step === 1 ? ({English:"en",Tamil:"ta",Hindi:"hi"}[choice] === state.language)
        : state.step === 2 ? choice.toLowerCase() === state.level
        : state.step === 3 ? choice === `${state.dailyGoal} minutes`
        : state.goal === choice;
      return `<button class="choice${selected ? " active" : ""}" type="button" data-choice="${QurioApp.escapeHtml(choice)}"><strong>${QurioApp.escapeHtml(choice)}</strong><small>${state.step === 0 ? "Primary focus" : "Choose this option"}</small></button>`;
    }).join("")}</div>`;
    stepContainer.querySelectorAll("[data-choice]").forEach(button => button.addEventListener("click", () => {
      const choice = button.dataset.choice;
      if (state.step === 0) state.subject = choice;
      if (state.step === 1) state.language = {English:"en",Tamil:"ta",Hindi:"hi"}[choice];
      if (state.step === 2) state.level = choice.toLowerCase();
      if (state.step === 3) state.dailyGoal = Number(choice.split(" ")[0]);
      if (state.step === 4) state.goal = choice;
      render();
    }));
    back.disabled = state.step === 0;
    next.textContent = state.step === steps.length - 1 ? "Create my dashboard" : "Continue";
  }

  back.addEventListener("click", () => {
    if (state.step > 0) {
      state.step -= 1;
      render();
    }
  });

  next.addEventListener("click", async () => {
    if (state.step < steps.length - 1) {
      state.step += 1;
      render();
      return;
    }
    next.disabled = true;
    next.textContent = "Saving...";
    try {
      await QurioAPI.updateSettings({
        primary_subject: state.subject,
        learning_goal: state.goal,
        language: state.language,
        learner_level: state.level,
        daily_study_target: state.dailyGoal,
        onboarding_completed: true
      });
      localStorage.removeItem("qurio-onboarding-pending");
      window.location.href = "dashboard.html";
    } catch (error) {
      next.disabled = false;
      next.textContent = "Try again";
      QurioApp.toast(error.message, "error");
    }
  });

  render();
});
