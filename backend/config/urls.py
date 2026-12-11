from django.urls import path
from django.http import JsonResponse

def health(request):
    return JsonResponse({"status": "ok"})

urlpatterns = [path("api/v1/health/", health)]
