from django.urls import path
from django.shortcuts import redirect
from . import views
from . import expense_views
urlpatterns = [
    path('', lambda request: redirect('store_pos'), name='staff_home'),
    path('login/', views.staff_login, name='staff_login'),
    path('logout/', views.staff_logout, name='staff_logout'),
    path('pos/', views.store_pos, name='store_pos'),
    path('dashboard/', views.sales_dashboard, name='sales_dashboard'),
    path(
    'expenses/',
    expense_views.business_expenses,
    name='business_expenses'
),

path(
    'expenses/<int:expense_id>/edit/',
    expense_views.business_expenses,
    name='edit_business_expense'
),

path(
    'expenses/<int:expense_id>/delete/',
    expense_views.delete_business_expense,
    name='delete_business_expense'
),
]