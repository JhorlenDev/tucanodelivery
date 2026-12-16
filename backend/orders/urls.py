from django.urls import path
from .views import TableDetail, TableList, TabList, OrderList, OrderDetail, ProductionQueue, ProductionStatus, OrderComplete, OrderDispatch, OrderCancel, OrderSummary

from .reports import SalesReport

from .finance import PaymentList, PaymentReversalCreate, BalanceDetail, TabClose

from .cash_api import TerminalDetail, TerminalList, SessionList, MovementList, SessionClose, SessionSummary

urlpatterns = [
    path("<uuid:branch_id>/reports/sales/", SalesReport.as_view()),
    path("<uuid:branch_id>/cash/terminals/", TerminalList.as_view()),
    path("<uuid:branch_id>/cash/terminals/<uuid:pk>/", TerminalDetail.as_view()),
    path("<uuid:branch_id>/cash/sessions/", SessionList.as_view()),
    path("<uuid:branch_id>/cash/sessions/<uuid:pk>/movements/", MovementList.as_view()),
    path("<uuid:branch_id>/cash/sessions/<uuid:pk>/close/", SessionClose.as_view()),
    path("<uuid:branch_id>/cash/sessions/<uuid:pk>/summary/", SessionSummary.as_view()),
    path("<uuid:branch_id>/payments/", PaymentList.as_view()),
    path("<uuid:branch_id>/payments/<uuid:pk>/reversals/", PaymentReversalCreate.as_view()),
    path("<uuid:branch_id>/finance/<str:target>/<uuid:pk>/balance/", BalanceDetail.as_view()),
    path("<uuid:branch_id>/tabs/<uuid:pk>/close/", TabClose.as_view()),
    path("<uuid:branch_id>/orders/<uuid:pk>/cancel/", OrderCancel.as_view()),
    path("<uuid:branch_id>/orders/<uuid:pk>/complete/", OrderComplete.as_view()),
    path("<uuid:branch_id>/orders/<uuid:pk>/dispatch/", OrderDispatch.as_view()),
    path("<uuid:branch_id>/production/", ProductionQueue.as_view()),
    path("<uuid:branch_id>/production/<uuid:pk>/", ProductionStatus.as_view()),
    path("<uuid:branch_id>/tables/", TableList.as_view()),
    path("<uuid:branch_id>/tables/<uuid:pk>/", TableDetail.as_view()),
    path("<uuid:branch_id>/tabs/", TabList.as_view()),
    path("<uuid:branch_id>/orders/", OrderList.as_view()),
    path("<uuid:branch_id>/orders/summary/", OrderSummary.as_view()),
    path("<uuid:branch_id>/orders/<uuid:pk>/", OrderDetail.as_view()),
]
