# Tests: load_reference_data fills empty reference lists and can be rerun safely.
from io import StringIO

import pytest
from django.core.management import call_command

from .management.commands.load_reference_data import CATEGORIES, INGREDIENTS
from .models import Category, Ingredient


def run_command():
    out = StringIO()
    call_command("load_reference_data", stdout=out)
    return out.getvalue()


@pytest.mark.django_db
def test_command_fills_empty_database():
    output = run_command()

    assert Category.objects.count() == len(CATEGORIES)
    assert Ingredient.objects.count() == len(INGREDIENTS)
    assert f"категорій: {len(CATEGORIES)}" in output


@pytest.mark.django_db
def test_command_can_be_run_twice():
    run_command()

    output = run_command()

    assert "категорій: 0, інгредієнтів: 0" in output
    assert Category.objects.count() == len(CATEGORIES)


@pytest.mark.django_db
def test_command_keeps_existing_records():
    soups = Category.objects.create(name="Супи")
    Category.objects.create(name="Власна категорія")

    run_command()

    assert Category.objects.get(name="Супи") == soups
    assert Category.objects.filter(name="Власна категорія").exists()
    assert Category.objects.count() == len(CATEGORIES) + 1


def test_reference_lists_have_no_duplicates():
    assert len(set(CATEGORIES)) == len(CATEGORIES)
    assert len(set(INGREDIENTS)) == len(INGREDIENTS)
