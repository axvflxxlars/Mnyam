import os

import pytest
from rest_framework.test import APIClient

# config.settings refuses to load without SECRET_KEY; tests are not a deployment.
os.environ.setdefault("SECRET_KEY", "test-secret-key-for-pytest-at-least-32-bytes")
os.environ.setdefault("MAILER_BACKEND", "django.core.mail.backends.locmem.EmailBackend")


@pytest.fixture(autouse=True)
def clear_throttle_cache():
    from django.core.cache import cache

    cache.clear()


@pytest.fixture
def api_client() -> APIClient:
    return APIClient()


@pytest.fixture
def user(db):
    from users.models import User

    return User.objects.create_user(
        username="olena", email="olena@example.com", password="Recept12345!"
    )


@pytest.fixture
def auth_client(user) -> APIClient:
    client = APIClient()
    tokens = client.post(
        "/api/v1/auth/login/", {"username": user.username, "password": "Recept12345!"}
    ).json()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
    return client
