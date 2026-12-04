import pytest
from rest_framework.test import APIClient

from notifications.models import EmailMessage
from recipes.models import Category, Ingredient, Recipe
from social.models import Comment, Favorite, Follow, Like
from users.models import User

PASSWORD = "Recept12345!"
COMMENTS_URL = "/api/v1/recipes/{}/comments/"
COMMENT_URL = "/api/v1/comments/{}/"
LIKES_URL = "/api/v1/recipes/{}/likes/"
FAVORITES_URL = "/api/v1/recipes/{}/favorites/"
FAVORITE_LIST_URL = "/api/v1/favorites/"
FEED_URL = "/api/v1/feed/"
USER_URL = "/api/v1/users/{}/"
USER_RECIPES_URL = "/api/v1/users/{}/recipes/"
FOLLOW_URL = "/api/v1/users/{}/follow/"
FOLLOWING_URL = "/api/v1/following/"


def make_user(username):
    return User.objects.create_user(
        username=username,
        email=f"{username}@example.com",
        password=PASSWORD,
    )


def client_for(user=None):
    client = APIClient()
    if user:
        tokens = client.post(
            "/api/v1/auth/login/", {"username": user.username, "password": PASSWORD}
        ).json()
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
    return client


@pytest.mark.django_db
def test_reading_comments_is_not_throttled(borsch):
    url = COMMENTS_URL.format(borsch.id)
    client = client_for()

    for _ in range(61):
        assert client.get(url).status_code == 200


@pytest.fixture
def soups(db):
    return Category.objects.create(name="Супи")


@pytest.fixture
def beet(db):
    return Ingredient.objects.create(name="Буряк")


@pytest.fixture
def borsch(db, soups, beet, user):
    recipe = Recipe.objects.create(
        title="Борщ",
        cooking_time=90,
        servings=4,
        category=soups,
        author=user,
    )
    recipe.recipe_ingredients.create(ingredient=beet, amount=2, unit="шт")
    return recipe


@pytest.fixture
def taras(db):
    return make_user("taras")


@pytest.fixture
def yaryna(db):
    return make_user("yaryna")


@pytest.fixture
def taras_client(taras):
    return client_for(taras)


def test_guest_reads_comments_oldest_first(api_client, borsch, taras):
    Comment.objects.create(recipe=borsch, author=taras, text="Смачно")
    Comment.objects.create(recipe=borsch, author=taras, text="Записав рецепт")

    response = api_client.get(COMMENTS_URL.format(borsch.id))

    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 2
    assert [item["text"] for item in data["data"]] == ["Смачно", "Записав рецепт"]
    assert data["data"][0]["author"] == {"id": taras.id, "username": "taras"}


def test_guest_cannot_post_comment(api_client, borsch):
    response = api_client.post(COMMENTS_URL.format(borsch.id), {"text": "Смачно"})

    assert response.status_code == 401


def test_comment_requires_text(api_client, borsch, user):
    client = client_for(user)

    response = client.post(COMMENTS_URL.format(borsch.id), {"text": "  "})

    assert response.status_code == 400
    assert "text" in response.json()["details"]


def test_comment_queues_letter_to_author(borsch, taras, taras_client):
    response = taras_client.post(COMMENTS_URL.format(borsch.id), {"text": "Смачно"})

    assert response.status_code == 201
    assert response.json()["text"] == "Смачно"
    letter = EmailMessage.objects.get(kind=EmailMessage.Kind.COMMENT)
    assert letter.to_email == borsch.author.email
    assert "Смачно" in letter.body


def test_comment_on_own_recipe_sends_no_letter(borsch, user):
    client = client_for(user)

    assert (
        client.post(COMMENTS_URL.format(borsch.id), {"text": "Мій борщ"}).status_code
        == 201
    )
    assert EmailMessage.objects.count() == 0


def test_comment_on_unknown_recipe_returns_404(api_client, taras_client):
    response = taras_client.get(COMMENTS_URL.format(999))

    assert response.status_code == 404


def test_hidden_recipe_comments_are_closed_to_others(borsch, taras_client):
    borsch.status = Recipe.Status.HIDDEN
    borsch.save(update_fields=["status"])

    response = taras_client.get(COMMENTS_URL.format(borsch.id))

    assert response.status_code == 404


def test_comment_author_deletes_own_comment(borsch, taras, taras_client):
    comment = Comment.objects.create(recipe=borsch, author=taras, text="Смачно")

    response = taras_client.delete(COMMENT_URL.format(comment.id))

    assert response.status_code == 204
    assert not Comment.objects.exists()


def test_other_user_cannot_delete_comment(borsch, user, taras):
    comment = Comment.objects.create(recipe=borsch, author=taras, text="Смачно")
    client = client_for(user)

    response = client.delete(COMMENT_URL.format(comment.id))

    assert response.status_code == 403
    assert Comment.objects.count() == 1


def test_admin_deletes_foreign_comment(borsch, taras, user):
    comment = Comment.objects.create(recipe=borsch, author=taras, text="Спам")
    user.is_staff = True
    user.save(update_fields=["is_staff"])
    client = client_for(user)

    assert client.delete(COMMENT_URL.format(comment.id)).status_code == 204


def test_like_is_one_per_user_and_returns_count(borsch, taras_client, taras):
    first = taras_client.post(LIKES_URL.format(borsch.id))
    second = taras_client.post(LIKES_URL.format(borsch.id))

    assert first.status_code == 201
    assert second.status_code == 200
    assert second.json() == {"likes_count": 1}
    assert Like.objects.filter(recipe=borsch, user=taras).count() == 1


def test_like_sends_letter_to_recipe_author(borsch, taras_client):
    taras_client.post(LIKES_URL.format(borsch.id))

    letter = EmailMessage.objects.get(kind=EmailMessage.Kind.LIKE)
    assert letter.to_email == borsch.author.email


def test_liking_own_recipe_sends_no_letter(borsch, user):
    client = client_for(user)

    client.post(LIKES_URL.format(borsch.id))

    assert EmailMessage.objects.count() == 0


def test_unlike_missing_like_returns_204(borsch, taras_client):
    response = taras_client.delete(LIKES_URL.format(borsch.id))

    assert response.status_code == 204


def test_guest_cannot_like(borsch, api_client):
    response = api_client.post(LIKES_URL.format(borsch.id))

    assert response.status_code == 401


def test_favorite_is_idempotent_and_lists_recipe(borsch, taras_client, taras):
    first = taras_client.post(FAVORITES_URL.format(borsch.id))
    second = taras_client.post(FAVORITES_URL.format(borsch.id))

    assert first.status_code == 201
    assert second.status_code == 200
    assert second.json() == {"favorited": True}
    assert Favorite.objects.filter(recipe=borsch, user=taras).count() == 1

    listing = taras_client.get(FAVORITE_LIST_URL)

    assert listing.status_code == 200
    assert [item["id"] for item in listing.json()["data"]] == [borsch.id]


def test_favorite_list_hides_unpublished_recipes(borsch, taras_client):
    borsch.status = Recipe.Status.HIDDEN
    borsch.save(update_fields=["status"])
    Favorite.objects.create(recipe=borsch, user=User.objects.get(username="taras"))

    response = taras_client.get(FAVORITE_LIST_URL)

    assert response.json()["total"] == 0


def test_favorite_list_requires_token(api_client):
    assert api_client.get(FAVORITE_LIST_URL).status_code == 401


def test_follow_is_idempotent_and_sends_letter(taras, user, soups, beet):
    client = client_for(user)

    first = client.post(FOLLOW_URL.format(taras.id))
    second = client.post(FOLLOW_URL.format(taras.id))

    assert first.status_code == 201
    assert second.status_code == 200
    assert second.json() == {"is_followed": True}
    assert Follow.objects.filter(follower=user, author=taras).count() == 1
    assert EmailMessage.objects.filter(kind=EmailMessage.Kind.FOLLOW).count() == 1


def test_self_follow_is_rejected(user):
    client = client_for(user)

    response = client.post(FOLLOW_URL.format(user.id))

    assert response.status_code == 403
    assert not Follow.objects.exists()


def test_unfollow_unknown_user_returns_404(taras_client):
    assert taras_client.delete(FOLLOW_URL.format(999)).status_code == 404


def test_unfollow_returns_204_and_is_idempotent(taras, user):
    client = client_for(user)

    assert client.delete(FOLLOW_URL.format(taras.id)).status_code == 204
    assert not Follow.objects.exists()


def test_feed_shows_only_followed_authors(taras, yaryna, soups, beet, user):
    followed = Recipe.objects.create(
        title="Тарасів суп",
        cooking_time=30,
        servings=2,
        category=soups,
        author=taras,
    )
    Recipe.objects.create(
        title="Яринин суп",
        cooking_time=30,
        servings=2,
        category=soups,
        author=yaryna,
    )
    hidden = Recipe.objects.create(
        title="Прихований",
        cooking_time=30,
        servings=2,
        category=soups,
        author=taras,
        status=Recipe.Status.HIDDEN,
    )
    Follow.objects.create(follower=user, author=taras)
    client = client_for(user)

    response = client.get(FEED_URL)

    assert response.status_code == 200
    assert [item["id"] for item in response.json()["data"]] == [followed.id]
    assert response.json()["data"][0]["likes_count"] == 0
    assert hidden.id not in [item["id"] for item in response.json()["data"]]


def test_feed_requires_token(api_client):
    assert api_client.get(FEED_URL).status_code == 401


def test_following_lists_authors(taras, yaryna, user):
    Follow.objects.create(follower=user, author=taras)
    Follow.objects.create(follower=user, author=yaryna)
    client = client_for(user)

    response = client.get(FOLLOWING_URL)

    assert response.status_code == 200
    assert response.json()["data"] == [
        {"id": taras.id, "username": "taras"},
        {"id": yaryna.id, "username": "yaryna"},
    ]


def test_public_profile_counts(api_client, borsch, user, taras):
    Like.objects.create(recipe=borsch, user=taras)
    Comment.objects.create(recipe=borsch, author=taras, text="Смачно")
    Follow.objects.create(follower=taras, author=user)

    response = api_client.get(USER_URL.format(user.id))

    assert response.status_code == 200
    assert response.json() == {
        "id": user.id,
        "username": "olena",
        "date_joined": response.json()["date_joined"],
        "recipes_count": 1,
        "followers_count": 1,
        "following_count": 0,
        "likes_received": 1,
        "is_followed": False,
    }


def test_public_profile_marks_followed_author(borsch, taras, taras_client):
    Follow.objects.create(follower=taras, author=borsch.author)

    response = taras_client.get(USER_URL.format(borsch.author.id))

    assert response.json()["is_followed"] is True


def test_public_profile_unknown_user_returns_404(api_client, db):
    assert api_client.get(USER_URL.format(999)).status_code == 404


def test_user_recipes_lists_only_published(api_client, soups, beet, user):
    Recipe.objects.create(
        title="Борщ",
        cooking_time=90,
        servings=4,
        category=soups,
        author=user,
    )
    Recipe.objects.create(
        title="Схований",
        cooking_time=10,
        servings=1,
        category=soups,
        author=user,
        status=Recipe.Status.HIDDEN,
    )

    response = api_client.get(USER_RECIPES_URL.format(user.id))

    assert response.status_code == 200
    assert [item["title"] for item in response.json()["data"]] == ["Борщ"]


def test_recipe_list_reports_likes_and_comments(api_client, borsch, taras):
    Like.objects.create(recipe=borsch, user=taras)
    Comment.objects.create(recipe=borsch, author=taras, text="Смачно")

    response = api_client.get("/api/v1/recipes/")

    item = response.json()["data"][0]
    assert item["likes_count"] == 1
    assert item["comments_count"] == 1


def test_recipe_list_sorts_by_popular(api_client, soups, beet, user, taras):
    quiet = Recipe.objects.create(
        title="Тихий", cooking_time=10, servings=1, category=soups, author=user
    )
    loud = Recipe.objects.create(
        title="Гучний", cooking_time=20, servings=1, category=soups, author=user
    )
    Like.objects.create(recipe=loud, user=taras)

    response = api_client.get("/api/v1/recipes/", {"sort": "popular"})

    assert [item["id"] for item in response.json()["data"]] == [loud.id, quiet.id]


def test_recipe_detail_reports_viewer_flags(borsch, taras, taras_client):
    Like.objects.create(recipe=borsch, user=taras)

    response = taras_client.get(f"/api/v1/recipes/{borsch.id}/")

    assert response.status_code == 200
    assert response.json()["is_liked"] is True
    assert response.json()["is_favorited"] is False


def recipe_payload(soups, beet):
    return {
        "title": "Борщ",
        "cooking_time": 90,
        "servings": 4,
        "category_id": soups.id,
        "ingredients": [{"ingredient_id": beet.id, "amount": "2.00", "unit": "шт"}],
        "steps": ["Нарізати", "Варити"],
    }


def test_new_recipe_queues_letter_to_followers(soups, beet, user, taras, yaryna):
    Follow.objects.create(follower=taras, author=user)
    Follow.objects.create(follower=yaryna, author=taras)
    client = client_for(user)

    response = client.post(
        "/api/v1/recipes/", recipe_payload(soups, beet), format="json"
    )

    assert response.status_code == 201
    letters = EmailMessage.objects.filter(kind=EmailMessage.Kind.NEW_RECIPE)
    assert [letter.to_email for letter in letters] == ["taras@example.com"]
    assert "Борщ" in letters[0].body
    assert "olena" in letters[0].body


def test_recipe_update_sends_no_new_recipe_letter(soups, beet, user, taras):
    Follow.objects.create(follower=taras, author=user)
    recipe = Recipe.objects.create(
        title="Борщ",
        cooking_time=90,
        servings=4,
        category=soups,
        author=user,
    )
    client = client_for(user)

    response = client.put(
        f"/api/v1/recipes/{recipe.id}/", recipe_payload(soups, beet), format="json"
    )

    assert response.status_code == 200
    assert not EmailMessage.objects.filter(kind=EmailMessage.Kind.NEW_RECIPE).exists()


def test_comment_longer_than_limit_is_rejected(borsch, taras_client):
    response = taras_client.post(COMMENTS_URL.format(borsch.id), {"text": "а" * 2001})

    assert response.status_code == 400
    assert "text" in response.json()["details"]


def test_comment_on_unknown_recipe_post_returns_404(taras_client):
    response = taras_client.post(COMMENTS_URL.format(999), {"text": "Смачно"})

    assert response.status_code == 404


def test_comment_on_hidden_recipe_post_returns_404(borsch, taras_client):
    borsch.status = Recipe.Status.HIDDEN
    borsch.save(update_fields=["status"])

    response = taras_client.post(COMMENTS_URL.format(borsch.id), {"text": "Смачно"})

    assert response.status_code == 404


def test_comment_delete_requires_token(api_client, borsch, taras):
    comment = Comment.objects.create(recipe=borsch, author=taras, text="Смачно")

    assert api_client.delete(COMMENT_URL.format(comment.id)).status_code == 401


def test_deleting_unknown_comment_returns_404(taras_client):
    assert taras_client.delete(COMMENT_URL.format(999)).status_code == 404


def test_comments_list_reports_pagination(api_client, borsch, taras):
    for text in ("раз", "два", "три"):
        Comment.objects.create(recipe=borsch, author=taras, text=text)

    body = api_client.get(COMMENTS_URL.format(borsch.id), {"limit": 2}).json()

    assert (body["page"], body["limit"], body["total"]) == (1, 2, 3)
    assert len(body["data"]) == 2


def test_unlike_removes_existing_like(borsch, taras, taras_client):
    Like.objects.create(recipe=borsch, user=taras)

    assert taras_client.delete(LIKES_URL.format(borsch.id)).status_code == 204
    assert not Like.objects.filter(recipe=borsch, user=taras).exists()


def test_unlike_requires_token(api_client, borsch):
    assert api_client.delete(LIKES_URL.format(borsch.id)).status_code == 401


def test_like_unknown_recipe_returns_404(taras_client):
    assert taras_client.post(LIKES_URL.format(999)).status_code == 404


def test_like_hidden_recipe_returns_404(borsch, taras_client):
    borsch.status = Recipe.Status.HIDDEN
    borsch.save(update_fields=["status"])

    assert taras_client.post(LIKES_URL.format(borsch.id)).status_code == 404


def test_second_like_sends_no_second_letter(borsch, taras_client):
    taras_client.post(LIKES_URL.format(borsch.id))
    taras_client.post(LIKES_URL.format(borsch.id))

    assert EmailMessage.objects.filter(kind=EmailMessage.Kind.LIKE).count() == 1


def test_unfavorite_removes_existing_favorite(borsch, taras, taras_client):
    Favorite.objects.create(recipe=borsch, user=taras)

    assert taras_client.delete(FAVORITES_URL.format(borsch.id)).status_code == 204
    assert not Favorite.objects.filter(recipe=borsch, user=taras).exists()


def test_favorite_requires_token(api_client, borsch):
    assert api_client.post(FAVORITES_URL.format(borsch.id)).status_code == 401
    assert api_client.delete(FAVORITES_URL.format(borsch.id)).status_code == 401


def test_favorite_unknown_recipe_returns_404(taras_client):
    assert taras_client.post(FAVORITES_URL.format(999)).status_code == 404


def test_follow_requires_token(api_client, taras):
    assert api_client.post(FOLLOW_URL.format(taras.id)).status_code == 401
    assert api_client.delete(FOLLOW_URL.format(taras.id)).status_code == 401


def test_follow_unknown_user_returns_404(taras_client):
    assert taras_client.post(FOLLOW_URL.format(999)).status_code == 404


def test_unfollow_removes_existing_follow(taras, user):
    Follow.objects.create(follower=user, author=taras)
    client = client_for(user)

    assert client.delete(FOLLOW_URL.format(taras.id)).status_code == 204
    assert not Follow.objects.exists()


def test_following_requires_token(api_client):
    assert api_client.get(FOLLOWING_URL).status_code == 401


def test_profile_ignores_hidden_recipes_and_their_likes(
    api_client, borsch, user, taras, yaryna
):
    borsch.status = Recipe.Status.HIDDEN
    borsch.save(update_fields=["status"])
    Like.objects.create(recipe=borsch, user=taras)
    Follow.objects.create(follower=user, author=yaryna)

    body = api_client.get(USER_URL.format(user.id)).json()

    assert body["recipes_count"] == 0
    assert body["likes_received"] == 0
    assert body["following_count"] == 1


def test_user_recipes_ignores_author_param(api_client, borsch, user, taras):
    response = api_client.get(USER_RECIPES_URL.format(user.id), {"author": taras.id})

    assert response.status_code == 200
    assert [item["id"] for item in response.json()["data"]] == [borsch.id]


def test_user_recipes_rejects_bad_page(api_client, user):
    response = api_client.get(USER_RECIPES_URL.format(user.id), {"page": "abc"})

    assert response.status_code == 400


def test_user_recipes_unknown_user_returns_404(api_client, db):
    assert api_client.get(USER_RECIPES_URL.format(999)).status_code == 404
