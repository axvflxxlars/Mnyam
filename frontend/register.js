// Реєстрація: POST /auth/register/, потім одразу вхід з тим самим паролем.
// Лист для підтвердження пошти сервер ставить у чергу сам.

const registerForm = document.getElementById("register-form");

registerForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const data = new FormData(registerForm);
  const account = {
    username: String(data.get("username")).trim(),
    email: String(data.get("email")).trim(),
    password: String(data.get("password")),
  };
  const errors = {};
  if (!account.username) {
    errors.username = ["Вкажіть ім'я користувача."];
  }
  if (!account.email) {
    errors.email = ["Вкажіть email."];
  }
  if (!account.password) {
    errors.password = ["Вкажіть пароль."];
  } else if (account.password !== data.get("password_repeat")) {
    errors.password_repeat = ["Паролі не збігаються."];
  }
  showFieldErrors(registerForm, errors);
  if (Object.keys(errors).length > 0) {
    return;
  }

  const button = registerForm.querySelector("button[type=submit]");
  button.disabled = true;
  setStatus("Створюємо акаунт...");
  try {
    const {
      ok,
      body
    } = await sendRequest("/auth/register/", {
      method: "POST",
      body: account,
      anonymous: true,
    });
    if (!ok) {
      showFieldErrors(registerForm, fieldErrors(body));
      setStatus(errorMessage(body), true);
      return;
    }
    const login = await sendRequest("/auth/login/", {
      method: "POST",
      body: {
        username: account.username,
        password: account.password
      },
      anonymous: true,
    });
    if (login.ok) {
      await completeLogin(login.body);
      renderHeader();
    }
    setStatus("");
    registerForm.hidden = true;
    document.querySelector(".auth-links").hidden = true;
    document.getElementById("register-email").textContent = body.email;
    document.getElementById("continue-link").href = login.ok ? nextPage() : "login.html";
    document.getElementById("register-done").hidden = false;
  } catch (error) {
    setStatus("Сервер недоступний. Спробуйте ще раз.", true);
  } finally {
    button.disabled = false;
  }
});

if (!redirectIfLoggedIn()) {
  renderHeader();
  document.getElementById("login-link").href =
    `login.html?next=${encodeURIComponent(nextPage())}`;
}