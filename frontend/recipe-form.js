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

let lastSearch = 0;

async function searchIngredients(query) {
  const params = new URLSearchParams({
    search: query,
    limit: "20"
  });
  const {
    ok,
    body
  } = await apiFetch(`/ingredients/?${params}`);
  if (!ok) {
    return [];
  }
  rememberIngredients(body.data);
  return body.data;
}

// Підказки для поля інгредієнта. У кожного поля свій таймер, тож введення
// в сусідньому рядку не скасовує пошук для цього
function suggestIngredients(input) {
  clearTimeout(input.searchTimer);
  const query = input.value.trim();
  if (!query) {
    return;
  }
  input.searchTimer = setTimeout(async () => {
    const searchId = ++lastSearch;
    try {
      const found = await searchIngredients(query);
      // Список підказок спільний, тож показуємо лише відповідь на останнє введення
      if (searchId === lastSearch) {
        ingredientOptions.replaceChildren(...found.map((item) => {
          const option = document.createElement("option");
          option.value = item.name;
          return option;
        }));
      }
    } catch (error) {
      // Без підказок форма працює далі
    }
  }, 250);
}

// id інгредієнта за назвою. Якщо назви ще немає серед підказок (наприклад,
// її вставили з буфера), шукаємо її на сервері перед збереженням
async function ingredientIdFor(name) {
  const key = name.trim().toLowerCase();
  if (!knownIngredients.has(key)) {
    await searchIngredients(name.trim());
  }
  return knownIngredients.get(key);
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
    suggestIngredients(name);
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

// Перевірки перед надсиланням. Повертає помилки у форматі details.
async function collectRecipe() {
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
    const id = name ? await ingredientIdFor(name) : null;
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
    category_id: numberOrNull(data.get("category_id")),
    difficulty: data.get("difficulty"),
    cooking_time: numberOrNull(data.get("cooking_time")),
    servings: numberOrNull(data.get("servings")),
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

// Порожнє поле — null, інакше число. 0 лишається нулем, і сервер відповість
// «має бути не менше 1», а не «поле не може бути порожнім»
function numberOrNull(value) {
  const text = String(value ?? "").trim();
  return text === "" ? null : Number(text);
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
  // Помилки інгредієнтів бувають списком [{...}, {}] або об'єктом за номером {"0": {...}}
  const ingredients = result.ingredients;
  if (ingredients && typeof ingredients === "object" &&
    Object.values(ingredients).some((item) => item && typeof item === "object" && !Array.isArray(item))) {
    result.ingredients = Object.entries(ingredients)
      .map(([index, item]) => (item && Object.keys(item).length ?
        `Інгредієнт ${Number(index) + 1}: ${formatMessages(Object.values(item))}` :
        ""))
      .filter(Boolean);
  }
  return result;
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  submitButton.disabled = true;
  let recipe;
  let errors;
  try {
    // Пошук інгредієнта йде в мережу, тож збір даних теж може впасти
    ({
      recipe,
      errors
    } = await collectRecipe());
  } catch (error) {
    setStatus("Сервер недоступний. Спробуйте ще раз.", true);
    submitButton.disabled = false;
    return;
  }
  submitButton.disabled = false;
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
      // Сесія закінчилася: зберігаємо введене, щоб після входу нічого не втратити
      saveDraft();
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
    draftRemove(DRAFT_KEY);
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

// ---------- Чернетка ----------

// Окрема чернетка для нового рецепта й для кожного редагованого
const DRAFT_KEY = `recipe-draft:${editId || "new"}`;
const DRAFT_FIELDS = ["title", "description", "category_id", "difficulty", "cooking_time", "servings", "image_url", "tags"];

function saveDraft() {
  const fields = {};
  for (const name of DRAFT_FIELDS) {
    fields[name] = form.elements[name].value;
  }
  const ingredients = [...ingredientRows.querySelectorAll(".ingredient-row")].map((row) => ({
    name: row.querySelector(".ingredient-name").value,
    amount: row.querySelector(".ingredient-amount").value,
    unit: row.querySelector(".ingredient-unit").value,
  }));
  const steps = [...stepRows.querySelectorAll("textarea")].map((textarea) => textarea.value);
  draftSet(DRAFT_KEY, JSON.stringify({
    fields,
    ingredients,
    steps
  }));
}

// Повертає true, якщо чернетку знайдено й підставлено у форму
function restoreDraft() {
  let draft = null;
  try {
    draft = JSON.parse(draftGet(DRAFT_KEY));
  } catch (error) {
    draft = null;
  }
  draftRemove(DRAFT_KEY);
  if (!draft) {
    return false;
  }
  for (const name of DRAFT_FIELDS) {
    form.elements[name].value = draft.fields[name] || "";
  }
  ingredientRows.replaceChildren();
  stepRows.replaceChildren();
  draft.ingredients.forEach(addIngredientRow);
  draft.steps.forEach((text) => addStepRow(text));
  return true;
}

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
  if (editId !== null && !/^\d+$/.test(editId)) {
    setStatus("Рецепт не знайдено.", true);
    return;
  }
  setStatus("Завантаження...");
  try {
    // Перевіряємо, що сесія справді жива, і беремо свіжі дані користувача:
    // від них залежить, чи можна редагувати рецепт
    if (!(await ensureLoggedIn())) {
      return;
    }
    renderHeader();
    await loadCategories();
    if (editId && !(await loadRecipe())) {
      return;
    }
  } catch (error) {
    setStatus("Сервер недоступний. Перевірте, чи запущений бекенд.", true);
    return;
  }
  if (restoreDraft()) {
    setStatus("Відновлено незбережені зміни. Перевірте їх і надішліть ще раз.");
  } else {
    if (!editId) {
      addIngredientRow();
      addIngredientRow();
      addStepRow();
    }
    setStatus("");
  }
  form.hidden = false;
}

init();