// Обране: рецепти, збережені кнопкою «В обране» (GET /favorites/).
// Лише для авторизованих.

renderHeader();
if (requireAuth()) {
  createRecipeList({
    grid: document.getElementById("recipes-grid"),
    status: document.getElementById("recipes-status"),
    more: document.getElementById("recipes-more"),
    path: "/favorites/",
    emptyText: "Ви ще нічого не зберегли. Натисніть «В обране» на сторінці рецепта.",
  });
}