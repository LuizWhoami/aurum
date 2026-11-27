import os
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

admin_url = os.environ.get("DJANGO_ADMIN_URL", "aurum-control-panel/")

urlpatterns = [
    path(admin_url, admin.site.urls),
    path("", include("apps.core.urls")),
    path("conta/", include("apps.accounts.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

handler400 = "apps.core.views.error_400"
handler403 = "apps.core.views.error_403"
handler404 = "apps.core.views.error_404"
handler500 = "apps.core.views.error_500"
