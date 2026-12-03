// Тестові дані замість бекенду, коли USE_MOCK = true в api.js.
// Формат відповідей повторює справжнє API, тому сторінки працюють однаково
// з тестовими даними й з бекендом. Зміни в mock живуть до перезавантаження сторінки.

const MOCK_CATEGORIES = [{
  id: 1,
  name: "Супи"
}, {
  id: 2,
  name: "Десерти"
}, {
  id: 3,
  name: "Основні страви"
}, ];

const MOCK_INGREDIENTS = [{
  id: 5,
  name: "Буряк"
}, {
  id: 8,
  name: "Капуста"
}, {
  id: 13,
  name: "Яйця"
}, {
  id: 21,
  name: "Сир кисломолочний"
}, {
  id: 34,
  name: "Картопля"
}, ];

const MOCK_USERS = [{
  id: 3,
  username: "olena"
}, {
  id: 4,
  username: "taras"
}, ];

const MOCK_RECIPES = [{
  id: 1,
  title: "Борщ український",
  description: "Класичний борщ з буряком і капустою",
  cooking_time: 90,
  difficulty: "medium",
  servings: 6,
  image_url: "",
  category: MOCK_CATEGORIES[0],
  author: MOCK_USERS[0],
  likes_count: 24,
  comments_count: 5,
  created_at: "2026-12-01T12:00:00Z",
  tags: ["традиційне", "обід"],
  ingredients: [{
    id: 5,
    name: "Буряк",
    amount: 2,
    unit: "шт"
  }, {
    id: 8,
    name: "Капуста",
    amount: 300,
    unit: "г"
  }, {
    id: 34,
    name: "Картопля",
    amount: 3,
    unit: "шт"
  }, ],
  steps: [{
    order: 1,
    text: "Відваріть м'ясо."
  }, {
    order: 2,
    text: "Додайте овочі."
  }, ],
}, {
  id: 2,
  title: "Сирники",
  description: "Сирники на сніданок",
  cooking_time: 25,
  difficulty: "easy",
  servings: 2,
  image_url: "",
  category: MOCK_CATEGORIES[1],
  author: MOCK_USERS[1],
  likes_count: 41,
  comments_count: 2,
  created_at: "2026-11-30T09:00:00Z",
  tags: ["сніданок"],
  ingredients: [{
    id: 21,
    name: "Сир кисломолочний",
    amount: 400,
    unit: "г"
  }, {
    id: 13,
    name: "Яйця",
    amount: 1,
    unit: "шт"
  }, ],
  steps: [{
    order: 1,
    text: "Змішайте сир і яйце."
  }, {
    order: 2,
    text: "Сформуйте сирники й обсмажте."
  }, ],
}, {
  id: 3,
  title: "Деруни",
  description: "Картопляні деруни зі сметаною",
  cooking_time: 40,
  difficulty: "medium",
  servings: 4,
  image_url: "",
  category: MOCK_CATEGORIES[2],
  author: MOCK_USERS[0],
  likes_count: 17,
  comments_count: 0,
  created_at: "2026-11-29T18:30:00Z",
  tags: ["вегетаріанське"],
  ingredients: [{
    id: 34,
    name: "Картопля",
    amount: 6,
    unit: "шт"
  }, {
    id: 13,
    name: "Яйця",
    amount: 1,
    unit: "шт"
  }, ],
  steps: [{
    order: 1,
    text: "Натріть картоплю."
  }, {
    order: 2,
    text: "Додайте яйце й обсмажте."
  }, ],
}, ];

MOCK_CATEGORIES.push({
  id: 4,
  name: "Випічка"
}, {
  id: 5,
  name: "Салати"
});

MOCK_USERS.push({
  id: 5,
  username: "marta"
});

// Коротші рецепти, щоб на головній було чим заповнити добірки
function mockSimpleRecipe(id, title, categoryId, authorId, cookingTime, difficulty, likes, createdAt) {
  return {
    id,
    title,
    description: "",
    cooking_time: cookingTime,
    difficulty,
    servings: 4,
    image_url: "",
    category: MOCK_CATEGORIES.find((item) => item.id === categoryId),
    author: MOCK_USERS.find((item) => item.id === authorId),
    likes_count: likes,
    comments_count: 0,
    created_at: createdAt,
    tags: [],
    ingredients: [{
      id: 13,
      name: "Яйця",
      amount: 2,
      unit: "шт"
    }],
    steps: [{
      order: 1,
      text: "Приготуйте за смаком."
    }],
  };
}

MOCK_RECIPES.push(
  mockSimpleRecipe(4, "Вареники з картоплею та смаженою цибулею", 3, 5, 75, "medium", 962, "2026-11-28T10:00:00Z"),
  mockSimpleRecipe(5, "Медовик із заварним кремом", 4, 4, 210, "hard", 1380, "2026-11-27T15:00:00Z"),
  mockSimpleRecipe(6, "Салат з печеним буряком і фетою", 5, 3, 20, "easy", 261, "2026-11-26T12:00:00Z"),
  mockSimpleRecipe(7, "Курячий бульйон з домашньою локшиною", 1, 5, 60, "medium", 389, "2026-11-25T19:00:00Z"),
  mockSimpleRecipe(8, "Шарлотка з яблуками", 4, 3, 50, "easy", 62300, "2026-11-24T08:00:00Z"),
  mockSimpleRecipe(9, "Олів'є без майонезу", 5, 4, 30, "easy", 322, "2026-11-23T13:00:00Z"),
);

function mockResponse(status, body) {
  return Promise.resolve({
    ok: status >= 200 && status < 300,
    status,
    body,
  });
}

function mockNotFound(method, path) {
  return mockResponse(404, {
    error: `Mock: ${method} ${path} ще не має тестових даних. Додайте його в mock.js.`,
  });
}

// Пагінація у форматі { data, page, limit, total }
function mockPage(items, params) {
  const page = Number(params.get("page") || 1);
  const limit = Number(params.get("limit") || 20);
  const start = (page - 1) * limit;
  return {
    data: items.slice(start, start + limit),
    page,
    limit,
    total: items.length,
  };
}

// Елемент списку рецептів: без опису, інгредієнтів і кроків
function mockListItem(recipe) {
  const {
    description,
    tags,
    ingredients,
    steps,
    ...item
  } = recipe;
  return item;
}

function mockFilterRecipes(params) {
  const search = (params.get("search") || "").toLowerCase();
  const category = params.get("category");
  const difficulty = params.get("difficulty");
  const maxTime = params.get("max_time");
  const author = params.get("author");
  const ingredients = (params.get("ingredients") || "")
    .split(",")
    .filter(Boolean)
    .map(Number);

  let result = MOCK_RECIPES.filter((recipe) =>
    (!search || recipe.title.toLowerCase().includes(search)) &&
    (!category || recipe.category.id === Number(category)) &&
    (!difficulty || recipe.difficulty === difficulty) &&
    (!maxTime || recipe.cooking_time <= Number(maxTime)) &&
    (!author || recipe.author.id === Number(author)) &&
    ingredients.every((id) => recipe.ingredients.some((item) => item.id === id))
  );

  const sort = params.get("sort") || "newest";
  if (sort === "time_asc") {
    result = [...result].sort((a, b) => a.cooking_time - b.cooking_time);
  } else if (sort === "popular") {
    result = [...result].sort((a, b) => b.likes_count - a.likes_count);
  }
  return result.map(mockListItem);
}

// Рецепт у форматі GET /recipes/{id}/
function mockDetail(recipe) {
  return {
    ...recipe,
    status: "published",
    is_liked: false,
    is_favorited: false,
  };
}

// Рецепт із тіла POST/PUT: кроки нумеруються, інгредієнти беруться за id
function mockBuildRecipe(id, body, previous = {}) {
  return {
    ...previous,
    id,
    title: body.title,
    description: body.description || "",
    cooking_time: body.cooking_time,
    difficulty: body.difficulty,
    servings: body.servings,
    image_url: body.image_url || "",
    category: MOCK_CATEGORIES.find((item) => item.id === body.category_id) || MOCK_CATEGORIES[0],
    author: previous.author || MOCK_USERS[0],
    likes_count: previous.likes_count || 0,
    comments_count: previous.comments_count || 0,
    created_at: previous.created_at || new Date().toISOString(),
    tags: body.tags || previous.tags || [],
    ingredients: body.ingredients.map((item) => ({
      id: item.ingredient_id,
      name: MOCK_INGREDIENTS.find((ingredient) => ingredient.id === item.ingredient_id).name,
      amount: item.amount,
      unit: item.unit,
    })),
    steps: body.steps.map((text, index) => ({
      order: index + 1,
      text
    })),
  };
}

function mockFetch(path, request) {
  const url = new URL(path, "http://mock");
  const route = url.pathname;
  const params = url.searchParams;
  const method = request.method;
  const body = request.body ? JSON.parse(request.body) : {};

  if (method === "GET" && route === "/recipes/") {
    return mockResponse(200, mockPage(mockFilterRecipes(params), params));
  }

  if (method === "POST" && route === "/recipes/") {
    if (!getAccessToken()) {
      return mockResponse(401, {
        error: "Потрібно увійти."
      });
    }
    const recipe = mockBuildRecipe(Math.max(...MOCK_RECIPES.map((item) => item.id)) + 1, body);
    MOCK_RECIPES.unshift(recipe);
    return mockResponse(201, mockDetail(recipe));
  }

  const recipeMatch = route.match(/^\/recipes\/(\d+)\/$/);
  if (recipeMatch) {
    const index = MOCK_RECIPES.findIndex((item) => item.id === Number(recipeMatch[1]));
    if (index === -1) {
      return mockResponse(404, {
        error: "Рецепт не знайдено."
      });
    }
    if (method === "GET") {
      return mockResponse(200, mockDetail(MOCK_RECIPES[index]));
    }
    if (method === "PUT") {
      const recipe = mockBuildRecipe(MOCK_RECIPES[index].id, body, MOCK_RECIPES[index]);
      MOCK_RECIPES[index] = recipe;
      return mockResponse(200, mockDetail(recipe));
    }
    if (method === "DELETE") {
      MOCK_RECIPES.splice(index, 1);
      return mockResponse(204, null);
    }
  }

  if (method === "GET" && route === "/categories/") {
    return mockResponse(200, MOCK_CATEGORIES);
  }

  if (method === "GET" && route === "/tags/") {
    const search = (params.get("search") || "").toLowerCase();
    const names = [...new Set(MOCK_RECIPES.flatMap((recipe) => recipe.tags))]
      .filter((name) => name.includes(search))
      .sort();
    return mockResponse(200, mockPage(names.map((name, index) => ({
      id: index + 1,
      name
    })), params));
  }

  if (method === "GET" && route === "/ingredients/") {
    const search = (params.get("search") || "").toLowerCase();
    const found = MOCK_INGREDIENTS.filter((item) =>
      item.name.toLowerCase().includes(search)
    );
    return mockResponse(200, mockPage(found, params));
  }

  // Вхід: будь-який логін з паролем "password" успішний
  if (method === "POST" && route === "/auth/login/") {
    if (body.password !== "password") {
      return mockResponse(401, {
        error: "Неправильний логін або пароль."
      });
    }
    return mockResponse(200, {
      access: "mock-access",
      refresh: "mock-refresh"
    });
  }

  if (method === "GET" && route === "/auth/me/") {
    if (!getAccessToken()) {
      return mockResponse(401, {
        error: "Потрібно увійти."
      });
    }
    return mockResponse(200, {
      id: 3,
      username: "olena",
      email: "olena@example.com",
      email_verified: true,
      is_staff: false,
    });
  }

  return mockNotFound(method, route);
}