# Recipe with nested ingredients, steps and tags.
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db import transaction
from rest_framework import serializers

from .models import Category, Ingredient, Recipe, RecipeIngredient, RecipeStep, Tag

User = get_user_model()


def annotated_count(recipe, annotation, related):
    value = getattr(recipe, annotation, None)
    if value is not None:
        return value
    return getattr(recipe, related).count()


def has_related(queryset, request):
    user = getattr(request, "user", None)
    return bool(user and user.is_authenticated and queryset.filter(user=user).exists())


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "name"]


class IngredientSerializer(serializers.ModelSerializer):
    class Meta:
        model = Ingredient
        fields = ["id", "name"]


class TagSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tag
        fields = ["id", "name"]


class AuthorShortSerializer(serializers.ModelSerializer):
    """Автор у складі рецепта: лише id та ім'я."""

    class Meta:
        model = User
        fields = ["id", "username"]


class RecipeIngredientSerializer(serializers.Serializer):
    # Лише на вході: id інгредієнта
    ingredient_id = serializers.PrimaryKeyRelatedField(
        source="ingredient",
        queryset=Ingredient.objects.all(),
        write_only=True,
    )
    # Лише на виході: id і назва інгредієнта
    id = serializers.IntegerField(source="ingredient_id", read_only=True)
    name = serializers.CharField(source="ingredient.name", read_only=True)
    # coerce_to_string=False: у відповіді число (2.0), а не рядок ("2.00")
    amount = serializers.DecimalField(
        max_digits=8,
        decimal_places=2,
        min_value=Decimal("0.01"),
        coerce_to_string=False,
    )
    unit = serializers.CharField(max_length=20)


class RecipeSerializer(serializers.ModelSerializer):
    # На вході приймаємо id категорії, на виході віддаємо об'єкт category
    category_id = serializers.PrimaryKeyRelatedField(
        source="category",
        queryset=Category.objects.all(),
        write_only=True,
    )
    category = CategorySerializer(read_only=True)
    # Автора не передають у запиті: його підставляє в'юха з токена
    author = AuthorShortSerializer(read_only=True)
    likes_count = serializers.SerializerMethodField()
    comments_count = serializers.SerializerMethodField()
    is_liked = serializers.SerializerMethodField()
    is_favorited = serializers.SerializerMethodField()
    ingredients = RecipeIngredientSerializer(
        source="recipe_ingredients",
        many=True,
        allow_empty=False,
    )
    steps = serializers.ListField(
        child=serializers.CharField(max_length=2000),
        allow_empty=False,
        write_only=True,
    )
    tags = serializers.ListField(
        child=serializers.CharField(max_length=100),
        required=False,
        write_only=True,
    )

    class Meta:
        model = Recipe
        fields = [
            "id",
            "title",
            "description",
            "cooking_time",
            "servings",
            "difficulty",
            "image_url",
            "created_at",
            "category_id",
            "category",
            "author",
            "likes_count",
            "comments_count",
            "is_liked",
            "is_favorited",
            "ingredients",
            "steps",
            "tags",
            "status",
        ]
        read_only_fields = ["id", "created_at", "status"]

    def get_likes_count(self, recipe) -> int:
        return annotated_count(recipe, "likes_count", "likes")

    def get_comments_count(self, recipe) -> int:
        return annotated_count(recipe, "comments_count", "comments")

    def get_is_liked(self, recipe) -> bool:
        return has_related(recipe.likes.all(), self.context.get("request"))

    def get_is_favorited(self, recipe) -> bool:
        return has_related(recipe.favorites.all(), self.context.get("request"))

    def validate_ingredients(self, items):
        ids = [item["ingredient"].id for item in items]
        if len(ids) != len(set(ids)):
            raise serializers.ValidationError(
                "Інгредієнти в рецепті не повинні повторюватись."
            )
        return items

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data["steps"] = []
        data["tags"] = []
        for step in instance.steps.all():
            data["steps"].append({"order": step.order, "text": step.text})
        for tag in instance.tags.all():
            data["tags"].append(tag.name)
        return data

    @transaction.atomic
    def create(self, validated_data):
        items = validated_data.pop("recipe_ingredients")
        steps = validated_data.pop("steps")
        tags = validated_data.pop("tags", [])
        recipe = Recipe.objects.create(**validated_data)
        self._save_items(recipe, items)
        self._save_steps(recipe, steps)
        self._save_tags(recipe, tags)
        return recipe

    @transaction.atomic
    def update(self, instance, validated_data):
        items = validated_data.pop("recipe_ingredients")
        steps = validated_data.pop("steps")
        tags = validated_data.pop("tags", None)
        for field, value in validated_data.items():
            setattr(instance, field, value)
        instance.save()
        instance.recipe_ingredients.all().delete()
        instance.steps.all().delete()
        self._save_items(instance, items)
        self._save_steps(instance, steps)
        if tags is not None:
            self._save_tags(instance, tags)
        return instance

    @staticmethod
    def _save_items(recipe, items):
        RecipeIngredient.objects.bulk_create(
            [RecipeIngredient(recipe=recipe, **item) for item in items]
        )

    @staticmethod
    def _save_steps(recipe, steps):
        RecipeStep.objects.bulk_create(
            [
                RecipeStep(recipe=recipe, order=i, text=text)
                for i, text in enumerate(steps, start=1)
            ]
        )

    @staticmethod
    def _save_tags(recipe, names):
        tags = []
        for name in names:
            tag, _ = Tag.objects.get_or_create(name=name)
            tags.append(tag)
        recipe.tags.set(tags)


class RecipeListSerializer(serializers.ModelSerializer):
    """Коротка версія рецепта для списків."""

    category = CategorySerializer(read_only=True)
    author = AuthorShortSerializer(read_only=True)
    likes_count = serializers.SerializerMethodField()
    comments_count = serializers.SerializerMethodField()

    class Meta:
        model = Recipe
        fields = [
            "id",
            "title",
            "cooking_time",
            "difficulty",
            "image_url",
            "category",
            "author",
            "likes_count",
            "comments_count",
            "servings",
            "created_at",
        ]

    def get_likes_count(self, recipe) -> int:
        return annotated_count(recipe, "likes_count", "likes")

    def get_comments_count(self, recipe) -> int:
        return annotated_count(recipe, "comments_count", "comments")
