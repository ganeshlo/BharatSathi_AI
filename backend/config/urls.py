from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", lambda request: JsonResponse({"status": "ok", "service": "bharatsathi-api"})),
    path("api/auth/", include("users.urls")), path("api/users/", include("users.profile_urls")),
    path("api/schemes/", include("schemes.urls")), path("api/", include("knowledge.urls")),
    path("api/", include("chat.urls")), path("api/eligibility/", include("eligibility.urls")),
    path("api/feedback/", include("feedback.urls")),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

