from django.urls import path

from . import views

urlpatterns = [
    path("recipes/<int:pk>/comments/", views.RecipeCommentsView.as_view()),
    path("comments/<int:pk>/", views.CommentDetailView.as_view()),
    path("recipes/<int:pk>/likes/", views.RecipeLikeView.as_view()),
    path("recipes/<int:pk>/favorites/", views.RecipeFavoriteView.as_view()),
    path("favorites/", views.FavoriteListView.as_view()),
    path("feed/", views.FeedView.as_view()),
    path("users/<int:pk>/", views.PublicUserView.as_view()),
    path("users/<int:pk>/recipes/", views.UserRecipesView.as_view()),
    path("users/<int:pk>/follow/", views.FollowView.as_view()),
    path("following/", views.FollowingListView.as_view()),
]
