# Admin: recipes, categories and tags are edited here by staff.
# Moderation: a recipe is hidden or published again with a list action.
from django.contrib import admin

from .models import Category, Ingredient, Recipe, RecipeIngredient, RecipeStep, Tag


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ["id", "name"]
    search_fields = ["name"]


@admin.register(Ingredient)
class IngredientAdmin(admin.ModelAdmin):
    list_display = ["id", "name"]
    search_fields = ["name"]


@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
    list_display = ["id", "name"]
    search_fields = ["name"]


class RecipeIngredientInline(admin.TabularInline):
    model = RecipeIngredient
    extra = 0
    autocomplete_fields = ["ingredient"]


class RecipeStepInline(admin.TabularInline):
    model = RecipeStep
    extra = 0


@admin.register(Recipe)
class RecipeAdmin(admin.ModelAdmin):
    list_display = ["id", "title", "author", "category", "status", "created_at"]
    list_display_links = ["id", "title"]
    list_filter = ["status", "category", "difficulty"]
    search_fields = ["title", "author__username"]
    list_select_related = ["author", "category"]
    autocomplete_fields = ["category"]
    filter_horizontal = ["tags"]
    inlines = [RecipeIngredientInline, RecipeStepInline]
    actions = ["hide_recipes", "publish_recipes"]

    @admin.action(description="Приховати вибрані рецепти")
    def hide_recipes(self, request, queryset):
        count = queryset.update(status=Recipe.Status.HIDDEN)
        self.message_user(request, f"Приховано рецептів: {count}.")

    @admin.action(description="Опублікувати вибрані рецепти")
    def publish_recipes(self, request, queryset):
        count = queryset.update(status=Recipe.Status.PUBLISHED)
        self.message_user(request, f"Опубліковано рецептів: {count}.")
