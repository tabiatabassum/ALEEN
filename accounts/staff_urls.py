from django.urls import path
from . import staff_views

urlpatterns = [

    path(
        '',
        staff_views.staff_portal_home,
        name='staff_portal_home'
    ),

    path(
        'register/',
        staff_views.staff_portal_register,
        name='staff_portal_register'
    ),

    path(
        'login/',
        staff_views.staff_portal_login,
        name='staff_portal_login'
    ),

    path(
        'dashboard/',
        staff_views.staff_portal_dashboard,
        name='staff_portal_dashboard'
    ),

    path(
        'logout/',
        staff_views.staff_portal_logout,
        name='staff_portal_logout'
    ),

]