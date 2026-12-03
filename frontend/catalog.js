// Головна сторінка й каталог: доступні всім, навіть без входу.
// Без параметрів показує добірки (нові, популярні, швидкі). З параметрами
// ?search=, ?category=, ?tag=, ?sort=, ?max_time= показує один список результатів.

const searchForm = document.getElementById("search-form");
const searchInput = document.getElementById("search");
const categoriesNav = document.getElementById("categories");
const main = document.getElementById("main");

// Параметри каталогу, які беремо з адреси сторінки
const FILTER_KEYS = ["search", "category", "tag", "sort", "max_time"];

// Добірки на головній: заголовок, параметри запиту, посилання «Усі»
const SECTIONS = [
  ["Нові рецепти", {
    sort: "newest",
    limit: "8"
  }, "index.html?sort=newest"],
  ["Найпопулярніші", {
    sort: "popular",
    limit: "4"
  }, "index.html?sort=popular"],
  ["Швидко: до 30 хвилин", {
    max_time: "30",
    limit: "4"
  }, "index.html?max_time=30"],
];

let categories = [];

function currentFilters() {
  const params = new URLSearchParams(location.search);
  const filters = {};
  for (const key of FILTER_KEYS) {
    const value = params.get(key);
    if (value) {
      filters[key] = value;
    }
  }
  return filters;
}

function createSection(titleText, moreHref) {
  const section = document.createElement("section");
  section.className = "section";

  const head = document.createElement("div");
  head.className = "section-head";

  const title = document.createElement("h2");
  title.textContent = titleText;
  head.append(title);

  if (moreHref) {
    const more = document.createElement("a");
    more.href = moreHref;
    more.textContent = "Усі";
    head.append(more);
  }

  const status = document.createElement("p");
  status.className = "status";

  const grid = document.createElement("ul");
  grid.className = "recipe-grid";

  section.append(head, status, grid);
  main.append(section);
  return {
    status,
    grid
  };
}

async function fillSection(target, params, emptyText) {
  target.status.textContent = "Завантаження...";
  try {
    const {
      ok,
      body
    } = await apiFetch(`/recipes/?${new URLSearchParams(params)}`);
    if (!ok) {
      target.status.textContent = errorMessage(body, "Не вдалося отримати рецепти.");
      target.status.classList.add("error");
      return null;
    }
    target.status.textContent = body.data.length === 0 ? emptyText : "";
    target.status.hidden = body.data.length !== 0;
    target.grid.replaceChildren(...body.data.map(createRecipeCard));
    return body;
  } catch (error) {
    target.status.textContent = "Сервер недоступний. Перевірте, чи запущений бекенд.";
    target.status.classList.add("error");
    return null;
  }
}

function resultsTitle(filters) {
  if (filters.search) {
    return `Результати пошуку «${filters.search}»`;
  }
  if (filters.tag) {
    return `Тег «${filters.tag}»`;
  }
  if (filters.category) {
    const category = categories.find((item) => String(item.id) === filters.category);
    return category ? category.name : "Категорія";
  }
  if (filters.sort === "popular") {
    return "Найпопулярніші";
  }
  if (filters.max_time) {
    return `До ${filters.max_time} хвилин`;
  }
  return "Усі рецепти";
}

// Номер показу, щоб відповідь на старий пошук не перезаписала новий
let lastRender = 0;

async function renderPage() {
  const renderId = ++lastRender;
  const filters = currentFilters();
  main.replaceChildren();
  renderCategories(filters.category);

  if (Object.keys(filters).length === 0) {
    for (const [title, params, moreHref] of SECTIONS) {
      const target = createSection(title, moreHref);
      fillSection(target, params, "Поки що тут порожньо.").then((body) => {
        // Добірку, яку сервер ще не вміє віддати (наприклад, популярні до
        // появи лайків), просто ховаємо, щоб головна не показувала помилку
        if (!body) {
          target.status.closest(".section").hidden = true;
        }
      });
    }
    return;
  }

  const target = createSection(resultsTitle(filters), null);
  const body = await fillSection(target, {
    ...filters,
    limit: "48"
  }, "Нічого не знайдено. Спробуйте іншу назву.");
  if (body && renderId === lastRender && body.data.length > 0) {
    target.status.hidden = false;
    target.status.textContent = `Знайдено рецептів: ${body.total}`;
  }
}

function renderCategories(activeId) {
  categoriesNav.replaceChildren(...categories.map((category) => {
    const link = document.createElement("a");
    link.className = "chip";
    link.href = `index.html?category=${category.id}`;
    link.textContent = category.name;
    if (String(category.id) === activeId) {
      link.classList.add("active");
      link.setAttribute("aria-current", "page");
    }
    return link;
  }));
}

async function loadCategories() {
  try {
    const {
      ok,
      body
    } = await apiFetch("/categories/");
    if (ok) {
      categories = categoryList(body);
    }
  } catch (error) {
    // Без категорій сторінка працює далі, просто без швидких посилань
  }
}

// Пошук оновлює адресу сторінки, тож результати можна відкрити за посиланням
let searchTimer = null;

function applySearch() {
  const value = searchInput.value.trim();
  const url = new URL(location.href);
  url.search = value ? `?search=${encodeURIComponent(value)}` : "";
  history.replaceState(null, "", url);
  renderPage();
}

searchInput.addEventListener("input", () => {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(applySearch, 300);
});

searchForm.addEventListener("submit", (event) => {
  event.preventDefault();
  clearTimeout(searchTimer);
  applySearch();
});

renderHeader();
searchInput.value = currentFilters().search || "";
loadCategories().then(renderPage);