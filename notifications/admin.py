# Admin: e-mail queue is inspected here.
from django.contrib import admin

from .models import EmailMessage


@admin.register(EmailMessage)
class EmailMessageAdmin(admin.ModelAdmin):
    list_display = [
        "id",
        "kind",
        "to_email",
        "subject",
        "status",
        "attempts",
        "created_at",
        "sent_at",
    ]
    list_filter = ["status", "kind"]
    search_fields = ["to_email", "subject"]
    actions = ["retry_emails"]
    # Лист у черзі лише переглядають: його створює код, а не адмін
    readonly_fields = [
        "to_email",
        "kind",
        "subject",
        "body",
        "status",
        "attempts",
        "error",
        "created_at",
        "sent_at",
    ]

    def has_add_permission(self, request):
        return False

    @admin.action(description="Надіслати ще раз")
    def retry_emails(self, request, queryset):
        count = queryset.exclude(status=EmailMessage.Status.SENT).update(
            status=EmailMessage.Status.PENDING, attempts=0, error=""
        )
        self.message_user(request, f"Повернуто в чергу листів: {count}.")
