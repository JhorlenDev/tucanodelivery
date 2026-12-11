from django.urls import path
from django.http import JsonResponse

def health(request):
    return JsonResponse({"status": "ok"})

from tenants.views import BranchList, BranchDetail

urlpatterns = [
    path("api/v1/health/", health),
    path("api/v1/branches/", BranchList.as_view()),
    path("api/v1/branches/<uuid:pk>/", BranchDetail.as_view()),
]
