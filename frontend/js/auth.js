document.addEventListener("DOMContentLoaded", () => {
  if (window.lucide) lucide.createIcons();

  document.querySelectorAll("[data-toggle-password]").forEach(button => {
    button.addEventListener("click", () => {
      const input = document.getElementById(button.dataset.togglePassword);
      const show = input.type === "password";
      input.type = show ? "text" : "password";
      button.setAttribute("aria-label", show ? "Hide password" : "Show password");
      button.innerHTML = `<i data-lucide="${show ? "eye-off" : "eye"}"></i>`;
      if (window.lucide) lucide.createIcons();
    });
  });

  const loginForm = document.getElementById("loginForm");
  if (loginForm) setupLogin(loginForm);
  const registerForm = document.getElementById("registerForm");
  if (registerForm) setupRegister(registerForm);
  const forgotForm = document.getElementById("forgotForm");
  if (forgotForm) setupForgotPassword(forgotForm);
  const resetForm = document.getElementById("resetForm");
  if (resetForm) setupResetPassword(resetForm);

  function emailValid(value) { return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value.trim()); }
  function setFieldError(input, errorElement, message) {
    input.classList.toggle("invalid", Boolean(message));
    errorElement.textContent = message || "";
  }
  function showAlert(id, message, type) {
    const alert = document.getElementById(id);
    alert.className = `auth-alert visible ${type}`;
    alert.textContent = message;
  }
  function setLoading(button, loading, label) {
    button.disabled = loading;
    button.innerHTML = loading ? '<span class="auth-spinner" aria-label="Loading"></span>' : label;
  }

  function setupLogin(form) {
    const email = document.getElementById("loginEmail");
    const password = document.getElementById("loginPassword");
    const submit = document.getElementById("loginSubmit");
    const rememberedEmail = localStorage.getItem("qurio-remembered-email");
    if (rememberedEmail) { email.value = rememberedEmail; document.getElementById("rememberMe").checked = true; }

    function validate(showErrors = true) {
      const emailError = !email.value.trim() ? "Email is required." : !emailValid(email.value) ? "Enter a valid email address." : "";
      const passwordError = !password.value ? "Password is required." : "";
      if (showErrors) {
        setFieldError(email, document.getElementById("loginEmailError"), emailError);
        setFieldError(password, document.getElementById("loginPasswordError"), passwordError);
      }
      submit.disabled = Boolean(emailError || passwordError);
      return !emailError && !passwordError;
    }
    email.addEventListener("input", () => validate());
    password.addEventListener("input", () => validate());
    validate();

    form.addEventListener("submit", async event => {
      event.preventDefault();
      if (!validate(true)) return;
      setLoading(submit, true, "Sign in");
      showAlert("loginAlert", "", "success");
      document.getElementById("loginAlert").className = "auth-alert";
      try {
        await QurioAPI.login({ email: email.value.trim(), password: password.value });
        if (document.getElementById("rememberMe").checked) localStorage.setItem("qurio-remembered-email", email.value.trim());
        else localStorage.removeItem("qurio-remembered-email");
        try {
          const settings = await QurioAPI.getSettings();
          window.location.href = settings.onboarding_completed ? "dashboard.html" : "onboarding.html";
        } catch (_error) {
          window.location.href = "dashboard.html";
        }
      } catch (error) {
        showAlert("loginAlert", error.message, "error");
      } finally {
        setLoading(submit, false, "Sign in");
      }
    });
  }

  function passwordRules(password) {
    return {
      length: password.length >= 8,
      upper: /[A-Z]/.test(password),
      lower: /[a-z]/.test(password),
      number: /\d/.test(password)
    };
  }

  function setupRegister(form) {
    const name = document.getElementById("fullName");
    const email = document.getElementById("registerEmail");
    const password = document.getElementById("registerPassword");
    const confirm = document.getElementById("confirmPassword");
    const terms = document.getElementById("terms");
    const submit = document.getElementById("registerSubmit");

    function updateStrength() {
      const rules = passwordRules(password.value);
      const score = Object.values(rules).filter(Boolean).length;
      const bars = document.querySelectorAll(".strength-bar");
      bars.forEach((bar, index) => {
        bar.className = "strength-bar";
        if (index < score) bar.classList.add("active", score <= 2 ? "weak" : score === 3 ? "medium" : "strong");
      });
      const label = document.getElementById("strengthLabel");
      label.textContent = !password.value ? "Use 8+ characters with upper, lower and number" : score === 4 ? "Strong password" : score === 3 ? "Medium strength" : "Weak password";
    }

    function validate(showErrors = true) {
      const nameError = name.value.trim().length < 2 ? "Enter your full name." : "";
      const emailError = !email.value.trim() ? "Email is required." : !emailValid(email.value) ? "Enter a valid email address." : "";
      const rules = passwordRules(password.value);
      const passwordError = !password.value ? "Password is required." : !Object.values(rules).every(Boolean) ? "Password must meet all four requirements." : "";
      const confirmError = !confirm.value ? "Please confirm your password." : confirm.value !== password.value ? "Passwords do not match." : "";
      if (showErrors) {
        setFieldError(name, document.getElementById("fullNameError"), nameError);
        setFieldError(email, document.getElementById("registerEmailError"), emailError);
        setFieldError(password, document.getElementById("registerPasswordError"), passwordError);
        setFieldError(confirm, document.getElementById("confirmPasswordError"), confirmError);
      }
      updateStrength();
      const valid = !nameError && !emailError && !passwordError && !confirmError && terms.checked;
      submit.disabled = !valid;
      return valid;
    }
    [name,email,password,confirm].forEach(input => input.addEventListener("input", () => validate()));
    terms.addEventListener("change", () => validate());
    validate();

    form.addEventListener("submit", async event => {
      event.preventDefault();
      if (!validate(true)) return;
      setLoading(submit, true, "Create account");
      try {
        const result = await QurioAPI.register({ name: name.value.trim(), email: email.value.trim(), password: password.value });
        const card = document.getElementById("registerCard");
        const message = result?.message || "Your account was created successfully.";
        localStorage.setItem("qurio-onboarding-pending", "true");
        card.innerHTML = `<div class="auth-success"><span class="success-icon"><i data-lucide="circle-check" width="34" height="34"></i></span><h2>Account created</h2><p>${QurioApp.escapeHtml(message)}</p><a class="btn btn-primary auth-submit" style="margin-top:18px" href="login.html">Continue to sign in</a></div>`;
        if (window.lucide) lucide.createIcons();
      } catch (error) {
        showAlert("registerAlert", error.message, "error");
      } finally {
        if (document.body.contains(submit)) setLoading(submit, false, "Create account");
      }
    });
  }

  function setupForgotPassword(form) {
    const email = document.getElementById("forgotEmail");
    const submit = document.getElementById("forgotSubmit");
    function validate() {
      const error = !email.value.trim() ? "Email is required." : !emailValid(email.value) ? "Enter a valid email address." : "";
      setFieldError(email, document.getElementById("forgotEmailError"), error);
      submit.disabled = Boolean(error);
      return !error;
    }
    email.addEventListener("input", validate);
    validate();
    form.addEventListener("submit", async event => {
      event.preventDefault();
      if (!validate()) return;
      setLoading(submit, true, "Send reset link");
      try {
        const result = await QurioAPI.forgotPassword({ email: email.value.trim() });
        const message = result?.message || "If this email is registered, a password reset link was sent.";
        showAlert("forgotAlert", message, "success");
      } catch (error) {
        showAlert("forgotAlert", error.message, "error");
      } finally {
        setLoading(submit, false, "Send reset link");
        validate();
      }
    });
  }

  function setupResetPassword(form) {
    const token = new URLSearchParams(window.location.search).get("token") || "";
    const password = document.getElementById("resetPassword");
    const confirm = document.getElementById("resetConfirmPassword");
    const submit = document.getElementById("resetSubmit");
    if (!token) {
      showAlert("resetAlert", "This password reset link is invalid or missing.", "error");
      submit.disabled = true;
      return;
    }

    function validate() {
      const rules = passwordRules(password.value);
      const passwordError = !password.value
        ? "Password is required."
        : !Object.values(rules).every(Boolean)
          ? "Password must include 8+ characters with uppercase, lowercase and a number."
          : "";
      const confirmError = !confirm.value
        ? "Please confirm your password."
        : confirm.value !== password.value
          ? "Passwords do not match."
          : "";
      setFieldError(password, document.getElementById("resetPasswordError"), passwordError);
      setFieldError(confirm, document.getElementById("resetConfirmPasswordError"), confirmError);
      submit.disabled = Boolean(!token || passwordError || confirmError);
      return !passwordError && !confirmError && Boolean(token);
    }

    [password, confirm].forEach(input => input.addEventListener("input", validate));
    validate();
    form.addEventListener("submit", async event => {
      event.preventDefault();
      if (!validate()) return;
      setLoading(submit, true, "Reset password");
      try {
        await QurioAPI.resetPassword({ token, password: password.value });
        document.getElementById("resetCard").innerHTML =
          '<div class="auth-success"><h2>Password updated</h2><p>You can now sign in with your new password.</p><a class="btn btn-primary auth-submit" href="login.html">Return to sign in</a></div>';
      } catch (error) {
        showAlert("resetAlert", error.message, "error");
      } finally {
        if (document.body.contains(submit)) setLoading(submit, false, "Reset password");
      }
    });
  }
});
