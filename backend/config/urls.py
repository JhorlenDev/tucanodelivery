from django.urls import include, path
from django.http import JsonResponse, FileResponse, Http404
from pathlib import Path
from django.conf import settings
from django.conf.urls.static import static

def health(request):
    return JsonResponse({"status": "ok"})

from tenants.views import BranchList, BranchDetail, TeamMembers, TeamMemberDetail, TeamMemberPassword

from accounts.views import LoginView, MeView
from rest_framework_simplejwt.views import TokenRefreshView, TokenBlacklistView

FRONTEND = Path(__file__).resolve().parents[2] / "frontend"

def pos_asset(request, asset="index.html", **kwargs):
    if kwargs.get("station") and not asset.startswith(("styles/", "modules/")):
        asset = "styles/" + asset
    if asset not in ("index.html", "app.js", "styles.css", "styles/legacy.css", "styles/base.css", "styles/atendimento.css", "styles/cozinha.css", "styles/caixa.css", "styles/gestao.css", "modules/ui.js", "modules/category-icons.js", "modules/domain.js", "modules/stations.js", "modules/feedback.js", "modules/printing.js", "modules/runtime.js", "modules/station-runtime.js", "modules/order-ticket.js", "modules/mobile-menu.js", "modules/pull-to-refresh.js", "modules/operations/cash.js", "modules/operations/admin.js", "modules/operations/orders.js", "modules/operations/kitchen.js", "modules/operations/payments.js", "modules/operations/product-options.js", "modules/operations/team.js", "modules/operations/report.js", "modules/operations/named-list.js", "modules/api.js", "modules/auth.js", "modules/dom.js", "modules/station-helpers.js", "logo-tucano-dev.png", "logo-tucano-delivery.png", "tucano-icone.png", "tucano-icone-escuro.png", "product-pastel-queijo.png", "product-suco-goiaba.png"):
        raise Http404()
    file = FRONTEND / asset
    if not file.is_file():
        raise Http404()
    content_types = {"index.html": "text/html; charset=utf-8", "app.js": "text/javascript; charset=utf-8", "styles.css": "text/css; charset=utf-8", "styles/legacy.css": "text/css; charset=utf-8", "styles/base.css": "text/css; charset=utf-8", "styles/atendimento.css": "text/css; charset=utf-8", "styles/cozinha.css": "text/css; charset=utf-8", "styles/caixa.css": "text/css; charset=utf-8", "styles/gestao.css": "text/css; charset=utf-8", "modules/ui.js": "text/javascript; charset=utf-8", "modules/category-icons.js": "text/javascript; charset=utf-8", "modules/domain.js": "text/javascript; charset=utf-8", "modules/stations.js": "text/javascript; charset=utf-8", "modules/feedback.js": "text/javascript; charset=utf-8", "modules/printing.js": "text/javascript; charset=utf-8", "modules/runtime.js": "text/javascript; charset=utf-8", "modules/station-runtime.js": "text/javascript; charset=utf-8", "modules/order-ticket.js": "text/javascript; charset=utf-8", "modules/mobile-menu.js": "text/javascript; charset=utf-8", "modules/pull-to-refresh.js": "text/javascript; charset=utf-8", "modules/operations/cash.js": "text/javascript; charset=utf-8", "modules/operations/admin.js": "text/javascript; charset=utf-8", "modules/operations/orders.js": "text/javascript; charset=utf-8", "modules/operations/kitchen.js": "text/javascript; charset=utf-8", "modules/operations/payments.js": "text/javascript; charset=utf-8", "modules/operations/product-options.js": "text/javascript; charset=utf-8", "modules/operations/team.js": "text/javascript; charset=utf-8", "modules/operations/report.js": "text/javascript; charset=utf-8", "modules/operations/named-list.js": "text/javascript; charset=utf-8", "modules/api.js": "text/javascript; charset=utf-8", "modules/auth.js": "text/javascript; charset=utf-8", "modules/dom.js": "text/javascript; charset=utf-8", "modules/station-helpers.js": "text/javascript; charset=utf-8", "logo-tucano-dev.png": "image/png", "logo-tucano-delivery.png": "image/png", "tucano-icone.png": "image/png", "tucano-icone-escuro.png": "image/png", "product-pastel-queijo.png": "image/png", "product-suco-goiaba.png": "image/png"}
    response = FileResponse(file.open("rb"), content_type=content_types[asset])
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "no-cache"
    return response

def pos_module_asset(request, asset, **kwargs):
    return pos_asset(request, f"modules/{asset}")

urlpatterns = [
    path("<str:station>/modules/<path:asset>", pos_module_asset),
    path("<str:station>/styles/<path:asset>", pos_asset),
    path("pdv/", pos_asset),
    path("pdv/app.js", pos_asset, {"asset": "app.js"}),
    path("pdv/modules/ui.js", pos_asset, {"asset": "modules/ui.js"}),
    path("pdv/modules/domain.js", pos_asset, {"asset": "modules/domain.js"}),
    path("pdv/modules/stations.js", pos_asset, {"asset": "modules/stations.js"}),
    path("pdv/styles.css", pos_asset, {"asset": "styles.css"}),
    path("pdv/logo-tucano-dev.png", pos_asset, {"asset": "logo-tucano-dev.png"}),
    path("pdv/logo-tucano-delivery.png", pos_asset, {"asset": "logo-tucano-delivery.png"}),
    path("pdv/tucano-icone.png", pos_asset, {"asset": "tucano-icone.png"}),
    path("pdv/tucano-icone-escuro.png", pos_asset, {"asset": "tucano-icone-escuro.png"}),
    path("pdv/product-pastel-queijo.png", pos_asset, {"asset": "product-pastel-queijo.png"}),
    path("pdv/product-suco-goiaba.png", pos_asset, {"asset": "product-suco-goiaba.png"}),
    path("atendimento/", pos_asset),
    path("atendimento/app.js", pos_asset, {"asset": "app.js"}),
    path("atendimento/modules/ui.js", pos_asset, {"asset": "modules/ui.js"}),
    path("atendimento/modules/domain.js", pos_asset, {"asset": "modules/domain.js"}),
    path("atendimento/modules/stations.js", pos_asset, {"asset": "modules/stations.js"}),
    path("atendimento/styles.css", pos_asset, {"asset": "styles.css"}),
    path("atendimento/logo-tucano-dev.png", pos_asset, {"asset": "logo-tucano-dev.png"}),
    path("cozinha/", pos_asset),
    path("cozinha/app.js", pos_asset, {"asset": "app.js"}),
    path("cozinha/modules/ui.js", pos_asset, {"asset": "modules/ui.js"}),
    path("cozinha/modules/domain.js", pos_asset, {"asset": "modules/domain.js"}),
    path("cozinha/modules/stations.js", pos_asset, {"asset": "modules/stations.js"}),
    path("cozinha/styles.css", pos_asset, {"asset": "styles.css"}),
    path("cozinha/logo-tucano-dev.png", pos_asset, {"asset": "logo-tucano-dev.png"}),
    path("caixa/", pos_asset),
    path("caixa/app.js", pos_asset, {"asset": "app.js"}),
    path("caixa/modules/ui.js", pos_asset, {"asset": "modules/ui.js"}),
    path("caixa/modules/domain.js", pos_asset, {"asset": "modules/domain.js"}),
    path("caixa/modules/stations.js", pos_asset, {"asset": "modules/stations.js"}),
    path("caixa/styles.css", pos_asset, {"asset": "styles.css"}),
    path("caixa/logo-tucano-dev.png", pos_asset, {"asset": "logo-tucano-dev.png"}),
    path("gestao/", pos_asset),
    path("gestao/app.js", pos_asset, {"asset": "app.js"}),
    path("gestao/modules/ui.js", pos_asset, {"asset": "modules/ui.js"}),
    path("gestao/modules/domain.js", pos_asset, {"asset": "modules/domain.js"}),
    path("gestao/modules/stations.js", pos_asset, {"asset": "modules/stations.js"}),
    path("gestao/styles.css", pos_asset, {"asset": "styles.css"}),
    path("gestao/logo-tucano-dev.png", pos_asset, {"asset": "logo-tucano-dev.png"}),
    path("api/v1/service/", include("orders.urls")),
    path("api/v1/catalog/", include("catalog.urls")),
    path('api/v1/auth/token/', LoginView.as_view()),
    path('api/v1/auth/refresh/', TokenRefreshView.as_view()),
    path('api/v1/auth/logout/', TokenBlacklistView.as_view()),
    path('api/v1/auth/me/', MeView.as_view()),
    path("api/v1/health/", health),
    path("api/v1/branches/", BranchList.as_view()),
    path("api/v1/branches/<uuid:pk>/", BranchDetail.as_view()),
    path("api/v1/branches/<uuid:branch_id>/team/", TeamMembers.as_view()),
    path("api/v1/branches/<uuid:branch_id>/team/<int:pk>/", TeamMemberDetail.as_view()),
    path("api/v1/branches/<uuid:branch_id>/team/<int:pk>/password/", TeamMemberPassword.as_view()),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
