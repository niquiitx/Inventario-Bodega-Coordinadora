from django.contrib import admin
from .models import Categoria, Marca, Equipo, Consumible, Movimiento

admin.site.site_header = "Bodega TI - Control de Inventario"
admin.site.site_title = "Inventario TI"
admin.site.index_title = "Panel de Administración"


@admin.register(Categoria)
class CategoriaAdmin(admin.ModelAdmin):
    search_fields = ('nombre',)


@admin.register(Marca)
class MarcaAdmin(admin.ModelAdmin):
    search_fields = ('nombre',)


@admin.register(Equipo)
class EquipoAdmin(admin.ModelAdmin):
    list_display = (
        'codigo_identificador',
        'categoria',
        'marca',
        'tipo_propiedad',
        'estado',
        'equipo_asociado'
    )
    list_filter = ('estado', 'tipo_propiedad', 'categoria', 'marca')
    search_fields = ('codigo_identificador', 'modelo', 'observaciones')
    autocomplete_fields = ('categoria', 'marca', 'equipo_asociado')


@admin.register(Consumible)
class ConsumibleAdmin(admin.ModelAdmin):
    list_display = ('codigo_sku', 'nombre', 'categoria', 'stock_actual', 'stock_minimo')
    list_filter = ('categoria',)
    search_fields = ('codigo_sku', 'nombre')


@admin.register(Movimiento)
class MovimientoAdmin(admin.ModelAdmin):
    list_display = (
        'fecha_hora',
        'tipo',
        'equipo',
        'consumible',
        'cantidad',
        'responsable',
        'ticket_soporte'
    )
    list_filter = ('tipo', 'fecha_hora', 'responsable')
    search_fields = (
        'equipo__codigo_identificador',
        'consumible__codigo_sku',
        'ticket_soporte',
        'motivo_o_destino'
    )