from django.conf import settings
from django.db import models
from django.db.models import F, Q


class Comment(models.Model):
    recipe = models.ForeignKey(
        "recipes.Recipe",
        on_delete=models.CASCADE,
        related_name="comments",
        verbose_name="рецепт",
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="comments",
        verbose_name="автор",
    )
    text = models.TextField(verbose_name="текст")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="створено")

    class Meta:
        verbose_name = "коментар"
        verbose_name_plural = "коментарі"
        ordering = ["created_at", "id"]

    def __str__(self):
        return f"{self.author} — {self.recipe}"


class Like(models.Model):
    recipe = models.ForeignKey(
        "recipes.Recipe",
        on_delete=models.CASCADE,
        related_name="likes",
        verbose_name="рецепт",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="likes",
        verbose_name="користувач",
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="створено")

    class Meta:
        verbose_name = "лайк"
        verbose_name_plural = "лайки"
        constraints = [
            models.UniqueConstraint(
                fields=["recipe", "user"],
                name="unique_recipe_like",
            )
        ]

    def __str__(self):
        return f"{self.user} вподобав {self.recipe}"


class Favorite(models.Model):
    recipe = models.ForeignKey(
        "recipes.Recipe",
        on_delete=models.CASCADE,
        related_name="favorites",
        verbose_name="рецепт",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="favorites",
        verbose_name="користувач",
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="додано")

    class Meta:
        verbose_name = "рецепт в обраному"
        verbose_name_plural = "обране"
        constraints = [
            models.UniqueConstraint(
                fields=["recipe", "user"],
                name="unique_recipe_favorite",
            )
        ]

    def __str__(self):
        return f"{self.user} зберіг {self.recipe}"


class Follow(models.Model):
    follower = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="following_links",
        verbose_name="підписник",
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="follower_links",
        verbose_name="автор",
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="створено")

    class Meta:
        verbose_name = "підписка"
        verbose_name_plural = "підписки"
        constraints = [
            models.UniqueConstraint(
                fields=["follower", "author"],
                name="unique_follow",
            ),
            models.CheckConstraint(
                condition=~Q(follower=F("author")),
                name="follow_not_self",
            ),
        ]

    def __str__(self):
        return f"{self.follower} стежить за {self.author}"
