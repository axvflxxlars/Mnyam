# Tests: MAILERS is built from .env variables, and with the SMTP backend a queued
# letter really reaches an SMTP server (a tiny fake server started in the test).
import socketserver
import threading
from email import message_from_bytes
from email.header import decode_header, make_header

import pytest
from django.core import mail
from django.test import override_settings

from config.mail import CONSOLE_BACKEND, SMTP_BACKEND, build_mailers
from notifications.models import EmailMessage
from notifications.services import queue_email, send_queued_emails
from users.models import User

GMAIL_ENV = {
    "MAILER_BACKEND": SMTP_BACKEND,
    "EMAIL_HOST": "smtp.gmail.com",
    "EMAIL_PORT": "587",
    "EMAIL_USE_TLS": "True",
    "EMAIL_HOST_USER": "mnyam.test@gmail.com",
    "EMAIL_HOST_PASSWORD": "app-password",
}


# ---------- Налаштування з .env ----------


def test_console_backend_is_default_and_gets_no_smtp_options():
    assert build_mailers({}) == {"default": {"BACKEND": CONSOLE_BACKEND}}


def test_smtp_options_come_from_env():
    options = build_mailers(GMAIL_ENV)["default"]["OPTIONS"]

    assert options == {
        "host": "smtp.gmail.com",
        "port": 587,
        "username": "mnyam.test@gmail.com",
        "password": "app-password",
        "use_tls": True,
        "use_ssl": False,
        "timeout": 10,
    }


def test_ssl_turns_off_tls_and_uses_port_465():
    options = build_mailers({"MAILER_BACKEND": SMTP_BACKEND, "EMAIL_USE_SSL": "true"})[
        "default"
    ]["OPTIONS"]

    assert options["use_ssl"] is True
    assert options["use_tls"] is False
    assert options["port"] == 465


@pytest.mark.parametrize("value", ["False", "0", "no", "off"])
def test_tls_can_be_switched_off(value):
    env = {"MAILER_BACKEND": SMTP_BACKEND, "EMAIL_USE_TLS": value}

    assert build_mailers(env)["default"]["OPTIONS"]["use_tls"] is False


def test_smtp_backend_accepts_the_options():
    with override_settings(MAILERS=build_mailers(GMAIL_ENV)):
        backend = mail.mailers.default

    assert backend.host == "smtp.gmail.com"
    assert backend.port == 587
    assert backend.use_tls is True
    assert backend.timeout == 10


# ---------- Справжнє надсилання через SMTP ----------


class FakeSMTPHandler(socketserver.StreamRequestHandler):
    """Найпростіший SMTP-сервер: приймає один лист і зберігає його текст."""

    def reply(self, line):
        self.wfile.write(f"{line}\r\n".encode())

    def handle(self):
        self.reply("220 fake smtp ready")
        while line := self.rfile.readline():
            command = line.decode().strip().upper()
            if command.startswith("EHLO"):
                self.reply("250-fake")
                self.reply("250 OK")
            elif command == "DATA":
                self.reply("354 end with <CRLF>.<CRLF>")
                data = b""
                while (chunk := self.rfile.readline()) != b".\r\n":
                    data += chunk
                self.server.messages.append(data)
                self.reply("250 queued")
            elif command == "QUIT":
                self.reply("221 bye")
                return
            else:
                self.reply("250 OK")


@pytest.fixture
def smtp_server():
    server = socketserver.ThreadingTCPServer(("127.0.0.1", 0), FakeSMTPHandler)
    server.messages = []
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield server
    server.shutdown()
    server.server_close()


@pytest.mark.django_db
def test_queued_letter_is_delivered_over_smtp(smtp_server):
    olena = User.objects.create_user(
        username="olena", email="olena@example.com", password="Recept12345!"
    )
    taras = User.objects.create_user(
        username="taras", email="taras@example.com", password="Recept12345!"
    )
    queue_email("follow", olena, {"actor": taras})
    env = {
        "MAILER_BACKEND": SMTP_BACKEND,
        "EMAIL_HOST": "127.0.0.1",
        "EMAIL_PORT": str(smtp_server.server_address[1]),
        "EMAIL_USE_TLS": "False",
    }

    with override_settings(MAILERS=build_mailers(env)):
        assert send_queued_emails() == (1, 0)

    assert len(smtp_server.messages) == 1
    letter = message_from_bytes(smtp_server.messages[0])
    assert letter["To"] == "olena@example.com"
    subject = str(make_header(decode_header(letter["Subject"])))
    assert subject == "taras тепер стежить за вашими рецептами"
    assert EmailMessage.objects.get().status == EmailMessage.Status.SENT


@pytest.mark.django_db
def test_unreachable_smtp_server_keeps_letter_in_queue(smtp_server):
    user = User.objects.create_user(
        username="olena", email="olena@example.com", password="Recept12345!"
    )
    queue_email("verify_email", user, {"link": "http://127.0.0.1:8000/x"})
    port = smtp_server.server_address[1]
    smtp_server.shutdown()
    smtp_server.server_close()
    env = {
        "MAILER_BACKEND": SMTP_BACKEND,
        "EMAIL_HOST": "127.0.0.1",
        "EMAIL_PORT": str(port),
        "EMAIL_USE_TLS": "False",
        "EMAIL_TIMEOUT": "2",
    }

    with override_settings(MAILERS=build_mailers(env)):
        assert send_queued_emails() == (0, 1)

    letter = EmailMessage.objects.get()
    assert letter.status == EmailMessage.Status.PENDING
    assert letter.attempts == 1
    assert letter.error


def test_short_backend_names_are_expanded():
    smtp = build_mailers({"MAILER_BACKEND": "smtp"})["default"]
    console = build_mailers({"MAILER_BACKEND": "console"})["default"]

    assert smtp["BACKEND"] == SMTP_BACKEND
    assert "OPTIONS" in smtp
    assert console["BACKEND"] == CONSOLE_BACKEND


def test_default_backend_is_readable_console():
    assert build_mailers({})["default"]["BACKEND"] == CONSOLE_BACKEND
