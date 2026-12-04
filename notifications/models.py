# E-mail outbox table; the worker is send_email_queue, no Celery.
from django.db import models


class EmailMessage(models.Model):
    """Лист у черзі: спершу записується в базу, потім його надсилає команда."""

    class Kind(models.TextChoices):
        VERIFY_EMAIL = "verify_email", "Підтвердження пошти"
        PASSWORD_RESET = "password_reset", "Скидання пароля"
        LIKE = "like", "Новий лайк"
        COMMENT = "comment", "Новий коментар"
        FOLLOW = "follow", "Новий підписник"
        NEW_RECIPE = "new_recipe", "Новий рецепт автора"

    class Status(models.TextChoices):
        PENDING = "pending", "Чекає"
        SENT = "sent", "Надіслано"
        FAILED = "failed", "Помилка"

    to_email = models.EmailField(verbose_name="кому")
    kind = models.CharField(max_length=20, choices=Kind.choices, verbose_name="тип")
    subject = models.CharField(max_length=200, verbose_name="тема")
    body = models.TextField(verbose_name="текст")
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.PENDING,
        verbose_name="статус",
    )
    # Скільки разів команда пробувала надіслати лист
    attempts = models.PositiveSmallIntegerField(default=0, verbose_name="спроби")
    # Текст останньої помилки надсилання
    error = models.TextField(blank=True, verbose_name="помилка")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="створено")
    sent_at = models.DateTimeField(null=True, blank=True, verbose_name="надіслано")

    class Meta:
        verbose_name = "лист"
        verbose_name_plural = "листи"
        ordering = ["created_at"]
        indexes = [models.Index(fields=["status", "created_at"])]

    def __str__(self):
        return f"{self.kind} → {self.to_email}"
