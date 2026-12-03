from django.contrib import admin

from .models import Comment, Favorite, Follow, Like


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ["id", "recipe", "author", "created_at"]
    search_fields = ["text", "author__username", "recipe__title"]
    list_select_related = ["recipe", "author"]


@admin.register(Like)
class LikeAdmin(admin.ModelAdmin):
    list_display = ["id", "recipe", "user", "created_at"]
    search_fields = ["user__username", "recipe__title"]
    list_select_related = ["recipe", "user"]


@admin.register(Favorite)
class FavoriteAdmin(admin.ModelAdmin):
    list_display = ["id", "recipe", "user", "created_at"]
    search_fields = ["user__username", "recipe__title"]
    list_select_related = ["recipe", "user"]


@admin.register(Follow)
class FollowAdmin(admin.ModelAdmin):
    list_display = ["id", "follower", "author", "created_at"]
    search_fields = ["follower__username", "author__username"]
    list_select_related = ["follower", "author"]
