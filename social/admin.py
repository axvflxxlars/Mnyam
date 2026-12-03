from django.contrib import admin

from .models import Comment, Favorite, Follow, Like


class ModerationAdmin(admin.ModelAdmin):
    # Записи створюються й змінюються лише через API: в адмінці їх видно й можна видалити
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(Comment)
class CommentAdmin(ModerationAdmin):
    list_display = ["id", "recipe", "author", "created_at"]
    search_fields = ["text", "author__username", "recipe__title"]
    list_select_related = ["recipe", "author"]


@admin.register(Like)
class LikeAdmin(ModerationAdmin):
    list_display = ["id", "recipe", "user", "created_at"]
    search_fields = ["user__username", "recipe__title"]
    list_select_related = ["recipe", "user"]


@admin.register(Favorite)
class FavoriteAdmin(ModerationAdmin):
    list_display = ["id", "recipe", "user", "created_at"]
    search_fields = ["user__username", "recipe__title"]
    list_select_related = ["recipe", "user"]


@admin.register(Follow)
class FollowAdmin(ModerationAdmin):
    list_display = ["id", "follower", "author", "created_at"]
    search_fields = ["follower__username", "author__username"]
    list_select_related = ["follower", "author"]
