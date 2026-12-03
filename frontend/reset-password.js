// Відновлення пароля у два кроки.
// Без параметрів: форма email → POST /auth/password-reset/ (лист з посиланням).
// З листа (?uid=...&token=...): новий пароль → POST /auth/password-reset/confirm/.

const params = new URLSearchParams(location.search);
const uid = params.get("uid");
const token = params.get("token");
const requestForm = document.getElementById("request-form");
const confirmForm = document.getElementById("confirm-form");

requestForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const email = String(new FormData(requestForm).get("email")).trim();
  if (!email) {
    showFieldErrors(requestForm, {
      email: ["Вкажіть email."]
    });
    return;
  }
  const button = requestForm.querySelector("button[type=submit]");
  button.disabled = true;
  try {
    const {
      ok,
      body
    } = await sendRequest("/auth/password-reset/", {
      method: "POST",
      body: {
        email
      },
      anonymous: true,
    });
    if (!ok) {
      showFieldErrors(requestForm, fieldErrors(body));
      setStatus(errorMessage(body), true);
      return;
    }
    // Сервер не каже, чи існує такий акаунт, тож і ми не кажемо
    requestForm.hidden = true;
    setStatus(`Якщо акаунт з поштою ${email} існує, ми надіслали на неї посилання для нового пароля.`);
  } catch (error) {
    setStatus("Сервер недоступний. Спробуйте ще раз.", true);
  } finally {
    button.disabled = false;
  }
});

confirmForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const data = new FormData(confirmForm);
  const password = String(data.get("new_password"));
  const errors = {};
  if (!password) {
    errors.new_password = ["Вкажіть новий пароль."];
  } else if (password !== data.get("password_repeat")) {
    errors.password_repeat = ["Паролі не збігаються."];
  }
  showFieldErrors(confirmForm, errors);
  if (Object.keys(errors).length > 0) {
    return;
  }
  const button = confirmForm.querySelector("button[type=submit]");
  button.disabled = true;
  try {
    const {
      ok,
      body
    } = await sendRequest("/auth/password-reset/confirm/", {
      method: "POST",
      body: {
        uid,
        token,
        new_password: password
      },
      anonymous: true,
    });
    if (!ok) {
      showFieldErrors(confirmForm, fieldErrors(body));
      setStatus(errorMessage(body), true);
      return;
    }
    // Сервер відкликав усі старі сесії, тож виходимо й тут
    clearAuth();
    renderHeader();
    confirmForm.hidden = true;
    setStatus("Пароль змінено. Увійдіть з новим паролем.");
    document.getElementById("login-link").hidden = false;
  } catch (error) {
    setStatus("Сервер недоступний. Спробуйте ще раз.", true);
  } finally {
    button.disabled = false;
  }
});

renderHeader();
if (uid && token) {
  confirmForm.hidden = false;
} else {
  requestForm.hidden = false;
}