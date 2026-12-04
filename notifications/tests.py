# Tests: queue_email renders and queues letters; send_email_queue sends them,
# a failed send is recorded and retried, then marked failed.
from io import StringIO
from types import SimpleNamespace

import pytest
from django.core import mail
from django.core.management import call_command
from django.db import transaction

from users.models import User

from . import services
from .backends import ReadableConsoleEmailBackend
from .models import EmailMessage
from .services import MAX_ATTEMPTS, queue_email, send_queued_emails


@pytest.fixture
def olena(db):
    return User.objects.create_user(
        username="olena", email="olena@example.com", password="Recept12345!"
    )


@pytest.fixture
def taras(db):
    return User.objects.create_user(
        username="taras", email="taras@example.com", password="Recept12345!"
    )


@pytest.fixture
def borsch():
    # Шаблонам листів потрібна лише назва рецепта
    return SimpleNamespace(title="М'ясний борщ")


@pytest.fixture
def broken_mail(monkeypatch):
    """Підміняє надсилання пошти: поштовий сервер недоступний."""

    def fail(*args, **kwargs):
        raise ConnectionRefusedError("SMTP server is down")

    monkeypatch.setattr(services, "send_mail", fail)


def run_command(*args):
    out = StringIO()
    call_command("send_email_queue", *args, stdout=out)
    return out.getvalue()


# ---------- queue_email ----------


def test_queue_email_puts_letter_in_queue(olena, taras, borsch):
    message = queue_email("like", olena, {"actor": taras, "recipe": borsch})

    assert message.status == EmailMessage.Status.PENDING
    assert message.to_email == "olena@example.com"
    assert message.kind == "like"
    assert message.subject == "Ваш рецепт «М'ясний борщ» сподобався taras"
    assert "Вітаємо, olena!" in message.body
    assert message.attempts == 0
    # Лист лише в черзі, ще нічого не надіслано
    assert mail.outbox == []


@pytest.mark.parametrize(
    ("kind", "expected"),
    [
        ("verify_email", "https://mnyam.test/link"),
        ("password_reset", "https://mnyam.test/link"),
        ("like", "М'ясний борщ"),
        ("comment", "Дуже смачно!"),
        ("new_recipe", "М'ясний борщ"),
        ("follow", "taras"),
    ],
)
def test_every_kind_has_templates(olena, taras, borsch, kind, expected):
    context = {
        "actor": taras,
        "author": taras,
        "recipe": borsch,
        "text": "Дуже смачно!",
        "link": "https://mnyam.test/link",
    }

    message = queue_email(kind, olena, context)

    assert message.subject
    assert "\n" not in message.subject
    assert expected in message.body
    # Апостроф не має перетворитися на HTML-сутність
    assert "&#x27;" not in message.subject + message.body


def test_long_recipe_title_is_truncated_in_subject(olena, taras):
    long_recipe = SimpleNamespace(title="Дуже довга назва рецепта " * 12)

    message = queue_email("like", olena, {"actor": taras, "recipe": long_recipe})

    limit = EmailMessage._meta.get_field("subject").max_length
    assert len(message.subject) <= limit
    assert message.subject.endswith("…")


def test_queue_email_skips_user_without_email(db, taras, borsch):
    nobody = User.objects.create_user(username="nobody", email="", password="x")

    assert queue_email("like", nobody, {"actor": taras, "recipe": borsch}) is None
    assert not EmailMessage.objects.exists()


def test_queue_email_rejects_unknown_kind(olena):
    with pytest.raises(ValueError, match="Невідомий тип листа"):
        queue_email("likee", olena)


# ---------- Надсилання ----------


def test_command_sends_pending_letters(olena, taras, borsch):
    queue_email("like", olena, {"actor": taras, "recipe": borsch})
    queue_email("follow", taras, {"actor": olena})

    output = run_command()

    assert "Надіслано: 2" in output
    assert len(mail.outbox) == 2
    assert mail.outbox[0].to == ["olena@example.com"]
    assert mail.outbox[0].subject == "Ваш рецепт «М'ясний борщ» сподобався taras"
    assert "Вітаємо, olena!" in mail.outbox[0].body
    for message in EmailMessage.objects.all():
        assert message.status == EmailMessage.Status.SENT
        assert message.sent_at is not None
        assert message.attempts == 1


def test_sent_letters_are_not_sent_again(olena, taras):
    queue_email("follow", olena, {"actor": taras})
    run_command()

    output = run_command()

    assert "Надіслано: 0" in output
    assert len(mail.outbox) == 1


def test_command_respects_limit(olena, taras):
    for _ in range(3):
        queue_email("follow", olena, {"actor": taras})

    run_command("--limit", "2")

    assert len(mail.outbox) == 2
    assert EmailMessage.objects.filter(status="pending").count() == 1


def test_failed_send_is_recorded_and_retried(olena, taras, broken_mail):
    message = queue_email("follow", olena, {"actor": taras})

    output = run_command()

    message.refresh_from_db()
    assert "не вдалося: 1" in output
    assert message.status == EmailMessage.Status.PENDING
    assert message.attempts == 1
    assert "SMTP server is down" in message.error
    assert mail.outbox == []


def test_letter_fails_after_max_attempts(olena, taras, broken_mail):
    message = queue_email("follow", olena, {"actor": taras})

    for _ in range(MAX_ATTEMPTS + 2):
        send_queued_emails()

    message.refresh_from_db()
    assert message.status == EmailMessage.Status.FAILED
    # Після MAX_ATTEMPTS спроб лист більше не надсилається
    assert message.attempts == MAX_ATTEMPTS


def test_one_broken_letter_does_not_stop_the_queue(olena, taras, monkeypatch):
    queue_email("follow", olena, {"actor": taras})
    queue_email("follow", taras, {"actor": olena})
    real_send_mail = services.send_mail

    def fail_for_olena(subject, body, from_email, recipients, **kwargs):
        if recipients == ["olena@example.com"]:
            raise ConnectionRefusedError("mailbox unavailable")
        return real_send_mail(subject, body, from_email, recipients, **kwargs)

    monkeypatch.setattr(services, "send_mail", fail_for_olena)

    assert send_queued_emails() == (1, 1)
    assert [letter.to for letter in mail.outbox] == [["taras@example.com"]]


# ---------- Адмінка ----------


def test_admin_retry_returns_failed_letter_to_queue(admin_client, olena, taras):
    message = queue_email("follow", olena, {"actor": taras})
    EmailMessage.objects.filter(id=message.id).update(
        status=EmailMessage.Status.FAILED, attempts=MAX_ATTEMPTS, error="down"
    )

    admin_client.post(
        "/admin/notifications/emailmessage/",
        {"action": "retry_emails", "_selected_action": [message.id]},
    )

    message.refresh_from_db()
    assert message.status == EmailMessage.Status.PENDING
    assert message.attempts == 0
    assert message.error == ""


def test_admin_queue_list_opens(admin_client, olena, taras):
    queue_email("follow", olena, {"actor": taras})

    response = admin_client.get("/admin/notifications/emailmessage/")

    assert response.status_code == 200
    assert "olena@example.com" in response.content.decode()


# ---------- Надсилання одразу після події ----------


def test_letter_is_sent_right_after_commit(
    olena, taras, django_capture_on_commit_callbacks
):
    with django_capture_on_commit_callbacks(execute=True):
        message = queue_email("follow", olena, {"actor": taras})

    message.refresh_from_db()
    assert message.status == EmailMessage.Status.SENT
    assert message.attempts == 1
    assert [letter.to for letter in mail.outbox] == [["olena@example.com"]]


def test_failed_immediate_send_stays_in_queue_for_the_command(
    olena, taras, monkeypatch, django_capture_on_commit_callbacks
):
    def fail(*args, **kwargs):
        raise ConnectionRefusedError("SMTP server is down")

    monkeypatch.setattr(services, "send_mail", fail)
    with django_capture_on_commit_callbacks(execute=True):
        message = queue_email("follow", olena, {"actor": taras})

    message.refresh_from_db()
    assert message.status == EmailMessage.Status.PENDING
    assert message.attempts == 1
    assert "SMTP server is down" in message.error

    monkeypatch.undo()
    assert send_queued_emails() == (1, 0)
    assert len(mail.outbox) == 1


def test_queue_only_mode_does_not_send(
    olena, taras, settings, django_capture_on_commit_callbacks
):
    settings.EMAIL_SEND_IMMEDIATELY = False

    with django_capture_on_commit_callbacks(execute=True):
        message = queue_email("follow", olena, {"actor": taras})

    message.refresh_from_db()
    assert message.status == EmailMessage.Status.PENDING
    assert mail.outbox == []


def test_no_letter_when_the_event_is_rolled_back(
    olena, taras, django_capture_on_commit_callbacks
):
    with django_capture_on_commit_callbacks(execute=True) as callbacks:
        with pytest.raises(RuntimeError):
            with transaction.atomic():
                queue_email("follow", olena, {"actor": taras})
                raise RuntimeError("подія не відбулася")

    assert callbacks == []
    assert mail.outbox == []


@pytest.mark.django_db
def test_registration_sends_verification_letter_at_once(
    api_client, django_capture_on_commit_callbacks
):
    with django_capture_on_commit_callbacks(execute=True):
        response = api_client.post(
            "/api/v1/auth/register/",
            {
                "username": "nova",
                "email": "nova@example.com",
                "password": "Recept12345!",
            },
        )

    assert response.status_code == 201
    assert mail.outbox[0].to == ["nova@example.com"]
    assert "verify-email.html?uid=" in mail.outbox[0].body
    assert EmailMessage.objects.get().status == EmailMessage.Status.SENT


def test_send_email_now_ignores_already_sent_letter(olena, taras):
    message = queue_email("follow", olena, {"actor": taras})
    send_queued_emails()

    services.send_email_now(message.pk)

    assert len(mail.outbox) == 1


# ---------- Читабельний вивід у консоль ----------


def test_console_backend_prints_readable_ukrainian_letter():
    stream = StringIO()
    backend = ReadableConsoleEmailBackend(stream=stream)
    letter = mail.EmailMessage(
        "Підтвердіть пошту для Mnyam",
        "Вітаємо, olena!\nПерейдіть за посиланням.",
        "noreply@mnyam.local",
        ["olena@example.com"],
    )

    assert backend.send_messages([letter]) == 1

    output = stream.getvalue()
    assert "Тема: Підтвердіть пошту для Mnyam" in output
    assert "Кому: olena@example.com" in output
    assert "Вітаємо, olena!" in output
    assert "base64" not in output


def test_readable_console_backend_is_the_default():
    from config.mail import CONSOLE_BACKEND, build_mailers

    assert build_mailers({})["default"]["BACKEND"] == CONSOLE_BACKEND
    assert CONSOLE_BACKEND.endswith("ReadableConsoleEmailBackend")
