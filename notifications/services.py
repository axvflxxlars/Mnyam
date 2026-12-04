import logging

from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.template.loader import render_to_string
from django.utils import timezone

from .models import EmailMessage

logger = logging.getLogger(__name__)

# Після стількох невдалих спроб лист отримує статус failed і більше не надсилається
MAX_ATTEMPTS = 3


def queue_email(kind, to_user, context=None):
    """Ставить лист у чергу й одразу після збереження змін намагається його надіслати.

    Якщо надіслати не вдалося (поштовий сервер недоступний), лист лишається
    в черзі, і його дошле команда send_email_queue. З EMAIL_SEND_IMMEDIATELY=False
    листи лише ставляться в чергу.

    kind — тип листа з EmailMessage.Kind, to_user — отримувач (User).
    context — дані для шаблону листа, залежно від kind:

    - verify_email, password_reset: link — посилання з токеном;
    - like: actor — хто вподобав, recipe — рецепт;
    - comment: actor — хто прокоментував, recipe — рецепт, text — текст коментаря;
    - new_recipe: author — автор, recipe — новий рецепт;
    - follow: actor — новий підписник.

    Отримувач потрапляє в шаблон як user автоматично.
    Повертає створений EmailMessage або None, якщо в отримувача немає пошти.
    Невідомий kind — ValueError.

    Приклад:
        queue_email("like", recipe.author, {"actor": request.user, "recipe": recipe})
    """
    if kind not in EmailMessage.Kind.values:
        raise ValueError(f"Невідомий тип листа: {kind}")
    if not to_user.email:
        return None

    data = {**(context or {}), "user": to_user}
    subject = render_to_string(f"notifications/emails/{kind}_subject.txt", data)
    # Тема листа має бути одним рядком, інакше Django не надішле лист
    subject = " ".join(subject.split())
    # Довга назва рецепта в темі не має ламати збереження листа на PostgreSQL
    limit = EmailMessage._meta.get_field("subject").max_length
    if len(subject) > limit:
        subject = subject[: limit - 1].rstrip() + "…"
    body = render_to_string(f"notifications/emails/{kind}_body.txt", data)

    message = EmailMessage.objects.create(
        to_email=to_user.email,
        kind=kind,
        subject=subject,
        body=body,
    )
    if getattr(settings, "EMAIL_SEND_IMMEDIATELY", True):
        # Надсилаємо після успішного збереження: якщо запит відкотиться
        # (наприклад, реєстрація впаде), лист про неї не піде
        transaction.on_commit(lambda: send_email_now(message.pk))
    return message


def send_email_now(message_id):
    """Надсилає один лист з черги, якщо він ще чекає. Ніколи не кидає помилок:
    невдалий лист лишається в черзі для send_email_queue."""
    try:
        message = EmailMessage.objects.filter(
            pk=message_id, status=EmailMessage.Status.PENDING
        ).first()
        if message is not None:
            deliver(message)
    except Exception:
        logger.exception("Не вдалося одразу надіслати лист id=%s", message_id)


def send_queued_emails(limit=100):
    """Надсилає листи зі статусом pending, найстаріші першими.

    Успіх: status = sent і час надсилання. Помилка: attempts + 1 і текст
    помилки в error; після MAX_ATTEMPTS спроб — status = failed.
    Повертає пару (надіслано, не вдалося).
    """
    pending = EmailMessage.objects.filter(status=EmailMessage.Status.PENDING)
    sent = failed = 0
    for message in pending[:limit]:
        if deliver(message):
            sent += 1
        else:
            failed += 1
    return sent, failed


def deliver(message):
    """Одна спроба надіслати лист. Повертає True, якщо надіслано.

    Успіх: status = sent і час надсилання. Помилка: attempts + 1 і текст
    помилки в error; після MAX_ATTEMPTS спроб — status = failed.
    """
    message.attempts += 1
    sent = False
    try:
        send_mail(
            message.subject,
            message.body,
            settings.DEFAULT_FROM_EMAIL,
            [message.to_email],
        )
    # Будь-яка помилка поштового сервера не має зупиняти решту черги чи запит
    except Exception as error:
        message.error = str(error) or error.__class__.__name__
        if message.attempts >= MAX_ATTEMPTS:
            message.status = EmailMessage.Status.FAILED
        logger.warning(
            "Лист id=%s не надіслано (спроба %s): %s",
            message.id,
            message.attempts,
            message.error,
        )
    else:
        message.status = EmailMessage.Status.SENT
        message.sent_at = timezone.now()
        message.error = ""
        sent = True
    message.save(update_fields=["status", "attempts", "error", "sent_at"])
    return sent
