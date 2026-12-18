from django.urls import path
from . import views

urlpatterns = [
    path('', views.vista_kiosko, name='kiosko_inicio'),
]