from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from config.frontend import urlpatterns as frontend_urlpatterns

urlpatterns = [
    path("api/v1/auth/", include("users.urls")),
    path("api/v1/", include("social.urls")),
    path("api/v1/", include("recipes.urls")),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path(
        "api/docs/",
        SpectacularSwaggerView.as_view(url_name="schema"),
        name="swagger-ui",
    ),
    path("admin/", admin.site.urls),
    *frontend_urlpatterns,
]
