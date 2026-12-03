# Serves the static frontend from the frontend/ folder at the site root, so one
# `runserver` gives both the pages and the API on the same address.
from django.conf import settings
from django.urls import re_path
from django.views.static import serve


def frontend_page(request, path=""):
    return serve(request, path or "index.html", document_root=settings.FRONTEND_DIR)


# Лише файли сторінок (recipe.html, api.js, style.css) і корінь сайту.
# Адреси без розширення, як /api/v1/recipes, сюди не потрапляють, тож
# Django і далі перенаправляє їх на версію зі слешем.
urlpatterns = [
    re_path(r"^(?P<path>[\w-]+\.(?:html|js|css))$", frontend_page),
    re_path(r"^$", frontend_page),
]
