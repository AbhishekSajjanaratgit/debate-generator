from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

urlpatterns = [
    path("", include("web.urls")),
    path("api/v1/auth/", include("accounts.urls")),
    path("api/v1/topics/", include("topics.urls")),
    path("api/v1/debates/", include("debates.urls")),
    path("api/v1/", include("fact_checker.urls")),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="docs"),
]

handler404 = "config.exceptions.not_found"
handler500 = "config.exceptions.server_error"