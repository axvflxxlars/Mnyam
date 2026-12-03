from notifications.services import queue_email

from .models import Follow


def notify_followers(recipe):
    followers = Follow.objects.filter(author=recipe.author).select_related("follower")
    for follow in followers:
        queue_email(
            "new_recipe",
            follow.follower,
            {"author": recipe.author, "recipe": recipe},
        )
