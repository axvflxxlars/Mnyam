# Fills the reference lists (categories, ingredients) for a fresh database.
# Through the API they are read-only, so without them a recipe cannot be created.
from django.core.management.base import BaseCommand
from django.db import transaction

from recipes.models import Category, Ingredient

CATEGORIES = [
    "Сніданки",
    "Супи",
    "Салати",
    "Основні страви",
    "Гарніри",
    "Випічка",
    "Десерти",
    "Напої",
]

INGREDIENTS = [
    # Овочі
    "Буряк",
    "Капуста",
    "Картопля",
    "Морква",
    "Цибуля",
    "Часник",
    "Помідори",
    "Огірки",
    "Перець болгарський",
    "Кабачок",
    "Баклажан",
    "Гриби печериці",
    "Зелень кропу",
    "Петрушка",
    # Фрукти
    "Яблука",
    "Лимон",
    "Банан",
    "Родзинки",
    # М'ясо й риба
    "Свинина",
    "Яловичина",
    "Куряче філе",
    "Фарш",
    "Сало",
    "Оселедець",
    "Лосось",
    # Молочне й яйця
    "Яйця",
    "Молоко",
    "Вершки",
    "Сметана",
    "Сир кисломолочний",
    "Сир твердий",
    "Фета",
    "Вершкове масло",
    "Кефір",
    # Крупи й борошно
    "Борошно пшеничне",
    "Рис",
    "Гречка",
    "Вівсяні пластівці",
    "Макарони",
    "Квасоля",
    "Хліб",
    # Бакалія й спеції
    "Цукор",
    "Сіль",
    "Перець чорний мелений",
    "Лавровий лист",
    "Олія соняшникова",
    "Оливкова олія",
    "Оцет",
    "Томатна паста",
    "Мед",
    "Розпушувач",
    "Дріжджі",
    "Ванільний цукор",
    "Какао",
    "Шоколад чорний",
]


class Command(BaseCommand):
    help = "Додає в базу категорії та інгредієнти, яких там ще немає."

    @transaction.atomic
    def handle(self, *args, **options):
        categories = self._create(Category, CATEGORIES)
        ingredients = self._create(Ingredient, INGREDIENTS)
        self.stdout.write(
            f"Додано категорій: {categories}, інгредієнтів: {ingredients}."
        )

    @staticmethod
    def _create(model, names):
        # Наявні записи не чіпаємо, тож команду можна запускати повторно
        existing = set(model.objects.values_list("name", flat=True))
        new = [model(name=name) for name in names if name not in existing]
        model.objects.bulk_create(new)
        return len(new)
