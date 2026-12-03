// Форма рецепта лише для авторизованих.
// recipe-form.html — новий рецепт (POST /recipes/),
// recipe-form.html?id=1 — редагування свого рецепта (PUT /recipes/1/).

const editId = new URLSearchParams(location.search).get("id");
const form = document.getElementById("recipe-form");
const ingredientRows = document.getElementById("ingredient-rows");
const stepRows = document.getElementById("step-rows");
const ingredientOptions = document.getElementById("ingredient-options");
const submitButton = document.getElementById("submit-button");

// Назва інгредієнта → id. Наповнюється з відповідей /ingredients/?search=
const knownIngredients = new Map();

// ---------- Інгредієнти ----------

function rememberIngredients(items) {
  for (const item of items) {
    knownIngredients.set(item.name.toLowerCase(), item.id);
  }
}

let searchTimer = null;
let lastSearch = 0;

// Підказки для поля інгредієнта: шукаємо на сервері за введеним текстом
function suggestIngredients(text) {
  clearTimeout(searchTimer);
  const query = text.trim();
  if (!query) {
    return;
  }
  searchTimer = setTimeout(async () => {
    const searchId = ++lastSearch;
    try {
      const params = new URLSearchParams({
        search: query,
        limit: "10"
      });
      const {
        ok,
        body
      } = await apiFetch(`/ingredients/?${params}`);
      if (!ok || searchId !== lastSearch) {
        return;
      }
      rememberIngredients(body.data);
      ingredientOptions.replaceChildren(...body.data.map((item) => {
        const option = document.createElement("option");
        option.value = item.name;
        return option;
      }));
    } catch (error) {
      // Без підказок форма працює далі
    }
  }, 250);
}

function ingredientIdFor(name) {
  return knownIngredients.get(name.trim().toLowerCase());
}

function createRemoveButton(label, onRemove) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "icon-button";
  button.textContent = "×";
  button.setAttribute("aria-label", label);
  button.addEventListener("click", onRemove);
  return button;
}

function addIngredientRow(item = {}) {
  const row = document.createElement("div");
  row.className = "ingredient-row";

  const name = document.createElement("input");
  name.className = "ingredient-name";
  name.setAttribute("list", "ingredient-options");
  name.setAttribute("aria-label", "Інгредієнт");
  name.placeholder = "Інгредієнт";
  name.autocomplete = "off";
  name.value = item.name || "";
  name.addEventListener("input", () => {
    name.classList.remove("invalid");
    suggestIngredients(name.value);
  });

  const amount = document.createElement("input");
  amount.className = "ingredient-amount";
  amount.type = "number";
  amount.min = "0.01";
  amount.step = "any";
  amount.placeholder = "Кількість";
  amount.setAttribute("aria-label", "Кількість");
  amount.value = item.amount !== undefined ? item.amount : "";

  const unit = document.createElement("input");
  unit.className = "ingredient-unit";
  unit.setAttribute("list", "unit-options");
  unit.maxLength = 20;
  unit.placeholder = "Од.";
  unit.setAttribute("aria-label", "Одиниця виміру");
  unit.value = item.unit || "";

  row.append(name, amount, unit, createRemoveButton("Прибрати інгредієнт", () => {
    row.remove();
  }));
  ingredientRows.append(row);
  return name;
}

// ---------- Кроки ----------

function renumberSteps() {
  stepRows.querySelectorAll(".step-row").forEach((row, index) => {
    row.querySelector(".step-number").textContent = index + 1;
    row.querySelector("textarea").setAttribute("aria-label", `Крок ${index + 1}`);
  });
}

function addStepRow(text = "") {
  const row = document.createElement("li");
  row.className = "step-row";

  const number = document.createElement("span");
  number.className = "step-number";

  const textarea = document.createElement("textarea");
  textarea.rows = 2;
  textarea.maxLength = 2000;
  textarea.placeholder = "Що робити на цьому кроці?";
  textarea.value = text;

  row.append(number, textarea, createRemoveButton("Прибрати крок", () => {
    row.remove();
    renumberSteps();
  }));
  stepRows.append(row);
  renumberSteps();
  return textarea;
}

// ---------- Збирання й надсилання ----------

// Перевірки, які можна зробити без сервера. Повертає помилки у форматі details.
function collectRecipe() {
  const data = new FormData(form);
  const errors = {};

  const ingredients = [];
  for (const row of ingredientRows.querySelectorAll(".ingredient-row")) {
    const nameInput = row.querySelector(".ingredient-name");
    const name = nameInput.value.trim();
    const amount = row.querySelector(".ingredient-amount").value;
    const unit = row.querySelector(".ingredient-unit").value.trim();
    if (!name && !amount && !unit) {
      continue;
    }
    const id = ingredientIdFor(name);
    if (!id) {
      nameInput.classList.add("invalid");
      errors.ingredients = [`Інгредієнта «${name || "без назви"}» немає в списку. Оберіть його з підказок.`];
      continue;
    }
    if (!amount || Number(amount) <= 0 || !unit) {
      errors.ingredients = [`Для «${name}» вкажіть кількість і одиницю виміру.`];
      continue;
    }
    ingredients.push({
      ingredient_id: id,
      amount: Number(amount),
      unit
    });
  }
  if (!errors.ingredients && ingredients.length === 0) {
    errors.ingredients = ["Додайте хоча б один інгредієнт."];
  }

  const steps = [...stepRows.querySelectorAll("textarea")]
    .map((textarea) => textarea.value.trim())
    .filter(Boolean);
  if (steps.length === 0) {
    errors.steps = ["Опишіть хоча б один крок."];
  }

  const tags = [...new Set(String(data.get("tags"))
    .split(",")
    .map((tag) => tag.trim().toLowerCase())
    .filter(Boolean))];

  const recipe = {
    title: String(data.get("title")).trim(),
    description: String(data.get("description")).trim(),
    category_id: Number(data.get("category_id")) || null,
    difficulty: data.get("difficulty"),
    cooking_time: Number(data.get("cooking_time")) || null,
    servings: Number(data.get("servings")) || null,
    image_url: String(data.get("image_url")).trim(),
    tags,
    ingredients,
    steps,
  };
  return {
    recipe,
    errors
  };
}

// Помилки кроків від сервера приходять за номером: { "0": ["..."] }
function readableErrors(details) {
  const result = {
    ...details
  };
  if (result.steps && !Array.isArray(result.steps) && typeof result.steps === "object") {
    result.steps = Object.entries(result.steps)
      .map(([index, messages]) => `Крок ${Number(index) + 1}: ${formatMessages(messages)}`);
  }
  if (Array.isArray(result.ingredients) && result.ingredients.some((item) => item && typeof item === "object")) {
    result.ingredients = result.ingredients
      .map((item, index) => (item && Object.keys(item).length ?
        `Інгредієнт ${index + 1}: ${formatMessages(Object.values(item))}` :
        ""))
      .filter(Boolean);
  }
  return result;
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const {
    recipe,
    errors
  } = collectRecipe();
  showFieldErrors(form, errors);
  if (Object.keys(errors).length > 0) {
    setStatus("Перевірте позначені поля.", true);
    return;
  }

  submitButton.disabled = true;
  setStatus("Збереження...");
  try {
    const {
      ok,
      status,
      body
    } = await apiFetch(editId ? `/recipes/${editId}/` : "/recipes/", {
      method: editId ? "PUT" : "POST",
      body: recipe,
    });
    if (status === 401) {
      goToLogin();
      return;
    }
    if (!ok) {
      const details = readableErrors(fieldErrors(body));
      showFieldErrors(form, details);
      const message = status === 400 ? "Перевірте позначені поля." : errorMessage(body);
      setStatus(message, true);
      submitButton.disabled = false;
      return;
    }
    location.href = `recipe.html?id=${body.id}`;
  } catch (error) {
    setStatus("Сервер недоступний. Спробуйте ще раз.", true);
    submitButton.disabled = false;
  }
});

document.getElementById("add-ingredient").addEventListener("click", () => {
  addIngredientRow().focus();
});

document.getElementById("add-step").addEventListener("click", () => {
  addStepRow().focus();
});

// ---------- Завантаження ----------

async function loadCategories() {
  const {
    ok,
    body
  } = await apiFetch("/categories/");
  if (!ok) {
    throw new Error("categories");
  }
  const select = form.elements.category_id;
  for (const category of categoryList(body)) {
    const option = document.createElement("option");
    option.value = category.id;
    option.textContent = category.name;
    select.append(option);
  }
}

function fillForm(recipe) {
  const fields = form.elements;
  fields.title.value = recipe.title;
  fields.description.value = recipe.description || "";
  fields.category_id.value = recipe.category.id;
  fields.difficulty.value = recipe.difficulty;
  fields.cooking_time.value = recipe.cooking_time;
  fields.servings.value = recipe.servings;
  fields.image_url.value = recipe.image_url || "";
  fields.tags.value = (recipe.tags || []).join(", ");

  rememberIngredients(recipe.ingredients);
  recipe.ingredients.forEach(addIngredientRow);
  recipe.steps.forEach((step) => addStepRow(step.text));
}

async function loadRecipe() {
  const {
    ok,
    status,
    body
  } = await apiFetch(`/recipes/${editId}/`);
  if (status === 404) {
    setStatus("Рецепт не знайдено.", true);
    return false;
  }
  if (!ok) {
    setStatus(errorMessage(body, "Не вдалося завантажити рецепт."), true);
    return false;
  }
  const user = getUser();
  if (!user || user.id !== body.author.id) {
    setStatus("Редагувати рецепт може лише його автор.", true);
    return false;
  }
  document.title = `Редагування: ${body.title} — Mnyam`;
  document.getElementById("form-title").textContent = "Редагування рецепта";
  document.getElementById("cancel-link").href = `recipe.html?id=${body.id}`;
  submitButton.textContent = "Зберегти зміни";
  fillForm(body);
  return true;
}

async function init() {
  renderHeader();
  if (!requireAuth()) {
    return;
  }
  if (editId !== null && !/^\d+$/.test(editId)) {
    setStatus("Рецепт не знайдено.", true);
    return;
  }
  setStatus("Завантаження...");
  try {
    await loadCategories();
    if (editId && !(await loadRecipe())) {
      return;
    }
  } catch (error) {
    setStatus("Сервер недоступний. Перевірте, чи запущений бекенд.", true);
    return;
  }
  if (!editId) {
    addIngredientRow();
    addIngredientRow();
    addStepRow();
  }
  setStatus("");
  form.hidden = false;
}

init();