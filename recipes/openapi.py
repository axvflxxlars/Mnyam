# Swagger descriptions for the recipe endpoints: page shapes, query parameters,
# error bodies. Used only by drf-spectacular, the API behaviour does not depend on it.
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, OpenApiResponse
from rest_framework import serializers

from .models import Recipe
from .serializers import (
    IngredientSerializer,
    RecipeListSerializer,
    RecipeSerializer,
    TagSerializer,
)

# Значення з views.py. Імпортувати їх звідти не можна: views.py імпортує цей файл
MAX_LIMIT = 100
SORT_VALUES = ["newest", "time_asc", "popular"]

# ---------- Відповіді ----------


class RecipeStepSerializer(serializers.Serializer):
    order = serializers.IntegerField()
    text = serializers.CharField()


class RecipeResponseSerializer(RecipeSerializer):
    """Рецепт у відповіді: кроки з номерами й теги назвами.

    У RecipeSerializer ці поля лише для запису, а у відповідь їх додає
    to_representation, тому для документації описуємо їх окремо.
    """

    steps = RecipeStepSerializer(many=True, read_only=True)
    tags = serializers.ListField(child=serializers.CharField(), read_only=True)


class RecipeListPageSerializer(serializers.Serializer):
    data = RecipeListSerializer(many=True)
    page = serializers.IntegerField()
    limit = serializers.IntegerField()
    total = serializers.IntegerField()


class IngredientPageSerializer(serializers.Serializer):
    data = IngredientSerializer(many=True)
    page = serializers.IntegerField()
    limit = serializers.IntegerField()
    total = serializers.IntegerField()


class TagPageSerializer(serializers.Serializer):
    data = TagSerializer(many=True)
    page = serializers.IntegerField()
    limit = serializers.IntegerField()
    total = serializers.IntegerField()


class ErrorSerializer(serializers.Serializer):
    """Формат помилок з config/exceptions.py."""

    error = serializers.CharField()
    details = serializers.DictField(
        required=False, help_text="Помилки полів, лише для 400"
    )


def error(description):
    return OpenApiResponse(ErrorSerializer, description=description)


BAD_REQUEST = error("Некоректні дані або параметри запиту")
UNAUTHORIZED = error("Немає токена або він прострочений")
FORBIDDEN = error("Змінювати рецепт може лише автор, видаляти — автор або адмін")
NOT_FOUND = error("Рецепта немає або його приховано модератором")

# ---------- Параметри запиту ----------

PAGINATION = [
    OpenApiParameter("page", int, description="Номер сторінки, з 1"),
    OpenApiParameter("limit", int, description=f"Скільки на сторінці, до {MAX_LIMIT}"),
]

SEARCH = OpenApiParameter("search", str, description="Пошук за назвою")

RECIPE_FILTERS = [
    OpenApiParameter("search", str, description="Пошук за назвою рецепта"),
    OpenApiParameter("category", int, description="id категорії"),
    OpenApiParameter("tag", str, description="Назва тегу"),
    OpenApiParameter(
        "ingredients",
        OpenApiTypes.STR,
        description="id інгредієнтів через кому, наприклад 5,8: рецепт має містити всі",
    ),
    OpenApiParameter("author", int, description="id автора"),
    OpenApiParameter(
        "difficulty",
        str,
        enum=Recipe.Difficulty.values,
        description="Складність",
    ),
    OpenApiParameter(
        "max_time", int, description="Найбільший час приготування, хвилин"
    ),
    OpenApiParameter(
        "sort",
        str,
        enum=SORT_VALUES,
        default="newest",
        description="newest — нові першими, time_asc — швидкі першими, "
        "popular — за кількістю лайків",
    ),
]
