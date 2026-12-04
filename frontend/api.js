// Спільний код для всіх сторінок: адреса API, зберігання токенів,
// запити з автоматичним оновленням access-токена, помилки форм і шапка сайту.
// Контракт API описаний у README бекенду: https://github.com/axvflxxlars/Mnyam

// Зазвичай сторінки віддає сам Django, тож API на тій самій адресі.
// Якщо фронтенд запущено окремо (python -m http.server 5500), API шукаємо на порту 8000.
const API_URL = location.port === "5500" ?
  "http://127.0.0.1:8000/api/v1" :
  `${location.origin}/api/v1`;

// true: запити обробляє mock.js із тестовими даними, бекенд не потрібен.
// false: запити йдуть на справжній бекенд за адресою API_URL.
const USE_MOCK = false;

const ACCESS_KEY = "access_token";
const REFRESH_KEY = "refresh_token";
const USER_KEY = "user";

// ---------- Зберігання токенів ----------

function getAccessToken() {
  return localStorage.getItem(ACCESS_KEY);
}

function getRefreshToken() {
  return localStorage.getItem(REFRESH_KEY);
}

// Якщо в localStorage зіпсований запис, вважаємо, що даних користувача немає
function getUser() {
  try {
    return JSON.parse(localStorage.getItem(USER_KEY));
  } catch (error) {
    localStorage.removeItem(USER_KEY);
    return null;
  }
}

// POST /auth/login/ повертає лише токени, тому дані користувача
// після входу окремо беремо з GET /auth/me/ і зберігаємо через saveUser
function saveTokens(data) {
  localStorage.setItem(ACCESS_KEY, data.access);
  localStorage.setItem(REFRESH_KEY, data.refresh);
}

function saveUser(user) {
  localStorage.setItem(USER_KEY, JSON.stringify(user));
}

function clearAuth() {
  localStorage.removeItem(ACCESS_KEY);
  localStorage.removeItem(REFRESH_KEY);
  localStorage.removeItem(USER_KEY);
  // Сторінки, які показують щось лише після входу, оновлюються за цією подією
  window.dispatchEvent(new Event("auth-changed"));
}

// Вважаємо користувача авторизованим, поки в нього є refresh-токен.
// Якщо refresh уже прострочений, це з'ясується під час першого запиту.
function isLoggedIn() {
  return getRefreshToken() !== null;
}

// ---------- Чернетки ----------

// sessionStorage може бути недоступним (приватний режим, вимкнене сховище,
// переповнення). Тоді чернетки просто не зберігаються, а сторінка працює далі.
function draftGet(key) {
  try {
    return sessionStorage.getItem(key);
  } catch (error) {
    return null;
  }
}

function draftSet(key, value) {
  try {
    sessionStorage.setItem(key, value);
  } catch (error) {
    // Без чернетки, але без помилки
  }
}

function draftRemove(key) {
  try {
    sessionStorage.removeItem(key);
  } catch (error) {
    // Нічого видаляти
  }
}

// ---------- Перенаправлення ----------

// Поточна сторінка разом з параметрами, наприклад "recipe.html?id=1"
function currentPage() {
  const page = location.pathname.split("/").pop() || "index.html";
  return page + location.search;
}

function goToLogin() {
  location.href = `login.html?next=${encodeURIComponent(currentPage())}`;
}

// Сторінка, на яку треба повернутися після входу. Дозволяємо лише
// сторінки нашого сайту, щоб через ?next= не можна було перекинути
// користувача на чужий сайт.
function nextPage() {
  const next = new URLSearchParams(location.search).get("next");
  if (next && /^[\w-]+\.html(\?.*)?$/.test(next)) {
    return next;
  }
  return "index.html";
}

// Викликається на сторінках лише для авторизованих (стрічка, обране, форма рецепта)
function requireAuth() {
  if (!isLoggedIn()) {
    goToLogin();
    return false;
  }
  return true;
}

// Для сторінок, яким потрібен робочий вхід, а не лише збережений ключ:
// перевіряє сесію через GET /auth/me/ і оновлює збережені дані користувача.
// Якщо сесія прострочена, виходить з акаунта й відправляє на вхід.
async function ensureLoggedIn() {
  if (!requireAuth()) {
    return false;
  }
  const {
    ok,
    status,
    body
  } = await apiFetch("/auth/me/");
  if (status === 401) {
    clearAuth();
    goToLogin();
    return false;
  }
  if (ok) {
    saveUser(body);
  }
  return true;
}

// Викликається на сторінках входу й реєстрації
function redirectIfLoggedIn() {
  if (isLoggedIn()) {
    location.replace(nextPage());
    return true;
  }
  return false;
}

// ---------- Запити до API ----------

let refreshPromise = null;

// Отримує новий access-токен за refresh-токеном.
// Якщо одночасно кілька запитів отримали 401, оновлюємо токен лише один раз.
function refreshAccessToken() {
  if (!refreshPromise) {
    refreshPromise = sendRequest("/auth/refresh/", {
        method: "POST",
        body: {
          refresh: getRefreshToken()
        },
        anonymous: true,
      })
      .then(({
        ok,
        body
      }) => {
        if (!ok) {
          return false;
        }
        localStorage.setItem(ACCESS_KEY, body.access);
        return true;
      })
      .catch(() => false)
      .finally(() => {
        refreshPromise = null;
      });
  }
  return refreshPromise;
}

function buildRequest(options) {
  const headers = {};
  if (options.body !== undefined) {
    headers["Content-Type"] = "application/json";
  }
  const token = getAccessToken();
  if (token && !options.anonymous) {
    headers.Authorization = `Bearer ${token}`;
  }
  return {
    method: options.method || "GET",
    headers,
    body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
  };
}

// Один запит без повторів. Повертає { ok, status, body }.
async function sendRequest(path, options = {}) {
  const request = buildRequest(options);
  if (USE_MOCK) {
    await loadMock();
    return mockFetch(path, request);
  }

  const response = await fetch(`${API_URL}${path}`, request);
  return {
    ok: response.ok,
    status: response.status,
    body: await readBody(response),
  };
}

// mock.js з тестовими даними підвантажується лише в режимі USE_MOCK,
// тож зі справжнім API сторінки його не завантажують
let mockScript = null;

function loadMock() {
  if (!mockScript) {
    mockScript = new Promise((resolve, reject) => {
      const script = document.createElement("script");
      script.src = "mock.js";
      script.onload = resolve;
      script.onerror = () => reject(new Error("mock.js не завантажився"));
      document.head.append(script);
    });
  }
  return mockScript;
}

// Тіло відповіді: JSON від API або, якщо сервер повернув щось інше
// (HTML-сторінку помилки 500, порожню відповідь), об'єкт з текстом помилки
async function readBody(response) {
  if (response.status === 204) {
    return null;
  }
  const type = response.headers.get("Content-Type") || "";
  if (type.includes("application/json")) {
    try {
      return await response.json();
    } catch (error) {
      // Некоректний JSON обробляємо так само, як відповідь без JSON
    }
  }
  return {
    error: `Сервер відповів з помилкою ${response.status}. Спробуйте пізніше.`
  };
}


// Обгортка для всіх запитів сторінок. Якщо сервер відповів 401
// (access-токен прострочений), оновлює токен і повторює запит. Якщо оновити
// не вдалося, refresh теж прострочений: виходимо з акаунта й повторюємо запит
// без токена. Публічні сторінки так і працюватимуть далі, а захищені
// отримають 401 і перенаправлять на вхід.
//
// Приклад: const { ok, body } = await apiFetch("/recipes/?search=борщ");
async function apiFetch(path, options = {}) {
  let result = await sendRequest(path, options);

  if (result.status === 401 && getRefreshToken()) {
    const refreshed = await refreshAccessToken();
    if (!refreshed) {
      clearAuth();
      renderHeader();
    }
    result = await sendRequest(path, options);
  }

  return result;
}

// ---------- Помилки ----------

// Текст помилки з відповіді у форматі { "error": "...", "details": {...} }.
// Стандартний формат DRF { "detail": "..." } теж розуміємо.
function errorMessage(body, fallback = "Щось пішло не так. Спробуйте ще раз.") {
  return (body && (body.error || body.detail)) || fallback;
}

// Помилки полів з відповіді 400: { "details": { "title": [...] } }.
// Якщо обгортки error/details немає, помилки полів лежать прямо в тілі.
function fieldErrors(body) {
  if (!body || typeof body !== "object") {
    return {};
  }
  if (body.details && typeof body.details === "object") {
    return body.details;
  }
  return body.error || body.detail ? {} : body;
}

// Перетворює повідомлення з details (рядок, список або вкладений об'єкт)
// на звичайний текст
function formatMessages(value) {
  if (Array.isArray(value)) {
    return value.map(formatMessages).filter(Boolean).join(" ");
  }
  if (value && typeof value === "object") {
    return Object.entries(value)
      .map(([key, item]) => `${key}: ${formatMessages(item)}`)
      .join(" ");
  }
  return value ? String(value) : "";
}

// Показує під кожним полем форми помилку з details відповіді 400.
// Поле помилки: <p class="field-error" data-for="title"></p>
function showFieldErrors(form, details) {
  form.querySelectorAll(".field-error").forEach((element) => {
    const messages = details && details[element.dataset.for];
    element.textContent = formatMessages(messages);
  });
}

// Рядок статусу під заголовком сторінки: <p id="status" class="status"></p>
function setStatus(text, isError = false) {
  const element = document.getElementById("status");
  element.textContent = text;
  element.classList.toggle("error", isError);
}

// ---------- Шапка сайту ----------

// Сторінки входу й реєстрації та сторінки з посилань у листах
const AUTH_PAGES = ["login.html", "register.html", "verify-email.html", "reset-password.html"];

// Нова сторінка з'являється в меню, коли її додають у цей список.
// Третій елемент: true, якщо посилання показуємо лише авторизованим.
const NAV_LINKS = [
  ["index.html", "Каталог", false],
  ["feed.html", "Стрічка", true],
  ["favorites.html", "Обране", true],
  ["recipe-form.html", "Додати рецепт", true],
];

// Іконка лупи для полів пошуку
function searchIcon() {
  const icon = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  icon.setAttribute("width", "18");
  icon.setAttribute("height", "18");
  icon.setAttribute("viewBox", "0 0 24 24");
  icon.setAttribute("aria-hidden", "true");
  icon.innerHTML =
    '<circle cx="11" cy="11" r="7" fill="none" stroke="currentColor" stroke-width="2"/>' +
    '<path d="M20 20l-4-4" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>';
  return icon;
}

// Поле пошуку в шапці. На головній його немає: там великий блок пошуку.
// Пошук із будь-якої сторінки відкриває каталог із результатами.
function createHeaderSearch() {
  const form = document.createElement("form");
  form.className = "header-search";
  form.action = "index.html";
  form.setAttribute("role", "search");

  const field = document.createElement("label");
  field.className = "search-field";

  const input = document.createElement("input");
  input.type = "search";
  input.name = "search";
  input.placeholder = "Що хочете приготувати?";
  input.setAttribute("aria-label", "Пошук рецептів");

  field.append(searchIcon(), input);
  form.append(field);
  return form;
}

const THEME_KEY = "theme";

function currentTheme() {
  return document.documentElement.dataset.theme === "dark" ? "dark" : "light";
}

function applyTheme(theme) {
  if (theme === "dark") {
    document.documentElement.dataset.theme = "dark";
  } else {
    delete document.documentElement.dataset.theme;
  }
  try {
    localStorage.setItem(THEME_KEY, theme);
  } catch (error) {
    // Сховище може бути недоступним; тема все одно вже застосована
  }
}

// У світлій темі показуємо місяць (перехід у темну), у темній - сонце
function themeIcon(theme) {
  const icon = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  icon.setAttribute("width", "18");
  icon.setAttribute("height", "18");
  icon.setAttribute("viewBox", "0 0 24 24");
  icon.setAttribute("aria-hidden", "true");
  icon.innerHTML =
    theme === "dark" ?
    '<circle cx="12" cy="12" r="4.2" fill="currentColor"/>' +
    '<path d="M12 2.6v2.8M12 18.6v2.8M2.6 12h2.8M18.6 12h2.8' +
    'M5.1 5.1l2 2M16.9 16.9l2 2M18.9 5.1l-2 2M7.1 16.9l-2 2" ' +
    'stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>' :
    '<path d="M20.6 14.4A8.6 8.6 0 0 1 9.6 3.4a8.6 8.6 0 1 0 11 11z" fill="currentColor"/>';
  return icon;
}

// Перемикач теми: іконка без підпису, ліворуч від імені користувача
function createThemeToggle() {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "theme-toggle";

  const paint = () => {
    const theme = currentTheme();
    const next = theme === "dark" ? "світлу" : "темну";
    button.replaceChildren(themeIcon(theme));
    button.setAttribute("aria-label", `Увімкнути ${next} тему`);
    button.title = `Увімкнути ${next} тему`;
  };

  button.addEventListener("click", () => {
    applyTheme(currentTheme() === "dark" ? "light" : "dark");
    paint();
  });

  paint();
  return button;
}

function renderHeader() {
  const nav = document.getElementById("nav");
  nav.replaceChildren();

  for (const [href, text, onlyForUsers] of NAV_LINKS) {
    if (onlyForUsers && !isLoggedIn()) {
      continue;
    }
    const link = document.createElement("a");
    link.className = "nav-link";
    link.href = href;
    link.textContent = text;
    nav.append(link);
  }

  const page = location.pathname.split("/").pop() || "index.html";
  if (page !== "index.html") {
    nav.append(createHeaderSearch());
  }

  const account = document.createElement("div");
  account.className = "account";
  account.append(createThemeToggle());

  if (isLoggedIn()) {
    // Ім'я веде на власний профіль
    const name = document.createElement("a");
    const user = getUser();
    name.className = "user-name";
    name.href = user ? `profile.html?id=${user.id}` : "profile.html";
    name.textContent = user ? user.username : "Профіль";

    const logoutButton = document.createElement("button");
    logoutButton.type = "button";
    logoutButton.className = "outline";
    logoutButton.textContent = "Вийти";
    logoutButton.addEventListener("click", () => {
      clearAuth();
      location.href = "index.html";
    });

    account.append(name, logoutButton);
  } else {
    // На сторінках входу, реєстрації й сторінках з посилань у листах зберігаємо
    // наявний ?next=, а не ведемо назад на саму цю сторінку
    const isAuthPage = AUTH_PAGES.includes(page);
    const next = encodeURIComponent(isAuthPage ? nextPage() : currentPage());

    const loginLink = document.createElement("a");
    loginLink.className = "button outline";
    loginLink.href = `login.html?next=${next}`;
    loginLink.textContent = "Увійти";

    const registerLink = document.createElement("a");
    registerLink.className = "button";
    registerLink.href = `register.html?next=${next}`;
    registerLink.textContent = "Реєстрація";

    account.append(loginLink, registerLink);
  }

  // Якщо пошуку в шапці немає, кнопки входу все одно притискаємо вправо
  if (page === "index.html") {
    account.style.marginLeft = "auto";
  }
  nav.append(account);
}

// ---------- Картки рецептів ----------

const DIFFICULTY = {
  easy: "легко",
  medium: "середньо",
  hard: "складно",
};

// Кількість лайків коротко: 950, 1,2 тис., 62 тис.
function formatCount(value) {
  if (value < 1000) {
    return String(value);
  }
  const thousands = value / 1000;
  const rounded = thousands < 10 ? thousands.toFixed(1).replace(".", ",") : Math.round(thousands);
  return `${rounded} тис.`;
}

// Час приготування: 45 хв, 1 год, 3 год 30 хв
function formatTime(minutes) {
  if (minutes < 60) {
    return `${minutes} хв`;
  }
  const hours = Math.floor(minutes / 60);
  const rest = minutes % 60;
  return rest ? `${hours} год ${rest} хв` : `${hours} год`;
}

// Кількість інгредієнта: 2, 0,5, 1,25
function formatAmount(value) {
  return Number(value).toLocaleString("uk-UA", {
    maximumFractionDigits: 2
  });
}

// Список категорій: GET /categories/ повертає масив,
// старий формат { data: [...] } теж підтримуємо
function categoryList(body) {
  return Array.isArray(body) ? body : (body && body.data) || [];
}

function heartIcon() {
  const icon = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  icon.setAttribute("width", "15");
  icon.setAttribute("height", "15");
  icon.setAttribute("viewBox", "0 0 24 24");
  icon.setAttribute("aria-hidden", "true");
  icon.innerHTML =
    '<path d="M12 20s-7-4.4-7-10a4 4 0 0 1 7-2.6A4 4 0 0 1 19 10c0 5.6-7 10-7 10z" ' +
    'fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/>';
  return icon;
}

function createPill(text, className = "") {
  const pill = document.createElement("span");
  pill.className = `pill ${className}`.trim();
  pill.textContent = text;
  return pill;
}

// Кольорова заглушка з першою літерою назви, поки в рецепта немає фото
function createPlaceholder(recipe) {
  const placeholder = document.createElement("div");
  placeholder.className = `recipe-placeholder tone-${recipe.category.id % 5}`;
  placeholder.textContent = recipe.title.charAt(0);
  return placeholder;
}

// Посилання на профіль автора з кружечком-аватаркою
function createAuthorLink(author) {
  const link = document.createElement("a");
  link.className = "author";
  link.href = `profile.html?id=${author.id}`;

  const avatar = document.createElement("span");
  avatar.className = "avatar";
  avatar.textContent = author.username.charAt(0);

  const name = document.createElement("span");
  name.textContent = author.username;

  link.append(avatar, name);
  return link;
}

// Картка рецепта для будь-якого списку: каталог, стрічка, обране, профіль автора.
// Приймає елемент списку у форматі GET /recipes/.
function createRecipeCard(recipe) {
  const item = document.createElement("li");

  const card = document.createElement("a");
  card.className = "recipe-card";
  card.href = `recipe.html?id=${recipe.id}`;

  const media = document.createElement("div");
  media.className = "recipe-media";

  if (recipe.image_url) {
    const image = document.createElement("img");
    image.src = recipe.image_url;
    image.alt = "";
    image.loading = "lazy";
    // Якщо фото не завантажилося (немає мережі, битий URL), показуємо ту саму
    // заглушку з літерою, що й для рецепта без фото
    image.addEventListener(
      "error",
      () => image.replaceWith(createPlaceholder(recipe)), {
        once: true
      },
    );
    media.append(image);
  } else {
    media.append(createPlaceholder(recipe));
  }

  const pills = document.createElement("div");
  pills.className = "pills";
  pills.append(
    createPill(formatTime(recipe.cooking_time)),
    createPill(DIFFICULTY[recipe.difficulty], recipe.difficulty),
  );

  media.append(pills);

  // Лайки з'являться в API разом із застосунком social
  if (typeof recipe.likes_count === "number") {
    const likes = document.createElement("span");
    likes.className = "likes";
    likes.setAttribute("aria-label", `Лайків: ${recipe.likes_count}`);
    likes.append(heartIcon(), formatCount(recipe.likes_count));
    media.append(likes);
  }

  const title = document.createElement("h3");
  title.className = "recipe-title";
  title.textContent = recipe.title;

  card.append(media, title);

  // Автор — окреме посилання на профіль, тому воно поза посиланням на рецепт
  item.append(card, createAuthorLink(recipe.author));
  return item;
}

// ---------- Вхід ----------

// Після успішного входу: зберігаємо токени й профіль з GET /auth/me/.
// Якщо профіль отримати не вдалося, вхід не вважається завершеним: токени
// прибираємо, щоб не лишити користувача напівавторизованим. Повертає true або false.
async function completeLogin(tokens) {
  saveTokens(tokens);
  try {
    const {
      ok,
      body
    } = await apiFetch("/auth/me/");
    if (ok) {
      saveUser(body);
      return true;
    }
  } catch (error) {
    // Обробляємо так само, як невдалу відповідь
  }
  clearAuth();
  return false;
}

// ---------- Списки рецептів з кнопкою «Показати ще» ----------

// Показує рецепти з будь-якого списку API з пагінацією: стрічка, обране,
// рецепти автора. Повертає функцію, яка перезавантажує список з початку.
function createRecipeList({
  grid,
  status,
  more,
  path,
  emptyText,
  limit = 12
}) {
  let page = 0;

  async function load(reset = false) {
    if (reset) {
      page = 0;
      grid.replaceChildren();
    }
    more.disabled = true;
    status.classList.remove("error");
    if (page === 0) {
      status.textContent = "Завантаження...";
    }
    try {
      const separator = path.includes("?") ? "&" : "?";
      const {
        ok,
        status: code,
        body
      } = await apiFetch(`${path}${separator}page=${page + 1}&limit=${limit}`);
      if (code === 401) {
        goToLogin();
        return;
      }
      if (!ok) {
        status.textContent = errorMessage(body, "Не вдалося завантажити рецепти.");
        status.classList.add("error");
        return;
      }
      page = body.page;
      grid.append(...body.data.map(createRecipeCard));
      status.textContent = body.total === 0 ? emptyText : "";
      more.hidden = grid.children.length >= body.total;
    } catch (error) {
      status.textContent = "Сервер недоступний. Перевірте, чи запущений бекенд.";
      status.classList.add("error");
    } finally {
      more.disabled = false;
    }
  }

  more.addEventListener("click", () => load());
  load(true);
  return () => load(true);
}