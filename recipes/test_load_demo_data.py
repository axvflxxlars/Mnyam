# Tests: load_demo_data fills the database for a presentation and can be rerun.
from io import StringIO

import pytest
from django.core import mail
from django.core.management import call_command

from notifications.models import EmailMessage
from social.models import Comment, Favorite, Follow, Like
from users.models import User

from .management.commands.load_demo_data import (
    AUTHORS,
    COMMENTS,
    DEFAULT_PASSWORD,
    FOLLOWS,
    RECIPES,
)
from .models import Recipe


def run_command(*args):
    out = StringIO()
    call_command("load_demo_data", *args, stdout=out)
    return out.getvalue()


@pytest.mark.django_db
def test_command_creates_demo_content():
    output = run_command()

    assert User.objects.filter(username__in=AUTHORS).count() == len(AUTHORS)
    assert Recipe.objects.filter(status="published").count() == len(RECIPES)
    assert Recipe.objects.filter(status="hidden").count() == 1
    assert Follow.objects.count() == len(FOLLOWS)
    assert Comment.objects.count() == len(COMMENTS)
    assert Like.objects.exists()
    assert Favorite.objects.exists()
    assert DEFAULT_PASSWORD in output


@pytest.mark.django_db
def test_rerun_survives_duplicate_comment():
    run_command()
    comment = Comment.objects.first()
    Comment.objects.create(
        recipe=comment.recipe, author=comment.author, text=comment.text
    )

    run_command()

    assert Comment.objects.count() == len(COMMENTS) + 1


@pytest.mark.django_db
def test_rerun_keeps_recipe_published_by_moderator():
    run_command()
    hidden = Recipe.objects.get(status="hidden")
    Recipe.objects.filter(pk=hidden.pk).update(status="published")

    run_command()

    hidden.refresh_from_db()
    assert hidden.status == "published"


@pytest.mark.django_db
def test_rerun_reports_that_passwords_are_unchanged():
    run_command()

    output = run_command("--password", "Inshyi2026!")

    assert "Inshyi2026!" not in output
    assert "паролі не змінено" in output
    assert User.objects.get(username=AUTHORS[0]).check_password(DEFAULT_PASSWORD)


@pytest.mark.django_db
def test_command_uses_few_queries(django_assert_max_num_queries):
    with django_assert_max_num_queries(200):
        run_command()


@pytest.mark.django_db
def test_demo_recipes_have_ingredients_steps_and_different_dates():
    run_command()

    for recipe in Recipe.objects.all():
        assert recipe.recipe_ingredients.exists()
        assert recipe.steps.exists()
    dates = set(Recipe.objects.values_list("created_at", flat=True))
    assert len(dates) == Recipe.objects.count()


@pytest.mark.django_db
def test_command_can_be_run_twice():
    run_command()

    run_command()

    assert Recipe.objects.count() == len(RECIPES) + 1
    assert Comment.objects.count() == len(COMMENTS)
    assert User.objects.filter(username__in=AUTHORS).count() == len(AUTHORS)


@pytest.mark.django_db
def test_demo_users_can_log_in(api_client):
    run_command("--password", "Inshyi2026!")

    response = api_client.post(
        "/api/v1/auth/login/",
        {"username": AUTHORS[0], "password": "Inshyi2026!"},
    )

    assert response.status_code == 200
    assert User.objects.get(username=AUTHORS[0]).email_verified


@pytest.mark.django_db
def test_command_sends_no_letters():
    run_command()

    assert not EmailMessage.objects.exists()
    assert mail.outbox == []


@pytest.mark.django_db
def test_popular_sort_shows_most_liked_first(api_client):
    run_command()

    response = api_client.get("/api/v1/recipes/", {"sort": "popular", "limit": 2})

    titles = [item["title"] for item in response.json()["data"]]
    assert set(titles) == {"Борщ український", "Медовик із заварним кремом"}
