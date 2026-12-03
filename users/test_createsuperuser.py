# Tests: createsuperuser reports a taken e-mail instead of crashing.
from io import StringIO

import pytest
from django.core.management import CommandError, call_command

from users.management.commands.createsuperuser import Command
from users.models import User


@pytest.fixture
def existing(db):
    return User.objects.create_user(
        username="asd", email="bionical44@gmail.com", password="Recept12345!"
    )


def test_noninteractive_taken_email_is_a_clear_error(existing):
    with pytest.raises(CommandError, match="такою поштою вже існує"):
        call_command(
            "createsuperuser",
            username="admin",
            email="Bionical44@Gmail.com",
            interactive=False,
            stdout=StringIO(),
        )

    assert not User.objects.filter(username="admin").exists()


def test_noninteractive_free_email_creates_superuser(existing):
    call_command(
        "createsuperuser",
        username="admin",
        email="admin@example.com",
        interactive=False,
        stdout=StringIO(),
    )

    assert User.objects.get(username="admin").is_superuser


def test_interactive_prompt_asks_again_for_taken_email(existing, monkeypatch):
    answers = iter(["bionical44@gmail.com", "admin@example.com"])
    monkeypatch.setattr("builtins.input", lambda message: next(answers))
    command = Command(stdout=StringIO(), stderr=StringIO())
    field = User._meta.get_field("email")

    assert command.get_input_data(field, "Email: ") is None
    assert command.get_input_data(field, "Email: ") == "admin@example.com"
    assert "такою поштою вже існує" in command.stderr._out.getvalue()
