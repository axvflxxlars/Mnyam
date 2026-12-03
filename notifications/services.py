from django.template.loader import render_to_string

from .models import EmailMessage


def queue_email(kind, to_user, context=None):
    """Ставить лист у чергу. Надсилає його команда send_email_queue.

    kind — тип листа з EmailMessage.Kind, to_user — отримувач (User).
    context — дані для шаблону листа, залежно від kind:

    - verify_email, password_reset: link — посилання з токеном;
    - like: actor — хто вподобав, recipe — рецепт;
    - comment: actor — хто прокоментував, recipe — рецепт, text — текст коментаря;
    - new_recipe: author — автор, recipe — новий рецепт.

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
    body = render_to_string(f"notifications/emails/{kind}_body.txt", data)

    return EmailMessage.objects.create(
        to_email=to_user.email,
        kind=kind,
        subject=subject,
        body=body,
    )
