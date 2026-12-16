from django.conf import settings
from django.contrib import admin
from django.urls import URLPattern, URLResolver, include, path, re_path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from shared.interface.notify import NotificationsReadView, NotificationsView
from shared.interface.spa import spa_index
from shared.interface.views import health

api_v1: list[URLPattern | URLResolver] = [
    path("health/", health, name="health"),
    path("notifications/", NotificationsView.as_view(), name="notifications"),
    path("notifications/read/", NotificationsReadView.as_view(), name="notifications-read"),
    path("", include("contexts.identity.interface.urls")),
    path("", include("contexts.exercises.interface.urls")),
    path("", include("contexts.learning.interface.urls")),
    path("", include("contexts.community.interface.urls")),
    path("", include("contexts.projects.interface.urls")),
    path("", include("contexts.admin_content.interface.urls")),
    path("", include("contexts.live.interface.urls")),
    path("schema/", SpectacularAPIView.as_view(), name="schema"),
    path("docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="docs"),
]

urlpatterns = [
    path("api/v1/", include(api_v1)),
    # Admin Django : fermé en production (audit R7), ouvert seulement si DJANGO_ADMIN_ENABLED=1.
    *([path("django-admin/", admin.site.urls)] if settings.DJANGO_ADMIN_ENABLED else []),
    # Toute autre adresse : l'application React (le routeur du navigateur affiche la bonne page)
    re_path(r"^(?!api/|django-admin/|django-static/).*$", spa_index, name="spa"),
]
