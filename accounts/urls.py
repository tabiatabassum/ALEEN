from django.urls import path
from . import views

urlpatterns = [
    path('membership/login/', views.membership_login, name='membership_login'),

    path('membership/logout/', views.membership_logout, name='membership_logout'),

    path('membership/register/', views.membership_register, name='membership_register'),

    path('membership/status/', views.membership_status, name='membership_status'),
    path('membership/', views.membership_home, name='membership_home'),

]
