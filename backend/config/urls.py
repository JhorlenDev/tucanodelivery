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
    if asset not in ("index.html", "app.js", "logo-tucano-dev.png", "product-pastel-queijo.png", "product-suco-goiaba.png"):
        raise Http404()
    file = FRONTEND / asset
    if not file.is_file():
        raise Http404()
    content_types = {"index.html": "text/html; charset=utf-8", "app.js": "text/javascript; charset=utf-8", "logo-tucano-dev.png": "image/png", "product-pastel-queijo.png": "image/png", "product-suco-goiaba.png": "image/png"}
    response = FileResponse(file.open("rb"), content_type=content_types[asset])
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "no-cache"
    return response

urlpatterns = [
    path("pdv/", pos_asset),
    path("pdv/app.js", pos_asset, {"asset": "app.js"}),
    path("pdv/logo-tucano-dev.png", pos_asset, {"asset": "logo-tucano-dev.png"}),
    path("pdv/product-pastel-queijo.png", pos_asset, {"asset": "product-pastel-queijo.png"}),
    path("pdv/product-suco-goiaba.png", pos_asset, {"asset": "product-suco-goiaba.png"}),
    path("atendimento/", pos_asset),
    path("atendimento/app.js", pos_asset, {"asset": "app.js"}),
    path("atendimento/logo-tucano-dev.png", pos_asset, {"asset": "logo-tucano-dev.png"}),
    path("cozinha/", pos_asset),
    path("cozinha/app.js", pos_asset, {"asset": "app.js"}),
    path("cozinha/logo-tucano-dev.png", pos_asset, {"asset": "logo-tucano-dev.png"}),
    path("caixa/", pos_asset),
    path("caixa/app.js", pos_asset, {"asset": "app.js"}),
    path("caixa/logo-tucano-dev.png", pos_asset, {"asset": "logo-tucano-dev.png"}),
    path("gestao/", pos_asset),
    path("gestao/app.js", pos_asset, {"asset": "app.js"}),
    path("gestao/logo-tucano-dev.png", pos_asset, {"asset": "logo-tucano-dev.png"}),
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
