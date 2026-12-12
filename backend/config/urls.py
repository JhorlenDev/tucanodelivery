from django.urls import include, path
from django.http import JsonResponse

def health(request):
    return JsonResponse({"status": "ok"})

from tenants.views import BranchList, BranchDetail

from accounts.views import MeView
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView, TokenBlacklistView

urlpatterns = [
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
