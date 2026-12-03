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
  loadComments(COMMENTS_PER_PAGE);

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
// Найбільше, що API віддає за один запит
const COMMENTS_MAX = 100;
const COMMENT_DRAFT_KEY = `comment-draft:${recipeId}`;
const commentsList = document.getElementById("comments-list");
const commentsMore = document.getElementById("comments-more");
const commentsStatus = document.getElementById("comments-status");
const commentForm = document.getElementById("comment-form");
let commentsShown = 0;
let commentsTotal = 0;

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
    remove.addEventListener("click", () => deleteComment(comment.id, remove));
    head.append(remove);
  }

  const text = document.createElement("p");
  text.textContent = comment.text;

  item.append(head, text);
  return item;
}

// Показує перші count коментарів, від старих до нових. Список щоразу
// береться з першої сторінки цілком, тож після додавання чи видалення
// коментаря нічого не пропускається й не дублюється, а порядок не ламається.
async function loadComments(count) {
  const wanted = Math.max(count, COMMENTS_PER_PAGE);
  commentsMore.disabled = true;
  try {
    // API віддає до COMMENTS_MAX за запит, тож довший список збираємо
    // з кількох повних сторінок по COMMENTS_MAX
    const comments = [];
    let page = 1;
    let total = 0;
    while (comments.length < wanted) {
      const limit = Math.min(wanted - comments.length, COMMENTS_MAX);
      const pageLimit = page === 1 ? limit : COMMENTS_MAX;
      const {
        ok,
        body
      } = await apiFetch(`/recipes/${recipeId}/comments/?page=${page}&limit=${pageLimit}`);
      if (!ok) {
        commentsStatus.textContent = errorMessage(body, "Не вдалося завантажити коментарі.");
        commentsStatus.classList.add("error");
        return;
      }
      total = body.total;
      comments.push(...body.data);
      if (body.data.length < pageLimit || comments.length >= total) {
        break;
      }
      page += 1;
    }
    const visible = comments.slice(0, wanted);
    commentsTotal = total;
    commentsShown = visible.length;
    commentsList.replaceChildren(...visible.map(createComment));
    commentsStatus.classList.remove("error");
    commentsStatus.textContent = commentsTotal === 0 ? "Коментарів ще немає. Будьте першими!" : "";
    updateCommentsCount();
    commentsMore.hidden = commentsShown >= commentsTotal;
  } catch (error) {
    commentsStatus.textContent = "Сервер недоступний. Коментарі не завантажилися.";
    commentsStatus.classList.add("error");
  } finally {
    commentsMore.disabled = false;
  }
}

async function deleteComment(commentId, button) {
  if (!confirm("Видалити коментар?")) {
    return;
  }
  button.disabled = true;
  try {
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
      alert(errorMessage(body, "Не вдалося видалити коментар."));
      return;
    }
    // Перечитуємо стільки ж коментарів: на місце видаленого стане наступний
    await loadComments(commentsShown);
  } catch (error) {
    alert("Сервер недоступний. Спробуйте ще раз.");
  } finally {
    button.disabled = false;
  }
}

commentsMore.addEventListener("click", () => loadComments(commentsShown + COMMENTS_PER_PAGE));

// Текст незбереженого коментаря переживає вхід і перезавантаження сторінки
function saveCommentDraft() {
  const text = commentForm.elements.text.value;
  if (text.trim()) {
    draftSet(COMMENT_DRAFT_KEY, text);
  }
}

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
      saveCommentDraft();
      goToLogin();
      return;
    }
    if (!ok) {
      const details = fieldErrors(body);
      showFieldErrors(commentForm, details.text ? details : {
        text: [errorMessage(body)]
      });
      return;
    }
    showFieldErrors(commentForm, {});
    textarea.value = "";
    draftRemove(COMMENT_DRAFT_KEY);
    // Новий коментар найновіший, тож показуємо список до самого кінця
    await loadComments(commentsTotal + 1);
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
  if (!loggedIn) {
    saveCommentDraft();
  }
  commentForm.hidden = !loggedIn;
  document.getElementById("comment-login").hidden = loggedIn;
  document.getElementById("comment-login-link").href =
    `login.html?next=${encodeURIComponent(currentPage())}`;
  const draft = draftGet(COMMENT_DRAFT_KEY);
  if (loggedIn && draft && !commentForm.elements.text.value) {
    commentForm.elements.text.value = draft;
  }
}

// Сесія закінчилася під час роботи зі сторінкою (api.js викликав clearAuth):
// ховаємо форму й кнопки, доступні лише після входу, зберігши введений текст
window.addEventListener("auth-changed", () => {
  setupCommentForm();
  document.getElementById("owner-actions").hidden = true;
  // Гість не може мати лайк чи рецепт в обраному
  setLiked(false);
  setFavorited(false);
  if (commentsShown > 0) {
    loadComments(commentsShown);
  }
});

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