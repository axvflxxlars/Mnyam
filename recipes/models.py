# Recipes, categories, tags, ingredients, steps.
# Photo: one image_url, no file uploads. Status: published / hidden, no drafts.
# Ingredient link keeps both quantity and unit of measurement.
from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models


class Category(models.Model):
    name = models.CharField(max_length=100, unique=True, verbose_name="назва")

    class Meta:
        verbose_name = "категорія"
        verbose_name_plural = "категорії"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Ingredient(models.Model):
    name = models.CharField(max_length=100, unique=True, verbose_name="назва")

    class Meta:
        verbose_name = "інгредієнт"
        verbose_name_plural = "інгредієнти"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Recipe(models.Model):
    class Status(models.TextChoices):
        PUBLISHED = "published", "опубліковано"
        HIDDEN = "hidden", "заховано"

    class Difficulty(models.TextChoices):
        EASY = "easy", "Легко"
        MEDIUM = "medium", "Середньо"
        HARD = "hard", "Складно"

    title = models.CharField(max_length=200, verbose_name="назва")
    description = models.TextField(blank=True, verbose_name="опис")
    cooking_time = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
        help_text="Час приготування у хвилинах",
        verbose_name="час, хв",
    )
    servings = models.PositiveSmallIntegerField(
        default=1,
        validators=[MinValueValidator(1)],
        verbose_name="порції",
    )
    difficulty = models.CharField(
        max_length=10,
        choices=Difficulty.choices,
        default=Difficulty.EASY,
        verbose_name="складність",
    )
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.PUBLISHED,
        verbose_name="статус",
    )
    image_url = models.URLField(
        blank=True, max_length=500, verbose_name="фото (посилання)"
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="створено")
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="recipes",
        verbose_name="автор",
    )
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name="recipes",
        verbose_name="категорія",
    )
    ingredients = models.ManyToManyField(
        Ingredient,
        through="RecipeIngredient",
        related_name="recipes",
        verbose_name="інгредієнти",
    )
    tags = models.ManyToManyField(
        "Tag", blank=True, related_name="recipes", verbose_name="теги"
    )

    class Meta:
        verbose_name = "рецепт"
        verbose_name_plural = "рецепти"
        ordering = ["-created_at", "-id"]
        indexes = [
            # Список завжди фільтрується за статусом, далі — сортування або фільтр
            models.Index(
                fields=["status", "-created_at"], name="recipe_status_created"
            ),
            models.Index(
                fields=["status", "cooking_time"], name="recipe_status_cooking"
            ),
        ]

    def __str__(self):
        return self.title


class RecipeIngredient(models.Model):
    recipe = models.ForeignKey(
        Recipe,
        on_delete=models.CASCADE,
        related_name="recipe_ingredients",
        verbose_name="рецепт",
    )
    ingredient = models.ForeignKey(
        Ingredient,
        on_delete=models.PROTECT,
        related_name="recipe_ingredients",
        verbose_name="інгредієнт",
    )
    amount = models.DecimalField(
        max_digits=8, decimal_places=2, verbose_name="кількість"
    )
    unit = models.CharField(max_length=20, verbose_name="одиниця")

    class Meta:
        verbose_name = "інгредієнт рецепта"
        verbose_name_plural = "інгредієнти рецепта"
        constraints = [
            models.UniqueConstraint(
                fields=["recipe", "ingredient"],
                name="unique_recipe_ingredient",
            )
        ]

    def __str__(self):
        return f"{self.recipe} — {self.ingredient}"


class RecipeStep(models.Model):
    recipe = models.ForeignKey(
        Recipe,
        on_delete=models.CASCADE,
        related_name="steps",
        verbose_name="рецепт",
    )
    order = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1)],
        verbose_name="номер",
    )
    text = models.TextField(verbose_name="текст")

    class Meta:
        verbose_name = "крок"
        verbose_name_plural = "кроки"
        ordering = ["order"]
        constraints = [
            models.UniqueConstraint(
                fields=["recipe", "order"],
                name="unique_recipe_step_order",
            )
        ]

    def __str__(self):
        return f"{self.recipe} — крок {self.order}"


class Tag(models.Model):
    name = models.CharField(max_length=100, unique=True, verbose_name="назва")

    class Meta:
        verbose_name = "тег"
        verbose_name_plural = "теги"
        ordering = ["name"]

    def __str__(self):
        return self.name
