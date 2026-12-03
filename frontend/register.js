// Реєстрація: POST /auth/register/, потім одразу вхід з тим самим паролем.
// Лист для підтвердження пошти сервер ставить у чергу сам.

const registerForm = document.getElementById("register-form");

// Автоматичний вхід після реєстрації. Помилка тут не перериває реєстрацію:
// якщо увійти не вдалося, користувач просто увійде сам
async function logInAfterRegistration(account) {
  try {
    const login = await sendRequest("/auth/login/", {
      method: "POST",
      body: {
        username: account.username,
        password: account.password
      },
      anonymous: true,
    });
    return login.ok && (await completeLogin(login.body));
  } catch (error) {
    return false;
  }
}

function showRegistrationDone(email, loggedIn) {
  renderHeader();
  setStatus(loggedIn ? "" : "Акаунт створено, але увійти автоматично не вдалося. Увійдіть вручну.");
  registerForm.hidden = true;
  document.querySelector(".auth-links").hidden = true;
  document.getElementById("register-email").textContent = email;
  document.getElementById("continue-link").href = loggedIn ?
    nextPage() :
    `login.html?next=${encodeURIComponent(nextPage())}`;
  document.getElementById("register-done").hidden = false;
}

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
    // Акаунт уже створено: що б не сталося з автоматичним входом, показуємо
    // успіх, а не помилку, інакше повторна відправка впаде на зайнятому імені
    const loggedIn = await logInAfterRegistration(account);
    showRegistrationDone(body.email, loggedIn);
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