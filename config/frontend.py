# Serves the static frontend from the frontend/ folder at the site root, so one
# `runserver` gives both the pages and the API on the same address.
from django.conf import settings
from django.urls import re_path
from django.views.decorators.http import require_safe
from django.views.static import serve


@require_safe
def frontend_page(request, path=""):
    response = serve(request, path or "index.html", document_root=settings.FRONTEND_DIR)
    # Браузер щоразу перевіряє, чи файл не змінився: після оновлення фронтенду
    # ніхто не залишиться зі старим api.js. Якщо файл той самий, сервер
    # відповідає коротким 304 за Last-Modified
    response["Cache-Control"] = "no-cache"
    return response


# Лише файли з кореня frontend/ (recipe.html, api.js, style.css) і корінь сайту.
# Шлях з / чи .. не збігається з шаблоном, тож вийти з папки неможливо.
# Адреси без розширення, як /api/v1/recipes, сюди не потрапляють, тож
# Django і далі перенаправляє їх на версію зі слешем.
urlpatterns = [
    re_path(r"^(?P<path>[\w-]+\.(?:html|js|css))$", frontend_page),
    re_path(r"^$", frontend_page),
]
