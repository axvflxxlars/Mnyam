# Paths: /api/v1/recipes/, /api/v1/categories/, /api/v1/ingredients/, /api/v1/tags/.
from django.urls import path

from . import views

urlpatterns = [
    path("recipes/", views.RecipeListView.as_view()),
    path("recipes/<int:pk>/", views.RecipeDetailView.as_view()),
    path("categories/", views.CategoryListView.as_view()),
    path("ingredients/", views.IngredientListView.as_view()),
    path("tags/", views.TagListView.as_view()),
]
