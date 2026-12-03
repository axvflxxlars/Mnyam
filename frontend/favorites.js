// Обране: рецепти, збережені кнопкою «В обране» (GET /favorites/).
// Лише для авторизованих.

renderHeader();
// Перевіряємо, що сесія справді жива, а не лише збережений ключ
ensureLoggedIn().then((loggedIn) => {
  if (!loggedIn) {
    return;
  }
  createRecipeList({
    grid: document.getElementById("recipes-grid"),
    status: document.getElementById("recipes-status"),
    more: document.getElementById("recipes-more"),
    path: "/favorites/",
    emptyText: "Ви ще нічого не зберегли. Натисніть «В обране» на сторінці рецепта.",
  });
}).catch(() => {
  const status = document.getElementById("recipes-status");
  status.textContent = "Сервер недоступний. Перевірте, чи запущений бекенд.";
  status.classList.add("error");
});