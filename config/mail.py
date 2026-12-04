# Builds the MAILERS setting from environment variables (.env).
# The console backend needs no options; the SMTP backend gets the server
# address, login and encryption from EMAIL_* variables.

# Друкує листи в термінал звичайним текстом (стандартний console-бекенд
# показує українські листи закодованими в base64)
CONSOLE_BACKEND = "notifications.backends.ReadableConsoleEmailBackend"
SMTP_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
# Короткі назви MAILER_BACKEND: README пропонує їх для швидкого налаштування
ALIASES = {"console": CONSOLE_BACKEND, "smtp": SMTP_BACKEND}


def env_flag(environ, name, default):
    value = environ.get(name)
    if value is None or value == "":
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def env_int(environ, name, default):
    value = environ.get(name)
    return int(value) if value else default


def smtp_options(environ):
    """Параметри SMTP-бекенду Django з EMAIL_* змінних."""
    use_ssl = env_flag(environ, "EMAIL_USE_SSL", False)
    return {
        "host": environ.get("EMAIL_HOST") or "localhost",
        # 587 — звичайний порт з TLS (Gmail, Outlook), 465 — порт з SSL
        "port": env_int(environ, "EMAIL_PORT", 465 if use_ssl else 587),
        "username": environ.get("EMAIL_HOST_USER", ""),
        "password": environ.get("EMAIL_HOST_PASSWORD", ""),
        # TLS і SSL разом Django не дозволяє, тож SSL вимикає TLS
        "use_tls": False if use_ssl else env_flag(environ, "EMAIL_USE_TLS", True),
        "use_ssl": use_ssl,
        # Без тайм-ауту send_email_queue може зависнути на недоступному сервері
        "timeout": env_int(environ, "EMAIL_TIMEOUT", 10),
    }


def build_mailers(environ):
    """Значення MAILERS для settings.py."""
    backend = environ.get("MAILER_BACKEND") or CONSOLE_BACKEND
    backend = ALIASES.get(backend, backend)
    config = {"BACKEND": backend}
    # Інші бекенди (console, locmem, filebased) не приймають параметрів SMTP
    if backend == SMTP_BACKEND:
        config["OPTIONS"] = smtp_options(environ)
    return {"default": config}
