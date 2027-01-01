document.addEventListener("DOMContentLoaded", () => {
  QurioApp.init("twin");
  async function load() {
    try {
      const twin = await QurioAPI.getLearningTwin();
      render(twin);
    } catch (error) {
      document.getElementById("twinHeadline").textContent = "Unable to build the twin";
      document.getElementById("twinSummary").textContent = error.message;
    }
  }

  function render(twin) {
    const dna = twin.dna || {};
    document.getElementById("twinHeadline").textContent =
      dna.primary_subject && dna.primary_subject !== "General"
        ? `${dna.primary_subject} learner · ${dna.learner_level} level`
        : `${dna.learner_level} learner`;
    document.getElementById("twinSummary").textContent =
      dna.learning_goal || "Build a consistent and evidence-based learning routine.";
    document.getElementById("twinStats").innerHTML = [
      ["Consistency", `${dna.consistency_score || 0}%`],
      ["Average study", `${dna.average_daily_minutes || 0} min/day`],
      ["Current streak", `${dna.current_streak || 0} days`],
      ["Response language", dna.preferred_language === "ta" ? "Tamil" : dna.preferred_language === "hi" ? "Hindi" : "English"],
    ].map(([label, value]) => `<div class="twin-stat"><span class="stat-label">${label}</span><strong>${QurioApp.escapeHtml(value)}</strong></div>`).join("");

    document.getElementById("twinRecommendations").innerHTML =
      (twin.recommendations || []).map(item => `
        <div class="recommendation">
          <strong>${QurioApp.escapeHtml(item.title)}</strong>
          <p style="color:var(--muted);margin:6px 0 0;font-size:13px">${QurioApp.escapeHtml(item.reason)}</p>
          <button class="btn btn-secondary correct-assessment" data-type="${item.type}" data-value="${QurioApp.escapeHtml(item.title)}" style="margin-top:10px">Correct this</button>
        </div>`).join("") ||
      QurioApp.empty("sparkles", "No recommendations yet", "Complete more activities to generate recommendations.");

    document.querySelectorAll(".correct-assessment").forEach(button => button.addEventListener("click", () => {
      document.getElementById("feedbackType").value = button.dataset.type;
      document.getElementById("feedbackValue").value = button.dataset.value;
      document.getElementById("feedbackCorrected").checked = true;
      document.getElementById("twinFeedbackForm").scrollIntoView({ behavior: "smooth" });
    }));

    const radar = twin.revision_radar || [];
    document.getElementById("revisionRadar").innerHTML = radar.length
      ? radar.map(item => `<div class="risk-row"><div><strong>${QurioApp.escapeHtml(item.topic)}</strong><p style="margin:4px 0 0;color:var(--muted);font-size:12px">${QurioApp.escapeHtml(item.reason)}</p></div><span class="badge badge-danger">${item.risk}% risk</span></div>`).join("")
      : QurioApp.empty("shield-check", "Low revision risk", "No measured topic currently needs immediate revision.");

    document.getElementById("conceptBridges").innerHTML =
      (twin.concept_bridges || []).map(item => `<div class="bridge-row"><div><strong>${QurioApp.escapeHtml(item.from)}</strong><span style="color:var(--muted)"> → ${QurioApp.escapeHtml(item.to)}</span><p style="margin:4px 0 0;color:var(--muted);font-size:12px">${QurioApp.escapeHtml(item.reason)}</p></div></div>`).join("") ||
      QurioApp.empty("network", "No concept bridges yet", "Complete topic-labelled quizzes to build concept connections.");

    const strengths = (twin.strengths || []).map(topic => `<span class="badge badge-success">${QurioApp.escapeHtml(topic)}</span>`).join(" ");
    const weaknesses = (twin.weaknesses || []).map(topic => `<span class="badge badge-danger">${QurioApp.escapeHtml(topic)}</span>`).join(" ");
    document.getElementById("twinTopics").innerHTML =
      `<p><strong>Strengths:</strong><br>${strengths || "Not enough evidence yet."}</p>` +
      `<p style="margin-bottom:0"><strong>Growth areas:</strong><br>${weaknesses || "No major weakness detected."}</p>`;
  }

  document.getElementById("twinFeedbackForm").addEventListener("submit", async event => {
    event.preventDefault();
    try {
      await QurioAPI.recordLearningTwinFeedback({
        recommendation_type: document.getElementById("feedbackType").value,
        recommendation_value: document.getElementById("feedbackValue").value.trim(),
        corrected: document.getElementById("feedbackCorrected").checked,
        note: document.getElementById("feedbackNote").value.trim()
      });
      event.target.reset();
      QurioApp.toast("Learning Twin correction saved", "success");
    } catch (error) {
      QurioApp.toast(error.message, "error");
    }
  });

  load();
});
