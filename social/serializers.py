from django.contrib.auth import get_user_model
from rest_framework import serializers

from recipes.serializers import AuthorShortSerializer, RecipeListSerializer

from .models import Comment

User = get_user_model()


class CommentSerializer(serializers.ModelSerializer):
    author = AuthorShortSerializer(read_only=True)
    text = serializers.CharField(min_length=1, max_length=2000)

    class Meta:
        model = Comment
        fields = ["id", "text", "author", "created_at"]
        read_only_fields = ["id", "created_at"]


class PublicUserSerializer(serializers.ModelSerializer):
    recipes_count = serializers.IntegerField(read_only=True)
    followers_count = serializers.IntegerField(read_only=True)
    following_count = serializers.IntegerField(read_only=True)
    likes_received = serializers.IntegerField(read_only=True)
    is_followed = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "date_joined",
            "recipes_count",
            "followers_count",
            "following_count",
            "likes_received",
            "is_followed",
        ]

    def get_is_followed(self, user) -> bool:
        return bool(self.context.get("is_followed"))


class CommentPage(serializers.Serializer):
    data = CommentSerializer(many=True)
    page = serializers.IntegerField()
    limit = serializers.IntegerField()
    total = serializers.IntegerField()


class RecipePage(serializers.Serializer):
    data = RecipeListSerializer(many=True)
    page = serializers.IntegerField()
    limit = serializers.IntegerField()
    total = serializers.IntegerField()


class UserPage(serializers.Serializer):
    data = AuthorShortSerializer(many=True)
    page = serializers.IntegerField()
    limit = serializers.IntegerField()
    total = serializers.IntegerField()


class LikeResponse(serializers.Serializer):
    likes_count = serializers.IntegerField()


class FavoriteResponse(serializers.Serializer):
    favorited = serializers.BooleanField()


class FollowResponse(serializers.Serializer):
    is_followed = serializers.BooleanField()
