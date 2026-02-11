from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path("admin/", admin.site.urls),

    # Django built-in auth pages: /accounts/login/ /accounts/logout/
    path("accounts/", include("django.contrib.auth.urls")),

    # Your app (namespaced so {% url 'ofac:...' %} works everywhere)
    path("", include(("ofac.urls", "ofac"), namespace="ofac")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
