# Endpoints: recipe list with filters, detail, create/update/delete.
import logging

from django.contrib.auth import get_user_model
from django.db.models import Count, Q
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticatedOrReadOnly
from rest_framework.response import Response
from rest_framework.views import APIView

from social.services import notify_followers

from .models import Category, Ingredient, Recipe, Tag
from .openapi import (
    BAD_REQUEST,
    FORBIDDEN,
    NOT_FOUND,
    PAGINATION,
    RECIPE_FILTERS,
    SEARCH,
    UNAUTHORIZED,
    IngredientPageSerializer,
    RecipeListPageSerializer,
    RecipeResponseSerializer,
    TagPageSerializer,
)
from .permissions import IsAuthorOrAdminOrReadOnly
from .serializers import (
    CategorySerializer,
    IngredientSerializer,
    RecipeListSerializer,
    RecipeSerializer,
    TagSerializer,
)

User = get_user_model()

# Логер з назвою модуля ("recipes.views"). Налаштування — LOGGING у settings.py
logger = logging.getLogger(__name__)

MAX_LIMIT = 100
SORT_OPTIONS = {
    "newest": ("-created_at", "-id"),
    "time_asc": ("cooking_time", "id"),
    "popular": ("-likes_count", "-created_at", "-id"),
}


def get_or_404(queryset, pk, label):
    try:
        return queryset.get(pk=pk)
    except queryset.model.DoesNotExist:
        raise NotFound(f"{label} з id={pk} не знайдено.") from None


def int_param(request, name, default=None):
    raw = request.query_params.get(name)
    if raw is None:
        return default
    try:
        value = int(raw)
    except ValueError:
        raise ValidationError(f"Параметр {name} має бути цілим числом.") from None
    if value < 1:
        raise ValidationError(f"Параметр {name} має бути не менше 1.")
    return value


def paginate(request, queryset, serializer_class):
    page = int_param(request, "page", default=1)
    limit = int_param(request, "limit", default=20)
    if limit > MAX_LIMIT:
        raise ValidationError(f"Параметр limit не може перевищувати {MAX_LIMIT}.")
    start = (page - 1) * limit
    items = queryset[start : start + limit]
    return {
        "data": serializer_class(items, many=True).data,
        "page": page,
        "limit": limit,
        "total": queryset.count(),
    }


def text_search(field, text):
    """Умова «поле містить текст» без різниці великих і малих літер.

    SQLite ігнорує регістр лише для латиниці, тож «бур» не знайшов би «Буряк».
    Тому шукаємо ще й варіанти тексту з малої, з великої літери й великими
    літерами. На PostgreSQL icontains і так працює для кирилиці.
    """
    variants = {text, text.lower(), text.capitalize(), text.upper()}
    condition = Q()
    for variant in variants:
        condition |= Q(**{f"{field}__icontains": variant})
    return condition


def recipe_queryset():
    return Recipe.objects.select_related("category", "author").annotate(
        likes_count=Count("likes", distinct=True),
        comments_count=Count("comments", distinct=True),
    )


def filter_recipes(request, queryset, ignore=()):
    params = request.query_params

    search = params.get("search")
    if search:
        queryset = queryset.filter(text_search("title", search))

    category_id = int_param(request, "category")
    if category_id:
        queryset = queryset.filter(category_id=category_id)

    author_id = int_param(request, "author") if "author" not in ignore else None
    if author_id:
        queryset = queryset.filter(author_id=author_id)

    ingredients = params.get("ingredients")
    if ingredients:
        ids = set()
        for raw in ingredients.split(","):
            try:
                ids.add(int(raw))
            except ValueError:
                raise ValidationError(
                    "Параметр ingredients має бути списком id через кому."
                ) from None
        # Один JOIN замість JOIN на кожен id: інакше понад 64 повтори
        # валять запит на "at most 64 tables in a join", а повтори в параметрі
        # дають той самий результат
        queryset = queryset.annotate(
            matched_ingredients=Count(
                "ingredients", filter=Q(ingredients__id__in=ids), distinct=True
            )
        ).filter(matched_ingredients=len(ids))

    tag = params.get("tag")
    if tag:
        queryset = queryset.filter(tags__name=tag)
    difficulty = params.get("difficulty")
    if difficulty:
        if difficulty not in Recipe.Difficulty.values:
            allowed = ", ".join(Recipe.Difficulty.values)
            raise ValidationError(f"Параметр difficulty має бути одним із: {allowed}.")
        queryset = queryset.filter(difficulty=difficulty)

    max_time = int_param(request, "max_time")
    if max_time:
        queryset = queryset.filter(cooking_time__lte=max_time)

    return queryset


def sort_recipes(request, queryset):
    sort = request.query_params.get("sort", "newest")
    if sort not in SORT_OPTIONS:
        allowed = ", ".join(SORT_OPTIONS)
        raise ValidationError(f"Параметр sort має бути одним із: {allowed}.")
    return queryset.order_by(*SORT_OPTIONS[sort])


class RecipeListView(APIView):
    # Список бачать усі, створювати рецепти можуть лише авторизовані
    permission_classes = [IsAuthenticatedOrReadOnly]

    @extend_schema(
        summary="Список рецептів",
        description="Лише опубліковані рецепти. Доступно всім.",
        operation_id="v1_recipes_list",
        parameters=RECIPE_FILTERS + PAGINATION,
        responses={200: RecipeListPageSerializer, 400: BAD_REQUEST},
    )
    def get(self, request):
        logger.debug("Список рецептів, параметри: %s", dict(request.query_params))
        recipes = filter_recipes(request, recipe_queryset())
        recipes = recipes.filter(status=Recipe.Status.PUBLISHED)
        recipes = sort_recipes(request, recipes)

        return Response(paginate(request, recipes, RecipeListSerializer))

    @extend_schema(
        summary="Створити рецепт",
        description=(
            "Автор — поточний користувач. Кроки передаються списком текстів і "
            "нумеруються автоматично. Невідомі теги створюються. Підписники "
            "автора отримують лист про новий рецепт."
        ),
        request=RecipeSerializer,
        responses={
            201: RecipeResponseSerializer,
            400: BAD_REQUEST,
            401: UNAUTHORIZED,
        },
    )
    def post(self, request):
        serializer = RecipeSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        # Автор рецепта — поточний користувач, його не передають у тілі
        recipe = serializer.save(author=request.user)
        notify_followers(recipe)
        logger.info("Створено рецепт id=%s автором id=%s", recipe.id, request.user.id)
        return Response(serializer.data, status=status.HTTP_201_CREATED)


def visible_recipe_or_404(request, pk):
    """Рецепт, якого немає або який прихований від цього користувача."""
    recipe = get_or_404(recipe_queryset(), pk, "Рецепт")
    if recipe.status == Recipe.Status.HIDDEN and (
        recipe.author_id != request.user.id and not request.user.is_staff
    ):
        raise NotFound(f"Рецепт з id={recipe.pk} не знайдено")
    return recipe


class RecipeDetailView(APIView):
    """змінювати — лише автор, видаляти — автор або адміністратор"""

    permission_classes = [IsAuthorOrAdminOrReadOnly]

    @extend_schema(
        summary="Рецепт",
        description=(
            "Прихований модератором рецепт бачать лише автор і адміністратор, "
            "іншим він повертає 404."
        ),
        responses={200: RecipeResponseSerializer, 404: NOT_FOUND},
    )
    def get(self, request, pk):
        queryset = recipe_queryset().prefetch_related(
            "recipe_ingredients__ingredient", "steps", "tags"
        )
        recipe = get_or_404(queryset, pk, "Рецепт")
        if recipe.status == Recipe.Status.HIDDEN and (
            recipe.author_id != request.user.id and not request.user.is_staff
        ):
            raise NotFound(f"Рецепт з id={recipe.pk} не знайдено")

        return Response(RecipeSerializer(recipe, context={"request": request}).data)

    @extend_schema(
        summary="Змінити рецепт",
        description=(
            "Лише автор. Інгредієнти й кроки замінюються повністю. "
            "Без поля tags теги лишаються старими. Прихований модератором "
            "рецепт для інших користувачів - 404, як і неіснуючий."
        ),
        request=RecipeSerializer,
        responses={
            200: RecipeResponseSerializer,
            400: BAD_REQUEST,
            401: UNAUTHORIZED,
            403: FORBIDDEN,
            404: NOT_FOUND,
        },
    )
    def put(self, request, pk):
        recipe = visible_recipe_or_404(request, pk)
        self.check_object_permissions(request, recipe)
        serializer = RecipeSerializer(
            recipe, data=request.data, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        logger.info("Оновлено рецепт id=%s користувачем id=%s", pk, request.user.id)
        return Response(serializer.data)

    @extend_schema(
        summary="Видалити рецепт",
        description=(
            "Автор або адміністратор. Прихований модератором рецепт для інших "
            "користувачів - 404, як і неіснуючий."
        ),
        responses={
            204: OpenApiResponse(description="Рецепт видалено"),
            401: UNAUTHORIZED,
            403: FORBIDDEN,
            404: NOT_FOUND,
        },
    )
    def delete(self, request, pk):
        recipe = visible_recipe_or_404(request, pk)
        self.check_object_permissions(request, recipe)
        recipe.delete()
        logger.info("Видалено рецепт id=%s користувачем id=%s", pk, request.user.id)
        return Response(status=status.HTTP_204_NO_CONTENT)


class IngredientListView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(
        summary="Інгредієнти",
        description="Довідник лише для читання, змінюється в адмінці.",
        parameters=[SEARCH, *PAGINATION],
        responses={200: IngredientPageSerializer, 400: BAD_REQUEST},
    )
    def get(self, request):
        ingredients = Ingredient.objects.all()
        search = request.query_params.get("search")
        if search:
            ingredients = ingredients.filter(text_search("name", search))
        return Response(paginate(request, ingredients, IngredientSerializer))


class TagListView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(
        summary="Теги",
        description="Нові теги створюються разом із рецептом.",
        parameters=[SEARCH, *PAGINATION],
        responses={200: TagPageSerializer, 400: BAD_REQUEST},
    )
    def get(self, request):
        tags = Tag.objects.all()
        search = request.query_params.get("search")
        if search:
            tags = tags.filter(text_search("name", search))
        return Response(paginate(request, tags, TagSerializer))


class CategoryListView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(
        summary="Категорії",
        description="Усі категорії без пагінації. Змінюються в адмінці.",
        responses={200: CategorySerializer(many=True)},
    )
    def get(self, request):
        categories = Category.objects.all()
        return Response(CategorySerializer(categories, many=True).data)
