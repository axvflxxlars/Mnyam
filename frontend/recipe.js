// Сторінка рецепта: recipe.html?id=1. Доступна всім, навіть без входу.
// Автор бачить кнопки «Редагувати» й «Видалити», адміністратор — лише «Видалити».

const recipeId = new URLSearchParams(location.search).get("id");
const article = document.getElementById("recipe");

function servingsText(count) {
  const lastTwo = count % 100;
  const last = count % 10;
  if (last === 1 && lastTwo !== 11) {
    return `${count} порція`;
  }
  if (last >= 2 && last <= 4 && (lastTwo < 12 || lastTwo > 14)) {
    return `${count} порції`;
  }
  return `${count} порцій`;
}

function createFact(label, value) {
  const item = document.createElement("li");
  const term = document.createElement("span");
  term.className = "fact-label";
  term.textContent = label;
  const text = document.createElement("strong");
  text.textContent = value;
  item.append(term, text);
  return item;
}

function renderMedia(recipe) {
  const media = document.getElementById("recipe-media");
  if (recipe.image_url) {
    const image = document.createElement("img");
    image.src = recipe.image_url;
    image.alt = recipe.title;
    // Якщо фото не завантажилося, показуємо заглушку
    image.addEventListener("error", () => media.replaceChildren(createPlaceholder(recipe)));
    media.replaceChildren(image);
  } else {
    media.replaceChildren(createPlaceholder(recipe));
  }
}

function renderIngredients(recipe) {
  const list = document.getElementById("ingredients-list");
  list.replaceChildren(...recipe.ingredients.map((ingredient) => {
    const item = document.createElement("li");
    const name = document.createElement("span");
    name.textContent = ingredient.name;
    const amount = document.createElement("span");
    amount.className = "amount";
    amount.textContent = `${formatAmount(ingredient.amount)} ${ingredient.unit}`;
    item.append(name, amount);
    return item;
  }));
  document.getElementById("servings-note").textContent = `На ${servingsText(recipe.servings)}`;
}

function renderSteps(recipe) {
  const list = document.getElementById("steps-list");
  list.replaceChildren(...recipe.steps.map((step) => {
    const item = document.createElement("li");
    const number = document.createElement("span");
    number.className = "step-number";
    number.textContent = step.order;
    const text = document.createElement("p");
    text.textContent = step.text;
    item.append(number, text);
    return item;
  }));
}

function renderTags(recipe) {
  const list = document.getElementById("recipe-tags");
  list.replaceChildren(...(recipe.tags || []).map((tag) => {
    const item = document.createElement("li");
    const link = document.createElement("a");
    link.className = "tag";
    link.href = `index.html?tag=${encodeURIComponent(tag)}`;
    link.textContent = `#${tag}`;
    item.append(link);
    return item;
  }));
  list.hidden = list.children.length === 0;
}

function renderOwnerActions(recipe) {
  const user = getUser();
  if (!isLoggedIn() || !user) {
    return;
  }
  const isAuthor = user.id === recipe.author.id;
  // Змінювати рецепт може лише автор, видаляти — автор або адміністратор
  if (!isAuthor && !user.is_staff) {
    return;
  }

  const editLink = document.getElementById("edit-link");
  editLink.href = `recipe-form.html?id=${recipe.id}`;
  editLink.hidden = !isAuthor;
  document.getElementById("owner-actions").hidden = false;
}

function renderRecipe(recipe) {
  document.title = `${recipe.title} — Mnyam`;
  renderMedia(recipe);

  const category = document.getElementById("recipe-category");
  category.href = `index.html?category=${recipe.category.id}`;
  category.textContent = recipe.category.name;

  document.getElementById("recipe-title").textContent = recipe.title;
  document.getElementById("recipe-hidden").hidden = recipe.status !== "hidden";

  const description = document.getElementById("recipe-description");
  description.textContent = recipe.description;
  description.hidden = !recipe.description;

  const facts = [
    createFact("Час", formatTime(recipe.cooking_time)),
    createFact("Складність", DIFFICULTY[recipe.difficulty]),
    createFact("Порції", recipe.servings),
  ];
  if (typeof recipe.likes_count === "number") {
    facts.push(createFact("Лайки", formatCount(recipe.likes_count)));
  }
  document.getElementById("recipe-facts").replaceChildren(...facts);
  document.getElementById("recipe-author").replaceChildren(createAuthorLink(recipe.author));

  renderTags(recipe);
  renderIngredients(recipe);
  renderSteps(recipe);
  renderOwnerActions(recipe);

  setStatus("");
  document.getElementById("status").hidden = true;
  article.hidden = false;
}

async function loadRecipe() {
  if (!recipeId || !/^\d+$/.test(recipeId)) {
    setStatus("Рецепт не знайдено.", true);
    return;
  }
  try {
    const {
      ok,
      status,
      body
    } = await apiFetch(`/recipes/${recipeId}/`);
    if (status === 404) {
      setStatus("Рецепт не знайдено. Можливо, його видалили або приховали.", true);
      return;
    }
    if (!ok) {
      setStatus(errorMessage(body, "Не вдалося завантажити рецепт."), true);
      return;
    }
    renderRecipe(body);
  } catch (error) {
    setStatus("Сервер недоступний. Перевірте, чи запущений бекенд.", true);
  }
}

document.getElementById("delete-button").addEventListener("click", async (event) => {
  if (!confirm("Видалити рецепт? Цю дію не можна скасувати.")) {
    return;
  }
  const button = event.currentTarget;
  const status = document.getElementById("action-status");
  button.disabled = true;
  status.classList.remove("error");
  status.textContent = "Видалення...";
  try {
    const {
      ok,
      status: code,
      body
    } = await apiFetch(`/recipes/${recipeId}/`, {
      method: "DELETE"
    });
    if (code === 401) {
      goToLogin();
      return;
    }
    if (!ok) {
      status.textContent = errorMessage(body, "Не вдалося видалити рецепт.");
      status.classList.add("error");
      button.disabled = false;
      return;
    }
    location.href = "index.html";
  } catch (error) {
    status.textContent = "Сервер недоступний. Спробуйте ще раз.";
    status.classList.add("error");
    button.disabled = false;
  }
});

renderHeader();
loadRecipe();