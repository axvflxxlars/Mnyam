// Стрічка: рецепти авторів, за якими стежить користувач (GET /feed/),
// і самі автори (GET /following/). Лише для авторизованих.

async function loadFollowing() {
  const {
    ok,
    body
  } = await apiFetch("/following/?limit=100");
  if (!ok || body.total === 0) {
    return;
  }
  document.getElementById("following-list").replaceChildren(...body.data.map((author) => {
    const item = document.createElement("li");
    item.append(createAuthorLink(author));
    return item;
  }));
  document.getElementById("following").hidden = false;
}

renderHeader();
// Перевіряємо, що сесія справді жива, а не лише збережений ключ
ensureLoggedIn().then((loggedIn) => {
  if (!loggedIn) {
    return;
  }
  loadFollowing().catch(() => {});
  createRecipeList({
    grid: document.getElementById("recipes-grid"),
    status: document.getElementById("recipes-status"),
    more: document.getElementById("recipes-more"),
    path: "/feed/",
    emptyText: "Тут поки порожньо. Відкрийте профіль автора й натисніть «Стежити», і його нові рецепти з'являться тут.",
  });
}).catch(() => {
  const status = document.getElementById("recipes-status");
  status.textContent = "Сервер недоступний. Перевірте, чи запущений бекенд.";
  status.classList.add("error");
});