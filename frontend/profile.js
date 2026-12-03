// Публічний профіль автора: profile.html?id=3. Доступний усім.
// Інші бачать кнопку «Стежити», власник — свої дані й форму їх зміни.

const profileId = new URLSearchParams(location.search).get("id") ||
  (getUser() ? String(getUser().id) : null);
const followButton = document.getElementById("follow-button");
let profile = null;

function joinedText(value) {
  // "3 грудня 2026 р." → "На Mnyam з 3 грудня 2026 року"
  const date = new Date(value).toLocaleDateString("uk-UA", {
    day: "numeric",
    month: "long",
    year: "numeric",
  });
  return `На Mnyam з ${date.replace(/\s*р\.$/, "")} року`;
}

function createStat(label, value) {
  const item = document.createElement("li");
  const term = document.createElement("span");
  term.className = "fact-label";
  term.textContent = label;
  const number = document.createElement("strong");
  number.textContent = formatCount(value);
  item.append(term, number);
  return item;
}

function renderStats() {
  document.getElementById("profile-stats").replaceChildren(
    createStat("Рецепти", profile.recipes_count),
    createStat("Підписники", profile.followers_count),
    createStat("Підписки", profile.following_count),
    createStat("Лайки рецептів", profile.likes_received),
  );
}

function setFollowed(followed) {
  profile.is_followed = followed;
  followButton.textContent = followed ? "Ви стежите" : "Стежити";
  followButton.classList.toggle("outline", followed);
  followButton.setAttribute("aria-pressed", String(followed));
}

async function toggleFollow() {
  if (!isLoggedIn()) {
    goToLogin();
    return;
  }
  const status = document.getElementById("follow-status");
  const followed = profile.is_followed;
  followButton.disabled = true;
  status.textContent = "";
  try {
    const {
      ok,
      status: code,
      body
    } = await apiFetch(`/users/${profile.id}/follow/`, {
      method: followed ? "DELETE" : "POST",
    });
    if (code === 401) {
      goToLogin();
      return;
    }
    if (!ok) {
      status.textContent = errorMessage(body);
      status.classList.add("error");
      return;
    }
    profile.followers_count += followed ? -1 : 1;
    setFollowed(!followed);
    renderStats();
  } catch (error) {
    status.textContent = "Сервер недоступний. Спробуйте ще раз.";
    status.classList.add("error");
  } finally {
    followButton.disabled = false;
  }
}

// ---------- Власний акаунт ----------

const accountForm = document.getElementById("account-form");

function renderEmailNote(me) {
  document.getElementById("email-note").textContent = me.email_verified ?
    `Пошту ${me.email} підтверджено.` :
    `Пошту ${me.email} ще не підтверджено: перейдіть за посиланням з листа.`;
}

async function loadAccount() {
  const {
    ok,
    body
  } = await apiFetch("/auth/me/");
  if (!ok) {
    return;
  }
  saveUser(body);
  accountForm.elements.username.value = body.username;
  accountForm.elements.email.value = body.email;
  renderEmailNote(body);
  document.getElementById("account").hidden = false;
}

accountForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const status = document.getElementById("account-status");
  const button = accountForm.querySelector("button[type=submit]");
  const changes = {
    username: accountForm.elements.username.value.trim(),
    email: accountForm.elements.email.value.trim(),
  };
  button.disabled = true;
  status.classList.remove("error");
  status.textContent = "Збереження...";
  try {
    const {
      ok,
      status: code,
      body
    } = await apiFetch("/auth/me/", {
      method: "PATCH",
      body: changes,
    });
    if (code === 401) {
      goToLogin();
      return;
    }
    if (!ok) {
      showFieldErrors(accountForm, fieldErrors(body));
      status.textContent = errorMessage(body);
      status.classList.add("error");
      return;
    }
    showFieldErrors(accountForm, {});
    saveUser(body);
    renderHeader();
    renderEmailNote(body);
    document.getElementById("profile-name").textContent = body.username;
    document.getElementById("profile-avatar").textContent = body.username.charAt(0);
    status.textContent = body.email_verified ?
      "Збережено." :
      "Збережено. На нову пошту надіслано лист для підтвердження.";
  } catch (error) {
    status.textContent = "Сервер недоступний. Спробуйте ще раз.";
    status.classList.add("error");
  } finally {
    button.disabled = false;
  }
});

// ---------- Завантаження ----------

function renderProfile() {
  const user = getUser();
  const isOwner = isLoggedIn() && user && user.id === profile.id;

  document.title = `${profile.username} — Mnyam`;
  document.getElementById("profile-avatar").textContent = profile.username.charAt(0);
  document.getElementById("profile-name").textContent = profile.username;
  document.getElementById("profile-since").textContent = joinedText(profile.date_joined);
  document.getElementById("recipes-title").textContent = isOwner ? "Мої рецепти" : "Рецепти автора";
  renderStats();

  followButton.hidden = isOwner;
  document.getElementById("new-recipe-link").hidden = !isOwner;
  if (!isOwner) {
    setFollowed(profile.is_followed);
  }
  if (isOwner) {
    loadAccount().catch(() => {});
  }

  createRecipeList({
    grid: document.getElementById("recipes-grid"),
    status: document.getElementById("recipes-status"),
    more: document.getElementById("recipes-more"),
    path: `/users/${profile.id}/recipes/`,
    emptyText: isOwner ?
      "Ви ще не опублікували жодного рецепта." : "Автор ще не опублікував жодного рецепта.",
  });

  document.getElementById("status").hidden = true;
  document.getElementById("profile").hidden = false;
}

async function loadProfile() {
  // Без id гість не має чий профіль показати, тож пропонуємо увійти й побачити свій.
  // Неправильний id — це просто неіснуючий користувач, без переходу на вхід
  if (!profileId) {
    goToLogin();
    return;
  }
  if (!/^\d+$/.test(profileId)) {
    setStatus("Користувача не знайдено.", true);
    return;
  }
  try {
    const {
      ok,
      status,
      body
    } = await apiFetch(`/users/${profileId}/`);
    if (status === 404) {
      setStatus("Користувача не знайдено.", true);
      return;
    }
    if (!ok) {
      setStatus(errorMessage(body, "Не вдалося завантажити профіль."), true);
      return;
    }
    profile = body;
    renderProfile();
  } catch (error) {
    setStatus("Сервер недоступний. Перевірте, чи запущений бекенд.", true);
  }
}

followButton.addEventListener("click", toggleFollow);

renderHeader();
loadProfile();