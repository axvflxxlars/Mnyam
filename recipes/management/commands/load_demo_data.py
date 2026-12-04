# Fills a fresh database with demo content for a presentation: authors,
# recipes with ingredients, steps and photos, likes, comments, favorites and
# follows. The content lives in recipes/data/demo_data.json.
# Safe to rerun: existing users and recipes are kept, nothing is duplicated.
import json
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from recipes.models import (
    Category,
    Ingredient,
    Recipe,
    RecipeIngredient,
    RecipeStep,
    Tag,
)
from social.models import Comment, Favorite, Follow, Like
from users.models import User

DEFAULT_PASSWORD = "Mnyam2026!"
DATA_FILE = Path(__file__).resolve().parents[2] / "data" / "demo_data.json"


def read_demo_data(path=DATA_FILE):
    """Демо-дані з JSON. Формат описано в recipes/data/README.md."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise CommandError(f"Не вдалося прочитати {path}: {error}") from error
    required = ["authors", "recipes", "hidden_recipe", "follows", "likes"]
    required += ["favorites", "comments"]
    missing = [key for key in required if key not in data]
    if missing:
        raise CommandError(f"У {path} бракує полів: {', '.join(missing)}.")
    authors = set(data["authors"])
    titles = {recipe["title"] for recipe in data["recipes"]}
    for recipe in [*data["recipes"], data["hidden_recipe"]]:
        if recipe["author"] not in authors:
            raise CommandError(
                f"Рецепт «{recipe['title']}»: автора {recipe['author']} "
                "немає в authors."
            )
    for item in data["likes"] + data["favorites"] + data["comments"]:
        if item["recipe"] not in titles:
            raise CommandError(f"Рецепта «{item['recipe']}» немає в recipes.")
    return data


class Command(BaseCommand):
    help = (
        "Наповнює базу демо-даними з recipes/data/demo_data.json: автори, "
        "рецепти з фото, лайки, коментарі, обране й підписки. "
        "Повторний запуск нічого не дублює."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--password",
            default=DEFAULT_PASSWORD,
            help=(
                "Пароль нових демо-користувачів (за замовчуванням "
                f"{DEFAULT_PASSWORD}). Паролі наявних не змінюються."
            ),
        )
        parser.add_argument(
            "--file",
            default=str(DATA_FILE),
            help="JSON з демо-даними (за замовчуванням recipes/data/demo_data.json).",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        data = read_demo_data(options["file"])
        call_command("load_reference_data", stdout=self.stdout)
        # Довідники одним запитом, а не запитом на кожен інгредієнт
        self.categories = {item.name: item for item in Category.objects.all()}
        self.ingredients = {item.name: item for item in Ingredient.objects.all()}

        users, new_users = self._users(data["authors"], options["password"])
        now = timezone.now()
        recipes = {}
        for index, item in enumerate(data["recipes"]):
            recipe, _ = self._recipe(users, item, now - timedelta(days=index))
            recipes[recipe.title] = recipe
        hidden, created = self._recipe(
            users, data["hidden_recipe"], now - timedelta(hours=1)
        )
        # Ховаємо лише щойно створений рецепт: якщо адмін його вже опублікував,
        # повторний запуск це рішення не скасовує
        if created:
            Recipe.objects.filter(pk=hidden.pk).update(status=Recipe.Status.HIDDEN)

        # ignore_conflicts: наявні записи пропускаються завдяки унікальності в базі
        Follow.objects.bulk_create(
            [
                Follow(follower=users[item["follower"]], author=users[item["author"]])
                for item in data["follows"]
            ],
            ignore_conflicts=True,
        )
        Like.objects.bulk_create(
            [
                Like(recipe=recipes[item["recipe"]], user=users[name])
                for item in data["likes"]
                for name in item["users"]
            ],
            ignore_conflicts=True,
        )
        Favorite.objects.bulk_create(
            [
                Favorite(recipe=recipes[item["recipe"]], user=users[item["user"]])
                for item in data["favorites"]
            ],
            ignore_conflicts=True,
        )
        # У коментарів унікальності немає, тож пропускаємо вже наявні вручну.
        # exists() не падає, навіть якщо такий коментар уже є кілька разів
        existing = set(
            Comment.objects.filter(recipe__in=recipes.values()).values_list(
                "recipe_id", "author_id", "text"
            )
        )
        Comment.objects.bulk_create(
            [
                Comment(
                    recipe=recipes[item["recipe"]],
                    author=users[item["author"]],
                    text=item["text"],
                )
                for item in data["comments"]
                if (recipes[item["recipe"]].pk, users[item["author"]].pk, item["text"])
                not in existing
            ]
        )

        if new_users:
            password_note = (
                f"Пароль нових демо-користувачів ({', '.join(new_users)}): "
                f"{options['password']}"
            )
        else:
            password_note = "Усі демо-користувачі вже були, їхні паролі не змінено."
        self.stdout.write(
            f"Демо-дані готові: авторів {len(users)}, рецептів {len(recipes) + 1} "
            f"(1 прихований). {password_note}"
        )

    @staticmethod
    def _users(names, password):
        users = {
            user.username: user for user in User.objects.filter(username__in=names)
        }
        new_users = [name for name in names if name not in users]
        for name in new_users:
            user = User(username=name, email=f"{name}@example.com", email_verified=True)
            user.set_password(password)
            user.save()
            users[name] = user
        return users, new_users

    def _recipe(self, users, item, created_at):
        """Повертає (рецепт, чи щойно створений)."""
        photo_url = item.get("photo", {}).get("url", "")
        existing = Recipe.objects.filter(
            author=users[item["author"]], title=item["title"]
        ).first()
        if existing:
            # Рецепти з попередніх запусків отримують фото, але фото, яке
            # вже задав автор чи адмін, не перезаписуємо
            if photo_url and not existing.image_url:
                Recipe.objects.filter(pk=existing.pk).update(image_url=photo_url)
            return existing, False

        recipe = Recipe.objects.create(
            author=users[item["author"]],
            title=item["title"],
            category=self.categories[item["category"]],
            cooking_time=item["cooking_time"],
            difficulty=item["difficulty"],
            servings=item["servings"],
            description=item["description"],
            image_url=photo_url,
        )
        # auto_now_add не дає задати дату під час створення, тому оновлюємо окремо:
        # так рецепти в каталозі мають різні дати, а не одну хвилину
        Recipe.objects.filter(pk=recipe.pk).update(created_at=created_at)
        RecipeIngredient.objects.bulk_create(
            RecipeIngredient(
                recipe=recipe,
                ingredient=self.ingredients[ingredient["name"]],
                amount=Decimal(ingredient["amount"]),
                unit=ingredient["unit"],
            )
            for ingredient in item["ingredients"]
        )
        RecipeStep.objects.bulk_create(
            RecipeStep(recipe=recipe, order=number, text=text)
            for number, text in enumerate(item["steps"], start=1)
        )
        recipe.tags.set(
            Tag.objects.get_or_create(name=name)[0] for name in item["tags"]
        )
        return recipe, True
