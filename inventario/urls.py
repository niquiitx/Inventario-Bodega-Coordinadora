from django.urls import path
from . import views

urlpatterns = [
    path('', views.lista_inventario, name='inventario_lista'),
    path('dashboard/', views.vista_dashboard, name='inventario_dashboard'),
    path('exportar-excel/', views.exportar_excel, name='inventario_exportar_excel'),
    path('etiquetas/', views.vista_etiquetas, name='inventario_etiquetas'),
    path('etiquetas/<int:equipo_id>/', views.vista_etiquetas, name='inventario_etiqueta_individual'),
]