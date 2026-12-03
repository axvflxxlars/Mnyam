from django.conf import settings
from django.contrib.auth.tokens import PasswordResetTokenGenerator
from django.core.mail import send_mail
from django.db import DataError
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode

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


def send_verification_email(user: User) -> None:
    send_mail(
        "Підтвердіть email на Mnyam",
        f"Код підтвердження: uid={encode_uid(user)} token={email_verification_token.make_token(user)}",
        settings.DEFAULT_FROM_EMAIL,
        [user.email],
    )


def send_password_reset_email(user: User) -> None:
    send_mail(
        "Скидання пароля на Mnyam",
        f"Код скидання: uid={encode_uid(user)} token={password_reset_token.make_token(user)}",
        settings.DEFAULT_FROM_EMAIL,
        [user.email],
    )


def revoke_refresh_tokens(user: User) -> None:
    from rest_framework_simplejwt.token_blacklist.models import (
        BlacklistedToken,
        OutstandingToken,
    )

    for token in OutstandingToken.objects.filter(user=user):
        BlacklistedToken.objects.get_or_create(token=token)
