# Tests: recipe CRUD, permissions, filters, hidden recipes, reference lists, admin.
import pytest
from rest_framework.test import APIClient

from users.models import User

from .models import Category, Ingredient, Recipe, RecipeIngredient, RecipeStep, Tag

RECIPES_URL = "/api/v1/recipes/"
CATEGORIES_URL = "/api/v1/categories/"
INGREDIENTS_URL = "/api/v1/ingredients/"
TAGS_URL = "/api/v1/tags/"


def detail_url(recipe_id):
    return f"{RECIPES_URL}{recipe_id}/"


def client_for(user=None):
    """Клієнт API; з user — уже автентифікований як цей користувач."""
    client = APIClient()
    if user is not None:
        client.force_authenticate(user)
    return client


# ---------- Фікстури ----------


@pytest.fixture
def author(db):
    return User.objects.create_user(
        username="olena", email="olena@example.com", password="Recept12345!"
    )


@pytest.fixture
def other_user(db):
    return User.objects.create_user(
        username="taras", email="taras@example.com", password="Recept12345!"
    )


@pytest.fixture
def moderator(db):
    return User.objects.create_user(
        username="moder",
        email="moder@example.com",
        password="Recept12345!",
        is_staff=True,
    )


@pytest.fixture
def soups(db):
    return Category.objects.create(name="Супи")


@pytest.fixture
def desserts(db):
    return Category.objects.create(name="Десерти")


@pytest.fixture
def beet(db):
    return Ingredient.objects.create(name="Буряк")


@pytest.fixture
def cabbage(db):
    return Ingredient.objects.create(name="Капуста")


@pytest.fixture
def payload(soups, beet, cabbage):
    """Тіло POST /recipes для валідного рецепта."""
    return {
        "title": "Борщ",
        "description": "Класичний борщ",
        "cooking_time": 90,
        "servings": 6,
        "difficulty": "medium",
        "category_id": soups.id,
        "tags": ["суп", "обід"],
        "steps": ["Відваріть м'ясо.", "Додайте овочі."],
        "ingredients": [
            {"ingredient_id": beet.id, "amount": 2, "unit": "шт"},
            {"ingredient_id": cabbage.id, "amount": 300, "unit": "г"},
        ],
    }


def make_recipe(author, category, title="Рецепт", ingredients=(), tags=(), **fields):
    """Створює рецепт напряму в базі, без API."""
    recipe = Recipe.objects.create(
        author=author,
        category=category,
        title=title,
        cooking_time=fields.pop("cooking_time", 30),
        **fields,
    )
    for ingredient in ingredients:
        RecipeIngredient.objects.create(
            recipe=recipe, ingredient=ingredient, amount=1, unit="шт"
        )
    for name in tags:
        recipe.tags.add(Tag.objects.get_or_create(name=name)[0])
    RecipeStep.objects.create(recipe=recipe, order=1, text="Приготуйте.")
    return recipe


@pytest.fixture
def recipe(author, soups, beet):
    return make_recipe(author, soups, "Борщ", ingredients=[beet], tags=["суп"])


# ---------- Створення ----------


def test_create_requires_token(payload):
    response = client_for().post(RECIPES_URL, payload, format="json")

    assert response.status_code == 401
    assert not Recipe.objects.exists()


def test_create_recipe(author, payload):
    response = client_for(author).post(RECIPES_URL, payload, format="json")

    assert response.status_code == 201
    data = response.json()
    assert data["title"] == "Борщ"
    assert data["author"] == {"id": author.id, "username": "olena"}
    assert data["category"]["name"] == "Супи"
    assert data["status"] == "published"
    assert [item["name"] for item in data["ingredients"]] == ["Буряк", "Капуста"]
    assert Recipe.objects.get().author == author


def test_create_numbers_steps_in_order(author, payload):
    response = client_for(author).post(RECIPES_URL, payload, format="json")

    assert response.json()["steps"] == [
        {"order": 1, "text": "Відваріть м'ясо."},
        {"order": 2, "text": "Додайте овочі."},
    ]


def test_create_makes_unknown_tags_and_reuses_known(author, payload):
    Tag.objects.create(name="суп")

    response = client_for(author).post(RECIPES_URL, payload, format="json")

    assert sorted(response.json()["tags"]) == ["обід", "суп"]
    assert Tag.objects.count() == 2


def test_create_without_tags(author, payload):
    del payload["tags"]

    response = client_for(author).post(RECIPES_URL, payload, format="json")

    assert response.status_code == 201
    assert response.json()["tags"] == []


def test_create_ignores_status_and_author_from_body(author, other_user, payload):
    payload["status"] = "hidden"
    payload["author"] = other_user.id

    response = client_for(author).post(RECIPES_URL, payload, format="json")

    assert response.status_code == 201
    recipe = Recipe.objects.get()
    assert recipe.status == Recipe.Status.PUBLISHED
    assert recipe.author == author


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("steps", []),
        ("ingredients", []),
        ("cooking_time", 0),
        ("servings", 0),
        ("title", ""),
        ("difficulty", "impossible"),
        ("category_id", 9999),
    ],
)
def test_create_rejects_invalid_field(author, payload, field, value):
    payload[field] = value

    response = client_for(author).post(RECIPES_URL, payload, format="json")

    assert response.status_code == 400
    assert field in str(response.json())
    assert not Recipe.objects.exists()


def test_create_rejects_unknown_ingredient(author, payload):
    payload["ingredients"] = [{"ingredient_id": 9999, "amount": 1, "unit": "г"}]

    response = client_for(author).post(RECIPES_URL, payload, format="json")

    assert response.status_code == 400
    assert not Recipe.objects.exists()


def test_create_rejects_duplicate_ingredients(author, payload, beet):
    payload["ingredients"] = [
        {"ingredient_id": beet.id, "amount": 1, "unit": "шт"},
        {"ingredient_id": beet.id, "amount": 2, "unit": "шт"},
    ]

    response = client_for(author).post(RECIPES_URL, payload, format="json")

    assert response.status_code == 400
    assert not Recipe.objects.exists()


# ---------- Перегляд ----------


def test_detail_is_public(recipe):
    response = client_for().get(detail_url(recipe.id))

    assert response.status_code == 200
    data = response.json()
    assert data["title"] == "Борщ"
    assert data["steps"] == [{"order": 1, "text": "Приготуйте."}]
    assert data["tags"] == ["суп"]


def test_detail_of_missing_recipe_is_404(db):
    response = client_for().get(detail_url(9999))

    assert response.status_code == 404


def test_list_is_public_and_paginated(author, soups):
    for number in range(3):
        make_recipe(author, soups, f"Рецепт {number}")

    response = client_for().get(RECIPES_URL, {"limit": 2})

    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 3
    assert data["page"] == 1
    assert data["limit"] == 2
    assert len(data["data"]) == 2


def test_list_rejects_too_big_limit(db):
    response = client_for().get(RECIPES_URL, {"limit": 101})

    assert response.status_code == 400


# ---------- Редагування й видалення ----------


def test_author_updates_recipe(author, recipe, payload):
    response = client_for(author).put(detail_url(recipe.id), payload, format="json")

    assert response.status_code == 200
    recipe.refresh_from_db()
    assert recipe.title == "Борщ"
    assert recipe.cooking_time == 90
    assert list(recipe.steps.values_list("text", flat=True)) == [
        "Відваріть м'ясо.",
        "Додайте овочі.",
    ]
    assert recipe.recipe_ingredients.count() == 2


def test_update_without_tags_keeps_old_tags(author, recipe, payload):
    del payload["tags"]

    response = client_for(author).put(detail_url(recipe.id), payload, format="json")

    assert response.status_code == 200
    assert response.json()["tags"] == ["суп"]


def test_update_requires_token(recipe, payload):
    response = client_for().put(detail_url(recipe.id), payload, format="json")

    assert response.status_code == 401


def test_other_user_cannot_update(other_user, recipe, payload):
    response = client_for(other_user).put(detail_url(recipe.id), payload, format="json")

    assert response.status_code == 403
    recipe.refresh_from_db()
    assert recipe.cooking_time == 30


def test_moderator_cannot_update(moderator, recipe, payload):
    response = client_for(moderator).put(detail_url(recipe.id), payload, format="json")

    assert response.status_code == 403


def test_update_missing_recipe_is_404(author, payload):
    response = client_for(author).put(detail_url(9999), payload, format="json")

    assert response.status_code == 404


def test_author_deletes_recipe(author, recipe):
    response = client_for(author).delete(detail_url(recipe.id))

    assert response.status_code == 204
    assert not Recipe.objects.exists()


def test_moderator_deletes_recipe(moderator, recipe):
    response = client_for(moderator).delete(detail_url(recipe.id))

    assert response.status_code == 204
    assert not Recipe.objects.exists()


def test_delete_requires_token(recipe):
    response = client_for().delete(detail_url(recipe.id))

    assert response.status_code == 401
    assert Recipe.objects.exists()


def test_other_user_cannot_delete(other_user, recipe):
    response = client_for(other_user).delete(detail_url(recipe.id))

    assert response.status_code == 403
    assert Recipe.objects.exists()


# ---------- Приховані рецепти ----------


@pytest.fixture
def hidden_recipe(author, soups):
    return make_recipe(author, soups, "Прихований", status=Recipe.Status.HIDDEN)


def test_hidden_recipe_is_not_in_list(recipe, hidden_recipe):
    response = client_for().get(RECIPES_URL)

    titles = [item["title"] for item in response.json()["data"]]
    assert titles == ["Борщ"]


def test_hidden_recipe_is_404_for_guest_and_other_user(other_user, hidden_recipe):
    assert client_for().get(detail_url(hidden_recipe.id)).status_code == 404
    response = client_for(other_user).get(detail_url(hidden_recipe.id))
    assert response.status_code == 404


def test_hidden_recipe_is_404_for_edit_and_delete(other_user, hidden_recipe):
    url = detail_url(hidden_recipe.id)
    client = client_for(other_user)

    assert client.put(url, {}).status_code == 404
    assert client.delete(url).status_code == 404


def test_hidden_recipe_is_visible_to_author_and_moderator(
    author, moderator, hidden_recipe
):
    for user in (author, moderator):
        response = client_for(user).get(detail_url(hidden_recipe.id))

        assert response.status_code == 200
        assert response.json()["status"] == "hidden"


# ---------- Фільтри й сортування ----------


def list_titles(**params):
    response = client_for().get(RECIPES_URL, params)
    assert response.status_code == 200
    return sorted(item["title"] for item in response.json()["data"])


def test_filter_by_ingredients_requires_all_of_them(author, soups, beet, cabbage):
    make_recipe(author, soups, "Борщ", ingredients=[beet, cabbage])
    make_recipe(author, soups, "Капусняк", ingredients=[cabbage])

    assert list_titles(ingredients=f"{beet.id},{cabbage.id}") == ["Борщ"]
    assert list_titles(ingredients=str(cabbage.id)) == ["Борщ", "Капусняк"]


def test_filter_by_ingredients_rejects_non_numbers(db):
    response = client_for().get(RECIPES_URL, {"ingredients": "1,abc"})

    assert response.status_code == 400


def test_filter_by_ingredients_ignores_repeats(author, soups, beet, cabbage):
    make_recipe(author, soups, "Борщ", ingredients=[beet, cabbage])

    repeated = ",".join([str(beet.id)] * 65)

    assert list_titles(ingredients=repeated) == ["Борщ"]


def test_filter_by_category(author, soups, desserts):
    make_recipe(author, soups, "Борщ")
    make_recipe(author, desserts, "Сирники")

    assert list_titles(category=desserts.id) == ["Сирники"]


def test_filter_by_tag(author, soups):
    make_recipe(author, soups, "Борщ", tags=["обід"])
    make_recipe(author, soups, "Окрошка", tags=["літо"])

    assert list_titles(tag="літо") == ["Окрошка"]


def test_filter_by_author(author, other_user, soups):
    make_recipe(author, soups, "Борщ")
    make_recipe(other_user, soups, "Юшка")

    assert list_titles(author=other_user.id) == ["Юшка"]


def test_filter_by_max_time_and_difficulty(author, soups):
    make_recipe(author, soups, "Швидкий", cooking_time=15, difficulty="easy")
    make_recipe(author, soups, "Довгий", cooking_time=120, difficulty="easy")
    make_recipe(author, soups, "Складний", cooking_time=15, difficulty="hard")

    assert list_titles(max_time=30, difficulty="easy") == ["Швидкий"]


def test_filter_rejects_unknown_difficulty(db):
    response = client_for().get(RECIPES_URL, {"difficulty": "impossible"})

    assert response.status_code == 400


def test_search_by_title(author, soups):
    make_recipe(author, soups, "Борщ український")
    make_recipe(author, soups, "Юшка")

    assert list_titles(search="Борщ") == ["Борщ український"]


def test_sort_by_cooking_time(author, soups):
    make_recipe(author, soups, "Довгий", cooking_time=120)
    make_recipe(author, soups, "Швидкий", cooking_time=10)

    response = client_for().get(RECIPES_URL, {"sort": "time_asc"})

    titles = [item["title"] for item in response.json()["data"]]
    assert titles == ["Швидкий", "Довгий"]


def test_sort_rejects_unknown_value(db):
    response = client_for().get(RECIPES_URL, {"sort": "random"})

    assert response.status_code == 400


# ---------- Довідники ----------


def test_categories_list(soups, desserts):
    response = client_for().get(CATEGORIES_URL)

    assert response.status_code == 200
    assert [item["name"] for item in response.json()] == ["Десерти", "Супи"]


def test_ingredients_search(beet, cabbage):
    response = client_for().get(INGREDIENTS_URL, {"search": "Бур"})

    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 1
    assert data["data"] == [{"id": beet.id, "name": "Буряк"}]


def test_tags_list_is_paginated(db):
    Tag.objects.bulk_create([Tag(name=f"тег {number}") for number in range(3)])

    response = client_for().get(TAGS_URL, {"limit": 2})

    assert response.status_code == 200
    assert response.json()["total"] == 3
    assert len(response.json()["data"]) == 2


@pytest.mark.parametrize("url", [CATEGORIES_URL, INGREDIENTS_URL, TAGS_URL])
def test_reference_lists_are_read_only(author, url):
    response = client_for(author).post(url, {"name": "Нове"}, format="json")

    assert response.status_code == 405


# ---------- Модерація в адмінці ----------


def test_admin_action_hides_and_publishes_recipe(admin_client, recipe):
    changelist = "/admin/recipes/recipe/"

    admin_client.post(
        changelist, {"action": "hide_recipes", "_selected_action": [recipe.id]}
    )
    recipe.refresh_from_db()
    assert recipe.status == Recipe.Status.HIDDEN

    admin_client.post(
        changelist, {"action": "publish_recipes", "_selected_action": [recipe.id]}
    )
    recipe.refresh_from_db()
    assert recipe.status == Recipe.Status.PUBLISHED


# ---------- Документація API ----------


def test_swagger_constants_match_views():
    from . import openapi, views

    assert openapi.SORT_VALUES == list(views.SORT_OPTIONS)
    assert openapi.MAX_LIMIT == views.MAX_LIMIT


def test_schema_describes_recipe_endpoints(api_client, db):
    response = api_client.get("/api/schema/")

    assert response.status_code == 200
    schema = response.content.decode()
    for path in [
        "/api/v1/recipes/:",
        "/api/v1/recipes/{id}/:",
        "/api/v1/categories/:",
        "/api/v1/ingredients/:",
        "/api/v1/tags/:",
    ]:
        assert path in schema


# ---------- Пошук кирилицею ----------


@pytest.mark.parametrize("query", ["бур", "Бур", "БУРЯК", "уряк"])
def test_ingredient_search_ignores_case_for_cyrillic(beet, cabbage, query):
    response = client_for().get(INGREDIENTS_URL, {"search": query})

    assert [item["name"] for item in response.json()["data"]] == ["Буряк"]


@pytest.mark.parametrize("query", ["борщ", "БОРЩ", "Український"])
def test_recipe_search_ignores_case_for_cyrillic(author, soups, query):
    make_recipe(author, soups, "Борщ український")
    make_recipe(author, soups, "Юшка")

    assert list_titles(search=query) == ["Борщ український"]


def test_tag_search_ignores_case_for_cyrillic(db):
    Tag.objects.create(name="Обід")

    response = client_for().get(TAGS_URL, {"search": "обід"})

    assert response.json()["total"] == 1


def test_admin_shows_ukrainian_names(admin_client, recipe):
    page = admin_client.get("/admin/recipes/recipe/").content.decode()

    assert "Виберіть рецепт" in page
    assert "Назва" in page
    assert "Статус" in page
    index = admin_client.get("/admin/").content.decode()
    for label in ["Рецепти", "Листи", "Соціальне", "Категорії", "Підписки"]:
        assert label in index
