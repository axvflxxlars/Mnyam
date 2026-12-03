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

  document.getElementById("recipe-facts").replaceChildren(
    createFact("Час", formatTime(recipe.cooking_time)),
    createFact("Складність", DIFFICULTY[recipe.difficulty]),
    createFact("Порції", recipe.servings),
  );
  document.getElementById("recipe-author").replaceChildren(createAuthorLink(recipe.author));

  renderTags(recipe);
  renderIngredients(recipe);
  renderSteps(recipe);
  renderOwnerActions(recipe);
  renderSocial(recipe);
  loadComments(true);

  setStatus("");
  document.getElementById("status").hidden = true;
  article.hidden = false;
}

// ---------- Лайк і обране ----------

const likeButton = document.getElementById("like-button");
const favoriteButton = document.getElementById("favorite-button");
let likesCount = 0;

function setLiked(liked) {
  likeButton.classList.toggle("active", liked);
  likeButton.setAttribute("aria-pressed", String(liked));
  likeButton.querySelector(".toggle-icon").textContent = liked ? "♥" : "♡";
  document.getElementById("like-label").textContent = liked ? "Подобається вам" : "Подобається";
  document.getElementById("like-count").textContent = formatCount(likesCount);
}

function setFavorited(favorited) {
  favoriteButton.classList.toggle("active", favorited);
  favoriteButton.setAttribute("aria-pressed", String(favorited));
  favoriteButton.querySelector(".toggle-icon").textContent = favorited ? "★" : "☆";
  document.getElementById("favorite-label").textContent = favorited ? "В обраному" : "В обране";
}

function renderSocial(recipe) {
  likesCount = recipe.likes_count || 0;
  setLiked(Boolean(recipe.is_liked));
  setFavorited(Boolean(recipe.is_favorited));
}

// Спільна логіка кнопок-перемикачів: POST вмикає, DELETE вимикає.
// Гостя відправляємо на вхід, а після входу він повернеться на цей рецепт.
async function toggleSocial(button, path, isOn, onDone) {
  if (!isLoggedIn()) {
    goToLogin();
    return;
  }
  button.disabled = true;
  try {
    const {
      ok,
      status,
      body
    } = await apiFetch(path, {
      method: isOn ? "DELETE" : "POST"
    });
    if (status === 401) {
      goToLogin();
      return;
    }
    if (ok) {
      onDone(!isOn, body);
    } else {
      showActionError(errorMessage(body));
    }
  } catch (error) {
    showActionError("Сервер недоступний. Спробуйте ще раз.");
  } finally {
    button.disabled = false;
  }
}

function showActionError(text) {
  const status = document.getElementById("action-status");
  status.textContent = text;
  status.classList.add("error");
}

likeButton.addEventListener("click", () => {
  const liked = likeButton.classList.contains("active");
  toggleSocial(likeButton, `/recipes/${recipeId}/likes/`, liked, (nowLiked, body) => {
    // POST повертає точну кількість, після DELETE рахуємо самі
    likesCount = body && typeof body.likes_count === "number" ?
      body.likes_count :
      Math.max(0, likesCount - 1);
    setLiked(nowLiked);
  });
});

favoriteButton.addEventListener("click", () => {
  const favorited = favoriteButton.classList.contains("active");
  toggleSocial(favoriteButton, `/recipes/${recipeId}/favorites/`, favorited, setFavorited);
});

// ---------- Коментарі ----------

const COMMENTS_PER_PAGE = 10;
const commentsList = document.getElementById("comments-list");
const commentsMore = document.getElementById("comments-more");
const commentForm = document.getElementById("comment-form");
let commentsPage = 0;
let commentsTotal = 0;
// id показаних коментарів: новий коментар з'являється внизу одразу,
// і наступна сторінка списку не має показати його вдруге
const shownComments = new Set();

function formatDate(value) {
  return new Date(value).toLocaleString("uk-UA", {
    day: "numeric",
    month: "long",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function updateCommentsCount() {
  document.getElementById("comments-count").textContent = commentsTotal ? `(${commentsTotal})` : "";
}

function createComment(comment) {
  const item = document.createElement("li");
  item.className = "comment";

  const head = document.createElement("div");
  head.className = "comment-head";
  const date = document.createElement("time");
  date.dateTime = comment.created_at;
  date.textContent = formatDate(comment.created_at);
  head.append(createAuthorLink(comment.author), date);

  // Видалити коментар може його автор або адміністратор
  const user = getUser();
  if (isLoggedIn() && user && (user.id === comment.author.id || user.is_staff)) {
    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "link-button";
    remove.textContent = "Видалити";
    remove.addEventListener("click", () => deleteComment(comment.id, item, remove));
    head.append(remove);
  }

  const text = document.createElement("p");
  text.textContent = comment.text;

  item.append(head, text);
  return item;
}

async function loadComments(reset = false) {
  const status = document.getElementById("comments-status");
  if (reset) {
    commentsPage = 0;
    shownComments.clear();
    commentsList.replaceChildren();
  }
  commentsMore.disabled = true;
  try {
    const params = new URLSearchParams({
      page: commentsPage + 1,
      limit: COMMENTS_PER_PAGE
    });
    const {
      ok,
      body
    } = await apiFetch(`/recipes/${recipeId}/comments/?${params}`);
    if (!ok) {
      status.textContent = errorMessage(body, "Не вдалося завантажити коментарі.");
      status.classList.add("error");
      return;
    }
    commentsPage = body.page;
    commentsTotal = body.total;
    const fresh = body.data.filter((comment) => !shownComments.has(comment.id));
    fresh.forEach((comment) => shownComments.add(comment.id));
    commentsList.append(...fresh.map(createComment));
    status.classList.remove("error");
    status.textContent = commentsTotal === 0 ? "Коментарів ще немає. Будьте першими!" : "";
    updateCommentsCount();
    commentsMore.hidden = commentsList.children.length >= commentsTotal;
  } catch (error) {
    status.textContent = "Сервер недоступний. Коментарі не завантажилися.";
    status.classList.add("error");
  } finally {
    commentsMore.disabled = false;
  }
}

async function deleteComment(commentId, item, button) {
  if (!confirm("Видалити коментар?")) {
    return;
  }
  button.disabled = true;
  const {
    ok,
    status,
    body
  } = await apiFetch(`/comments/${commentId}/`, {
    method: "DELETE"
  });
  if (status === 401) {
    goToLogin();
    return;
  }
  if (!ok) {
    button.disabled = false;
    alert(errorMessage(body, "Не вдалося видалити коментар."));
    return;
  }
  item.remove();
  commentsTotal -= 1;
  updateCommentsCount();
  if (commentsTotal === 0) {
    document.getElementById("comments-status").textContent = "Коментарів ще немає. Будьте першими!";
  }
}

commentsMore.addEventListener("click", () => loadComments());

commentForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const textarea = commentForm.elements.text;
  const text = textarea.value.trim();
  if (!text) {
    showFieldErrors(commentForm, {
      text: ["Напишіть текст коментаря."]
    });
    return;
  }
  const button = commentForm.querySelector("button[type=submit]");
  button.disabled = true;
  try {
    const {
      ok,
      status,
      body
    } = await apiFetch(`/recipes/${recipeId}/comments/`, {
      method: "POST",
      body: {
        text
      },
    });
    if (status === 401) {
      goToLogin();
      return;
    }
    if (!ok) {
      showFieldErrors(commentForm, fieldErrors(body));
      if (!fieldErrors(body).text) {
        showFieldErrors(commentForm, {
          text: [errorMessage(body)]
        });
      }
      return;
    }
    showFieldErrors(commentForm, {});
    textarea.value = "";
    commentsTotal += 1;
    updateCommentsCount();
    document.getElementById("comments-status").textContent = "";
    // Коментарі йдуть від старих до нових, тож новий — у самому низу
    shownComments.add(body.id);
    commentsList.append(createComment(body));
  } catch (error) {
    showFieldErrors(commentForm, {
      text: ["Сервер недоступний. Спробуйте ще раз."]
    });
  } finally {
    button.disabled = false;
  }
});

function setupCommentForm() {
  const loggedIn = isLoggedIn();
  commentForm.hidden = !loggedIn;
  document.getElementById("comment-login").hidden = loggedIn;
  document.getElementById("comment-login-link").href =
    `login.html?next=${encodeURIComponent(currentPage())}`;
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
setupCommentForm();
loadRecipe();