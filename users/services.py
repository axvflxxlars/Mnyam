from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth.tokens import PasswordResetTokenGenerator
from django.db import DataError
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode

from notifications.services import queue_email

from .models import User


class EmailVerificationTokenGenerator(PasswordResetTokenGenerator):
    key_salt = "users.services.EmailVerificationTokenGenerator"

    def _make_hash_value(self, user: User, timestamp: int) -> str:
        return f"{user.pk}{timestamp}{user.email}{user.email_verified}"


email_verification_token = EmailVerificationTokenGenerator()
password_reset_token = PasswordResetTokenGenerator()


def encode_uid(user: User) -> str:
    return urlsafe_base64_encode(force_bytes(user.pk))


def decode_uid(uid: str) -> int:
    return int(force_str(urlsafe_base64_decode(uid)))


def user_from_uid(uid: str) -> User | None:
    try:
        return User.objects.filter(pk=decode_uid(uid)).first()
    except (TypeError, ValueError, OverflowError, DataError):
        return None


def frontend_link(page: str, user: User, token: str) -> str:
    query = urlencode({"uid": encode_uid(user), "token": token})
    return f"{settings.FRONTEND_URL.rstrip('/')}/{page}?{query}"


def send_verification_email(user: User) -> None:
    token = email_verification_token.make_token(user)
    queue_email(
        "verify_email", user, {"link": frontend_link("verify-email.html", user, token)}
    )


def send_password_reset_email(user: User) -> None:
    token = password_reset_token.make_token(user)
    queue_email(
        "password_reset",
        user,
        {"link": frontend_link("reset-password.html", user, token)},
    )


def revoke_refresh_tokens(user: User) -> None:
    from rest_framework_simplejwt.token_blacklist.models import (
        BlacklistedToken,
        OutstandingToken,
    )

    for token in OutstandingToken.objects.filter(user=user):
        BlacklistedToken.objects.get_or_create(token=token)
