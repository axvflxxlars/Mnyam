import re
from urllib.parse import parse_qs, urlparse

import pytest
from django.core import mail
from django.utils.http import urlsafe_base64_encode

from notifications.models import EmailMessage
from notifications.services import send_queued_emails
from users.models import User

REGISTER_URL = "/api/v1/auth/register/"
LOGIN_URL = "/api/v1/auth/login/"
REFRESH_URL = "/api/v1/auth/refresh/"
ME_URL = "/api/v1/auth/me/"
VERIFY_URL = "/api/v1/auth/verify-email/"
RESET_URL = "/api/v1/auth/password-reset/"
RESET_CONFIRM_URL = "/api/v1/auth/password-reset/confirm/"

PASSWORD = "Recept12345!"


def register(api_client, **overrides):
    payload = {"username": "olena", "email": "olena@example.com", "password": PASSWORD}
    payload.update(overrides)
    return api_client.post(REGISTER_URL, payload)


def deliver_letters():
    sent, failed = send_queued_emails()
    assert failed == 0
    assert sent > 0


def last_link_params():
    link = re.search(r"https?://\S+", mail.outbox[-1].body).group()
    query = parse_qs(urlparse(link).query)
    return query["uid"][0], query["token"][0]


@pytest.mark.django_db
def test_register_creates_user_and_returns_profile(api_client):
    response = register(api_client)
    assert response.status_code == 201
    assert response.json() == {
        "id": response.json()["id"],
        "username": "olena",
        "email": "olena@example.com",
        "email_verified": False,
        "is_staff": False,
    }
    user = User.objects.get(username="olena")
    assert user.check_password(PASSWORD)
    letter = EmailMessage.objects.get(kind=EmailMessage.Kind.VERIFY_EMAIL)
    assert letter.to_email == user.email
    assert letter.status == EmailMessage.Status.PENDING
    deliver_letters()
    assert mail.outbox[0].to == [user.email]


@pytest.mark.django_db
def test_register_rejects_weak_password(api_client):
    response = register(api_client, password="123")

    assert response.status_code == 400
    assert "error" in response.json()
    assert "password" in response.json()["details"]


@pytest.mark.django_db
def test_register_rejects_taken_username(api_client, user):
    response = register(api_client, email="other@example.com")

    assert response.status_code == 400
    assert "username" in response.json()["details"]


@pytest.mark.django_db
def test_register_rejects_taken_email(api_client, user):
    response = register(api_client, username="another")

    assert response.status_code == 400
    assert "email" in response.json()["details"]


@pytest.mark.django_db
def test_login_returns_token_pair(api_client, user):
    response = api_client.post(
        LOGIN_URL, {"username": user.username, "password": PASSWORD}
    )

    assert response.status_code == 200
    assert set(response.json()) == {"access", "refresh"}


@pytest.mark.django_db
def test_login_with_wrong_password_returns_401(api_client, user):
    response = api_client.post(
        LOGIN_URL, {"username": user.username, "password": "nope"}
    )

    assert response.status_code == 401
    assert "error" in response.json()


@pytest.mark.django_db
def test_refresh_returns_new_access_token(api_client, user):
    refresh = api_client.post(
        LOGIN_URL, {"username": user.username, "password": PASSWORD}
    ).json()["refresh"]

    response = api_client.post(REFRESH_URL, {"refresh": refresh})

    assert response.status_code == 200
    assert "access" in response.json()


@pytest.mark.django_db
def test_refresh_with_broken_token_returns_401(api_client):
    response = api_client.post(REFRESH_URL, {"refresh": "broken"})

    assert response.status_code == 401


@pytest.mark.django_db
def test_me_requires_token(api_client):
    response = api_client.get(ME_URL)

    assert response.status_code == 401
    assert "error" in response.json()


@pytest.mark.django_db
def test_me_returns_authenticated_user(auth_client, user):
    response = auth_client.get(ME_URL)

    assert response.status_code == 200
    assert response.json()["username"] == user.username
    assert response.json()["email"] == user.email


@pytest.mark.django_db
def test_me_patch_changes_username(auth_client, user):
    response = auth_client.patch(ME_URL, {"username": "olena-new"}, format="json")

    assert response.status_code == 200
    user.refresh_from_db()
    assert user.username == "olena-new"


@pytest.mark.django_db
def test_me_patch_rejects_taken_email(auth_client, user):
    User.objects.create_user(
        username="petro", email="petro@example.com", password=PASSWORD
    )

    response = auth_client.patch(ME_URL, {"email": "petro@example.com"}, format="json")

    assert response.status_code == 400
    assert "email" in response.json()["details"]


@pytest.mark.django_db
def test_verify_email_marks_user_verified_once(api_client):
    register(api_client)
    deliver_letters()
    uid, token = last_link_params()

    first = api_client.post(VERIFY_URL, {"uid": uid, "token": token})
    second = api_client.post(VERIFY_URL, {"uid": uid, "token": token})

    assert first.status_code == 204
    assert second.status_code == 400
    assert User.objects.get(username="olena").email_verified is True


@pytest.mark.django_db
def test_verify_email_with_bad_token_returns_400(api_client, user):
    response = api_client.post(VERIFY_URL, {"uid": "MQ", "token": "broken"})

    assert response.status_code == 400
    assert "error" in response.json()


@pytest.mark.django_db
def test_password_reset_for_unknown_email_returns_204_without_mail(api_client):
    response = api_client.post(RESET_URL, {"email": "nobody@example.com"})

    assert response.status_code == 204
    assert EmailMessage.objects.count() == 0


@pytest.mark.django_db
def test_password_reset_sends_link_and_confirm_changes_password(api_client, user):
    assert api_client.post(RESET_URL, {"email": user.email}).status_code == 204
    deliver_letters()
    uid, token = last_link_params()

    confirm = api_client.post(
        RESET_CONFIRM_URL,
        {"uid": uid, "token": token, "new_password": "Nova12345!"},
        format="json",
    )

    assert confirm.status_code == 204
    user.refresh_from_db()
    assert user.check_password("Nova12345!")
    assert (
        api_client.post(
            LOGIN_URL, {"username": user.username, "password": "Nova12345!"}
        ).status_code
        == 200
    )
    assert (
        api_client.post(
            LOGIN_URL, {"username": user.username, "password": PASSWORD}
        ).status_code
        == 401
    )


@pytest.mark.django_db
def test_password_reset_confirm_rejects_reused_token(api_client, user):
    api_client.post(RESET_URL, {"email": user.email})
    deliver_letters()
    uid, token = last_link_params()
    payload = {"uid": uid, "token": token, "new_password": "Nova12345!"}

    assert api_client.post(RESET_CONFIRM_URL, payload, format="json").status_code == 204
    assert api_client.post(RESET_CONFIRM_URL, payload, format="json").status_code == 400


@pytest.mark.django_db
def test_password_reset_confirm_rejects_password_similar_to_username(api_client, user):
    api_client.post(RESET_URL, {"email": user.email})
    deliver_letters()
    uid, token = last_link_params()
    payload = {
        "uid": uid,
        "token": token,
        "new_password": "olena1234",
    }

    response = api_client.post(RESET_CONFIRM_URL, payload, format="json")

    assert response.status_code == 400
    assert "new_password" in response.json()["details"]
    user.refresh_from_db()
    assert user.check_password(PASSWORD)


@pytest.mark.django_db
def test_register_rejects_password_similar_to_username(api_client):
    response = register(api_client, username="olena", password="olena1234")

    assert response.status_code == 400
    assert "password" in response.json()["details"]
    assert not User.objects.exists()


@pytest.mark.django_db
def test_register_stores_email_lowercased_and_rejects_case_duplicate(api_client):
    first = register(api_client, email="olena@example.com")
    second = register(api_client, username="olena2", email="OLENA@Example.COM")

    assert first.status_code == 201
    assert User.objects.get(username="olena").email == "olena@example.com"
    assert second.status_code == 400
    assert "email" in second.json()["details"]


@pytest.mark.django_db
def test_invalid_bearer_does_not_break_guest_endpoints(api_client):
    api_client.credentials(HTTP_AUTHORIZATION="Bearer expired-or-broken")

    response = api_client.post(RESET_URL, {"email": "nobody@example.com"})

    assert response.status_code == 204


@pytest.mark.django_db
def test_me_with_broken_bearer_returns_clean_error(api_client):
    api_client.credentials(HTTP_AUTHORIZATION="Bearer broken")

    response = api_client.get(ME_URL)

    assert response.status_code == 401
    assert "ErrorDetail" not in response.json()["error"]


@pytest.mark.django_db
def test_refresh_with_broken_token_returns_clean_error(api_client):
    response = api_client.post(REFRESH_URL, {"refresh": "broken"})

    assert response.status_code == 401
    assert "ErrorDetail" not in response.json()["error"]


@pytest.mark.django_db
def test_refresh_for_deleted_user_returns_401(api_client, user):
    refresh = api_client.post(
        LOGIN_URL, {"username": user.username, "password": PASSWORD}
    ).json()["refresh"]
    user.delete()

    response = api_client.post(REFRESH_URL, {"refresh": refresh})

    assert response.status_code == 401


@pytest.mark.django_db
def test_password_reset_finds_user_by_case_insensitive_email(api_client, user):
    response = api_client.post(RESET_URL, {"email": "Olena@Example.com"})

    assert response.status_code == 204
    assert (
        EmailMessage.objects.filter(kind=EmailMessage.Kind.PASSWORD_RESET).count() == 1
    )


@pytest.mark.django_db
def test_password_reset_skips_blocked_user(api_client, user):
    user.is_active = False
    user.save(update_fields=["is_active"])

    assert api_client.post(RESET_URL, {"email": user.email}).status_code == 204
    assert EmailMessage.objects.count() == 0


@pytest.mark.django_db
def test_me_patch_rejects_case_duplicate_email(auth_client, user):
    User.objects.create_user(
        username="petro", email="petro@example.com", password=PASSWORD
    )

    response = auth_client.patch(ME_URL, {"email": "PETRO@Example.com"}, format="json")

    assert response.status_code == 400
    assert "email" in response.json()["details"]


@pytest.mark.django_db
def test_me_patch_email_resets_verification_and_sends_new_letter(auth_client, user):
    user.email_verified = True
    user.save(update_fields=["email_verified"])
    EmailMessage.objects.all().delete()

    response = auth_client.patch(ME_URL, {"email": "new@example.com"}, format="json")

    assert response.status_code == 200
    assert response.json()["email_verified"] is False
    letter = EmailMessage.objects.get(kind=EmailMessage.Kind.VERIFY_EMAIL)
    assert letter.to_email == "new@example.com"


@pytest.mark.django_db
def test_verify_email_with_oversized_uid_returns_400(api_client, user):
    uid = urlsafe_base64_encode(b"9" * 50)

    response = api_client.post(VERIFY_URL, {"uid": uid, "token": "broken"})

    assert response.status_code == 400


@pytest.mark.django_db
def test_password_reset_revokes_existing_refresh_tokens(api_client, user):
    refresh = api_client.post(
        LOGIN_URL, {"username": user.username, "password": PASSWORD}
    ).json()["refresh"]
    api_client.post(RESET_URL, {"email": user.email})
    deliver_letters()
    uid, token = last_link_params()
    payload = {
        "uid": uid,
        "token": token,
        "new_password": "Nova12345!",
    }

    assert api_client.post(RESET_CONFIRM_URL, payload, format="json").status_code == 204
    assert api_client.post(REFRESH_URL, {"refresh": refresh}).status_code == 401


@pytest.mark.django_db
def test_me_patch_username_keeps_verified_uppercase_email(auth_client, user):
    User.objects.filter(pk=user.pk).update(
        email="Olena@Example.COM", email_verified=True
    )
    EmailMessage.objects.all().delete()

    response = auth_client.patch(ME_URL, {"username": "olena-new"}, format="json")

    assert response.status_code == 200
    user.refresh_from_db()
    assert user.email_verified is True
    assert EmailMessage.objects.count() == 0


def test_error_envelope_keeps_details_for_a_detail_field():
    from rest_framework.exceptions import ValidationError

    from config.exceptions import exception_handler_with_envelope

    response = exception_handler_with_envelope(
        ValidationError({"detail": ["Занадто довго."], "title": ["Порожньо."]}), {}
    )

    payload = response.data
    assert payload["error"] == "Некоректні дані. Перевірте поля запиту."
    assert payload["details"]["detail"] == ["Занадто довго."]
    assert payload["details"]["title"] == ["Порожньо."]


def test_login_is_throttled(api_client, user):
    for _ in range(10):
        response = api_client.post(
            LOGIN_URL, {"username": "olena", "password": "wrong"}
        )
        assert response.status_code == 401

    response = api_client.post(LOGIN_URL, {"username": "olena", "password": "wrong"})

    assert response.status_code == 429
