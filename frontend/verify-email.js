// Сторінка з листа підтвердження: verify-email.html?uid=...&token=...
// Надсилає uid і token на POST /auth/verify-email/.

async function verifyEmail() {
  const params = new URLSearchParams(location.search);
  const uid = params.get("uid");
  const token = params.get("token");
  if (!uid || !token) {
    setStatus("Посилання неповне. Відкрийте його з листа ще раз.", true);
    return;
  }
  try {
    const {
      ok,
      body
    } = await sendRequest("/auth/verify-email/", {
      method: "POST",
      body: {
        uid,
        token
      },
      anonymous: true,
    });
    if (!ok) {
      setStatus(errorMessage(body, "Посилання недійсне або прострочене."), true);
      return;
    }
    // Якщо користувач уже увійшов, оновлюємо збережений профіль
    const user = getUser();
    if (user) {
      saveUser({
        ...user,
        email_verified: true
      });
    }
    setStatus("Пошту підтверджено. Дякуємо!");
    document.getElementById("next-link").hidden = false;
  } catch (error) {
    setStatus("Сервер недоступний. Оновіть сторінку, щоб спробувати ще раз.", true);
  }
}

renderHeader();
verifyEmail();