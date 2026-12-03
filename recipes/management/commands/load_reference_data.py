# Fills the reference lists (categories, ingredients) for a fresh database.
# Through the API they are read-only, so without them a recipe cannot be created.
# The lists live in recipes/data/reference_data.json.
import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from recipes.models import Category, Ingredient

DATA_FILE = Path(__file__).resolve().parents[2] / "data" / "reference_data.json"


def read_reference_data(path=DATA_FILE):
    """Категорії й інгредієнти з JSON: {"categories": [...], "ingredients": [...]}."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise CommandError(f"Не вдалося прочитати {path}: {error}") from error
    for key in ("categories", "ingredients"):
        names = data.get(key)
        if not isinstance(names, list) or not all(isinstance(n, str) for n in names):
            raise CommandError(f"У {path} поле {key} має бути списком назв.")
    return data


class Command(BaseCommand):
    help = "Додає в базу категорії та інгредієнти, яких там ще немає."

    def add_arguments(self, parser):
        parser.add_argument(
            "--file",
            default=str(DATA_FILE),
            help="JSON з категоріями й інгредієнтами (за замовчуванням "
            "recipes/data/reference_data.json).",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        data = read_reference_data(options["file"])
        categories = self._create(Category, data["categories"])
        ingredients = self._create(Ingredient, data["ingredients"])
        self.stdout.write(
            f"Додано категорій: {categories}, інгредієнтів: {ingredients}."
        )

    @staticmethod
    def _create(model, names):
        # Наявні записи не чіпаємо, тож команду можна запускати повторно
        existing = set(model.objects.values_list("name", flat=True))
        new = [
            model(name=name) for name in dict.fromkeys(names) if name not in existing
        ]
        model.objects.bulk_create(new)
        return len(new)
