from django.urls import include, path
from django.http import JsonResponse, FileResponse, Http404
from pathlib import Path

def health(request):
    return JsonResponse({"status": "ok"})

from tenants.views import BranchList, BranchDetail

from accounts.views import MeView
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView, TokenBlacklistView

FRONTEND = Path(__file__).resolve().parents[2] / "frontend"

def pos_asset(request, asset="index.html"):
    if asset not in ("index.html", "app.js"):
        raise Http404()
    file = FRONTEND / asset
    if not file.is_file():
        raise Http404()
    response = FileResponse(file.open("rb"), content_type="text/html; charset=utf-8" if asset == "index.html" else "text/javascript; charset=utf-8")
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "no-cache"
    return response

urlpatterns = [
    path("pdv/", pos_asset),
    path("pdv/app.js", pos_asset, {"asset": "app.js"}),
    path("api/v1/service/", include("orders.urls")),
    path("api/v1/catalog/", include("catalog.urls")),
    path('api/v1/auth/token/', TokenObtainPairView.as_view()),
    path('api/v1/auth/refresh/', TokenRefreshView.as_view()),
    path('api/v1/auth/logout/', TokenBlacklistView.as_view()),
    path('api/v1/auth/me/', MeView.as_view()),
    path("api/v1/health/", health),
    path("api/v1/branches/", BranchList.as_view()),
    path("api/v1/branches/<uuid:pk>/", BranchDetail.as_view()),
]
