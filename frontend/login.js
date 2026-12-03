// Вхід: POST /auth/login/ повертає токени, потім GET /auth/me/ — дані користувача.
// Після входу повертаємо на сторінку з ?next= (наприклад, на форму рецепта).

const loginForm = document.getElementById("login-form");

loginForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const data = new FormData(loginForm);
  const credentials = {
    username: String(data.get("username")).trim(),
    password: String(data.get("password")),
  };
  const errors = {};
  if (!credentials.username) {
    errors.username = ["Вкажіть ім'я користувача."];
  }
  if (!credentials.password) {
    errors.password = ["Вкажіть пароль."];
  }
  showFieldErrors(loginForm, errors);
  if (Object.keys(errors).length > 0) {
    return;
  }

  const button = loginForm.querySelector("button[type=submit]");
  button.disabled = true;
  setStatus("Вхід...");
  try {
    const {
      ok,
      status,
      body
    } = await sendRequest("/auth/login/", {
      method: "POST",
      body: credentials,
      anonymous: true,
    });
    if (!ok) {
      showFieldErrors(loginForm, fieldErrors(body));
      setStatus(status === 401 ? "Неправильне ім'я користувача або пароль." : errorMessage(body), true);
      return;
    }
    if (!(await completeLogin(body))) {
      setStatus("Не вдалося завантажити профіль. Спробуйте увійти ще раз.", true);
      return;
    }
    location.replace(nextPage());
  } catch (error) {
    setStatus("Сервер недоступний. Спробуйте ще раз.", true);
  } finally {
    button.disabled = false;
  }
});

if (!redirectIfLoggedIn()) {
  renderHeader();
  // Посилання на реєстрацію зберігає сторінку, куди треба повернутися
  document.getElementById("register-link").href =
    `register.html?next=${encodeURIComponent(nextPage())}`;
}