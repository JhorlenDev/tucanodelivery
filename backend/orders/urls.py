from django.urls import path
from .views import TableList, TabList, OrderList, OrderDetail, ProductionQueue, ProductionStatus, OrderComplete

urlpatterns = [
    path("<uuid:branch_id>/orders/<uuid:pk>/complete/", OrderComplete.as_view()),
    path("<uuid:branch_id>/production/", ProductionQueue.as_view()),
    path("<uuid:branch_id>/production/<uuid:pk>/", ProductionStatus.as_view()),
    path("<uuid:branch_id>/tables/", TableList.as_view()),
    path("<uuid:branch_id>/tabs/", TabList.as_view()),
    path("<uuid:branch_id>/orders/", OrderList.as_view()),
    path("<uuid:branch_id>/orders/<uuid:pk>/", OrderDetail.as_view()),
]
