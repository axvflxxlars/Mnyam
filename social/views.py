from django.contrib.auth import get_user_model
from django.db.models import Count, Q
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.permissions import (
    AllowAny,
    IsAuthenticated,
    IsAuthenticatedOrReadOnly,
)
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from notifications.services import queue_email
from recipes.models import Recipe
from recipes.serializers import AuthorShortSerializer, RecipeListSerializer
from recipes.views import (
    filter_recipes,
    get_or_404,
    paginate,
    recipe_queryset,
    sort_recipes,
)

from .models import Comment, Favorite, Follow, Like
from .serializers import (
    CommentPage,
    CommentSerializer,
    FavoriteResponse,
    FollowResponse,
    LikeResponse,
    PublicUserSerializer,
    RecipePage,
    UserPage,
)

User = get_user_model()


def visible_recipe(request, pk):
    recipe = get_or_404(recipe_queryset(), pk, "Рецепт")
    if recipe.status == Recipe.Status.HIDDEN and (
        recipe.author_id != request.user.id and not request.user.is_staff
    ):
        raise NotFound(f"Рецепт з id={pk} не знайдено.")
    return recipe


def get_user_or_404(pk):
    try:
        return User.objects.get(pk=pk)
    except User.DoesNotExist:
        raise NotFound(f"Користувача з id={pk} не знайдено.") from None


def published_recipes():
    return recipe_queryset().filter(status=Recipe.Status.PUBLISHED)


class RecipeCommentsView(APIView):
    throttle_scope = "social"
    permission_classes = [IsAuthenticatedOrReadOnly]

    def get_throttles(self):
        # Ліміт соціальних дій стосується лише створення коментаря
        if self.request.method == "POST":
            return [ScopedRateThrottle()]
        return []

    @extend_schema(responses={200: CommentPage})
    def get(self, request, pk):
        recipe = visible_recipe(request, pk)
        comments = recipe.comments.select_related("author")

        return Response(paginate(request, comments, CommentSerializer))

    @extend_schema(request=CommentSerializer, responses={201: CommentSerializer})
    def post(self, request, pk):
        recipe = visible_recipe(request, pk)
        serializer = CommentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        comment = serializer.save(recipe=recipe, author=request.user)
        if recipe.author_id != request.user.id:
            queue_email(
                "comment",
                recipe.author,
                {"actor": request.user, "recipe": recipe, "text": comment.text},
            )

        return Response(CommentSerializer(comment).data, status=status.HTTP_201_CREATED)


class CommentDetailView(APIView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "social"
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        comment = get_or_404(Comment.objects.all(), pk, "Коментар")
        if comment.author_id != request.user.id and not request.user.is_staff:
            raise PermissionDenied(
                "Видаляти коментар може лише автор або адміністратор."
            )
        comment.delete()

        return Response(status=status.HTTP_204_NO_CONTENT)


class RecipeLikeView(APIView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "social"
    permission_classes = [IsAuthenticated]

    @extend_schema(request=None, responses={201: LikeResponse, 200: LikeResponse})
    def post(self, request, pk):
        recipe = visible_recipe(request, pk)
        _, created = Like.objects.get_or_create(recipe=recipe, user=request.user)
        if created and recipe.author_id != request.user.id:
            queue_email(
                "like", recipe.author, {"actor": request.user, "recipe": recipe}
            )

        return Response(
            {"likes_count": recipe.likes.count()},
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )

    @extend_schema(request=None, responses={204: None})
    def delete(self, request, pk):
        recipe = visible_recipe(request, pk)
        Like.objects.filter(recipe=recipe, user=request.user).delete()

        return Response(status=status.HTTP_204_NO_CONTENT)


class RecipeFavoriteView(APIView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "social"
    permission_classes = [IsAuthenticated]

    @extend_schema(
        request=None,
        responses={201: FavoriteResponse, 200: FavoriteResponse},
    )
    def post(self, request, pk):
        recipe = visible_recipe(request, pk)
        _, created = Favorite.objects.get_or_create(recipe=recipe, user=request.user)

        return Response(
            {"favorited": True},
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )

    @extend_schema(request=None, responses={204: None})
    def delete(self, request, pk):
        recipe = visible_recipe(request, pk)
        Favorite.objects.filter(recipe=recipe, user=request.user).delete()

        return Response(status=status.HTTP_204_NO_CONTENT)


class FavoriteListView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: RecipePage})
    def get(self, request):
        recipes = published_recipes().filter(favorites__user=request.user)

        return Response(paginate(request, recipes, RecipeListSerializer))


class FeedView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: RecipePage})
    def get(self, request):
        followed = Follow.objects.filter(follower=request.user).values("author")
        recipes = published_recipes().filter(author__in=followed)

        return Response(paginate(request, recipes, RecipeListSerializer))


class PublicUserView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses={200: PublicUserSerializer})
    def get(self, request, pk):
        profile = (
            User.objects.filter(pk=pk)
            .annotate(
                recipes_count=Count(
                    "recipes",
                    filter=Q(recipes__status=Recipe.Status.PUBLISHED),
                    distinct=True,
                ),
                followers_count=Count("follower_links", distinct=True),
                following_count=Count("following_links", distinct=True),
                likes_received=Count(
                    "recipes__likes",
                    filter=Q(recipes__status=Recipe.Status.PUBLISHED),
                    distinct=True,
                ),
            )
            .first()
        )
        if profile is None:
            raise NotFound(f"Користувача з id={pk} не знайдено.")
        is_followed = (
            request.user.is_authenticated
            and Follow.objects.filter(follower=request.user, author=profile).exists()
        )
        serializer = PublicUserSerializer(profile, context={"is_followed": is_followed})

        return Response(serializer.data)


class UserRecipesView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses={200: RecipePage})
    def get(self, request, pk):
        user = get_user_or_404(pk)
        recipes = filter_recipes(
            request,
            published_recipes().filter(author=user),
            ignore={"author"},
        )

        return Response(
            paginate(request, sort_recipes(request, recipes), RecipeListSerializer)
        )


class FollowView(APIView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "social"
    permission_classes = [IsAuthenticated]

    @extend_schema(request=None, responses={201: FollowResponse, 200: FollowResponse})
    def post(self, request, pk):
        author = get_user_or_404(pk)
        if author.pk == request.user.pk:
            raise PermissionDenied("Не можна підписатися на себе.")
        _, created = Follow.objects.get_or_create(follower=request.user, author=author)
        if created:
            queue_email("follow", author, {"actor": request.user})

        return Response(
            {"is_followed": True},
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )

    @extend_schema(request=None, responses={204: None})
    def delete(self, request, pk):
        author = get_user_or_404(pk)
        Follow.objects.filter(follower=request.user, author=author).delete()

        return Response(status=status.HTTP_204_NO_CONTENT)


class FollowingListView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: UserPage})
    def get(self, request):
        authors = User.objects.filter(follower_links__follower=request.user).order_by(
            "username"
        )

        return Response(paginate(request, authors, AuthorShortSerializer))
