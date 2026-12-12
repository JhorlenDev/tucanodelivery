from django.urls import path
from .views import TableList, TabList, OrderList, OrderDetail

urlpatterns = [
    path("<uuid:branch_id>/tables/", TableList.as_view()),
    path("<uuid:branch_id>/tabs/", TabList.as_view()),
    path("<uuid:branch_id>/orders/", OrderList.as_view()),
    path("<uuid:branch_id>/orders/<uuid:pk>/", OrderDetail.as_view()),
]
