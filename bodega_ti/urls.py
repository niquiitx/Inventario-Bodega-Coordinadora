
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('kiosko.urls')),
    path('inventario/', include('inventario.urls')),
]