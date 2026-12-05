from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
def admin_only_permission(request):
    return (
        request.user.is_authenticated
        and request.user.is_active
        and request.user.is_staff
        and request.user.is_superuser
    )


admin.site.has_permission = admin_only_permission
urlpatterns = [
    path('aleen-management/', admin.site.urls),
    path('aleen-admin/', include('orders.staff_urls')),
    path('accounts/', include('accounts.urls')),
    path('', include('core.urls')),
    path('', include('products.urls')),
    path('orders/', include('orders.urls')),
    path('aleen-staff/', include('accounts.staff_urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)