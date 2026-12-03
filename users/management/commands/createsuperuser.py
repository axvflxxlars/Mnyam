# createsuperuser that checks the unique e-mail before saving.
# The stock command only checks the username, so a taken e-mail crashed
# with IntegrityError instead of asking for another address.
from django.contrib.auth.management.commands import createsuperuser
from django.core.management.base import CommandError

from users.models import User


def email_taken(email):
    # Модель зберігає пошту малими літерами, тож порівнюємо без регістру
    return bool(email) and User.objects.filter(email__iexact=email.strip()).exists()


class Command(createsuperuser.Command):
    def get_input_data(self, field, message, default=None):
        value = super().get_input_data(field, message, default)
        if field.name == "email" and email_taken(value):
            self.stderr.write(
                "Error: Користувач з такою поштою вже існує. Вкажіть іншу."
            )
            # None змушує команду запитати пошту ще раз
            return None
        return value

    def handle(self, *args, **options):
        # Неінтерактивний режим: пошту передали прапорцем --email
        if email_taken(options.get("email")):
            raise CommandError("Користувач з такою поштою вже існує. Вкажіть іншу.")
        return super().handle(*args, **options)
