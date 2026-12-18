from io import BytesIO
import barcode
from barcode.writer import SVGWriter
from django.shortcuts import get_object_or_404
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from .models import Categoria, Consumible, Equipo, Movimiento
from datetime import timedelta
from django.db.models import Count, F


def _filtrar_equipos(request):
    query = request.GET.get('q', '').strip()
    estado = request.GET.get('estado', '').strip()
    categoria_id = request.GET.get('categoria', '').strip()
    propiedad = request.GET.get('propiedad', '').strip()

    equipos = Equipo.objects.select_related('categoria', 'marca', 'equipo_asociado').all()

    if query:
        equipos = equipos.filter(
            Q(codigo_identificador__icontains=query) |
            Q(categoria__nombre__icontains=query) |
            Q(marca__nombre__icontains=query) |
            Q(modelo__icontains=query) |
            Q(observaciones__icontains=query)
        )
    if estado:
        equipos = equipos.filter(estado=estado)
    if categoria_id:
        equipos = equipos.filter(categoria_id=categoria_id)
    if propiedad:
        equipos = equipos.filter(tipo_propiedad=propiedad)

    filtros = {
        'q': query,
        'estado': estado,
        'categoria': categoria_id,
        'propiedad': propiedad,
    }
    return equipos, filtros


@login_required(login_url='/admin/login/')
def lista_inventario(request):
    equipos, filtros = _filtrar_equipos(request)
    query = filtros['q']

    consumibles = Consumible.objects.select_related('categoria').all()
    if query:
        consumibles = consumibles.filter(
            Q(codigo_sku__icontains=query) |
            Q(nombre__icontains=query) |
            Q(categoria__nombre__icontains=query)
        )

    todos_equipos = Equipo.objects.all()
    contexto = {
        'equipos': equipos,
        'consumibles': consumibles,
        'categorias': Categoria.objects.all(),
        'estados': Equipo.Estado.choices,
        'propiedades': Equipo.TipoPropiedad.choices,
        'filtros': filtros,
        'stats': {
            'total': todos_equipos.count(),
            'en_bodega': todos_equipos.filter(estado=Equipo.Estado.EN_BODEGA).count(),
            'asignados': todos_equipos.filter(estado=Equipo.Estado.ASIGNADO).count(),
            'reparacion': todos_equipos.filter(estado=Equipo.Estado.EN_REPARACION).count(),
        },
    }
    return render(request, 'inventario/lista.html', contexto)


@login_required(login_url='/admin/login/')
def exportar_excel(request):
    equipos, _ = _filtrar_equipos(request)
    consumibles = Consumible.objects.select_related('categoria').all()
    movimientos = Movimiento.objects.select_related('equipo', 'consumible', 'responsable').all()[:500]

    wb = Workbook()
    header_fill = PatternFill(start_color='0052B4', end_color='0052B4', fill_type='solid')
    header_font = Font(color='FFFFFF', bold=True)
    header_align = Alignment(horizontal='center', vertical='center')

    def estilizar_hoja(ws, encabezados, anchos):
        ws.append(encabezados)
        for col_idx, ancho in enumerate(anchos, start=1):
            celda = ws.cell(row=1, column=col_idx)
            celda.fill = header_fill
            celda.font = header_font
            celda.alignment = header_align
            ws.column_dimensions[celda.column_letter].width = ancho

    # Hoja 1: Equipos
    ws_equipos = wb.active
    ws_equipos.title = 'Equipos'
    estilizar_hoja(
        ws_equipos,
        ['Código', 'Categoría', 'Marca', 'Modelo', 'Propiedad', 'Estado', 'Equipo Asociado', 'Observaciones'],
        [20, 22, 16, 18, 20, 24, 18, 36]
    )
    for eq in equipos:
        ws_equipos.append([
            eq.codigo_identificador,
            eq.categoria.nombre,
            eq.marca.nombre if eq.marca else '',
            eq.modelo,
            eq.get_tipo_propiedad_display(),
            eq.get_estado_display(),
            eq.equipo_asociado.codigo_identificador if eq.equipo_asociado else '',
            eq.observaciones,
        ])

    # Hoja 2: Consumibles
    ws_cons = wb.create_sheet(title='Consumibles')
    estilizar_hoja(
        ws_cons,
        ['SKU', 'Artículo', 'Categoría', 'Stock Actual', 'Stock Mínimo', 'Alerta'],
        [18, 28, 20, 14, 14, 16]
    )
    for item in consumibles:
        alerta = 'STOCK BAJO' if item.stock_actual <= item.stock_minimo else 'OK'
        ws_cons.append([
            item.codigo_sku,
            item.nombre,
            item.categoria.nombre,
            item.stock_actual,
            item.stock_minimo,
            alerta,
        ])

    # Hoja 3: Movimientos (Kardex)
    ws_mov = wb.create_sheet(title='Movimientos')
    estilizar_hoja(
        ws_mov,
        ['Fecha y Hora', 'Tipo', 'Artículo', 'Cantidad', 'Destino / Motivo', 'Ticket', 'Responsable'],
        [20, 16, 32, 12, 28, 16, 20]
    )
    for mov in movimientos:
        fecha_local = timezone.localtime(mov.fecha_hora).strftime('%d/%m/%Y %H:%M')
        articulo = str(mov.equipo) if mov.equipo else (mov.consumible.nombre if mov.consumible else '')
        ws_mov.append([
            fecha_local,
            mov.get_tipo_display(),
            articulo,
            mov.cantidad,
            mov.motivo_o_destino,
            mov.ticket_soporte,
            mov.responsable.username,
        ])

    fecha_archivo = timezone.localtime(timezone.now()).strftime('%Y%m%d_%H%M')
    response = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = f'attachment; filename="Inventario_Bodega_TI_{fecha_archivo}.xlsx"'
    wb.save(response)
    return response

def _generar_svg_codigo(codigo_texto):  
    clase_barcode = barcode.get_barcode_class('code128')
    buffer = BytesIO()
    bar = clase_barcode(str(codigo_texto), writer=SVGWriter())
    bar.write(buffer, options={
        'module_width': 0.32,
        'module_height': 11.0,
        'font_size': 9,
        'text_distance': 3.5,
        'quiet_zone': 2.5,
        'write_text': True,
    })
    svg = buffer.getvalue().decode('utf-8')
    inicio_svg = svg.find('<svg')
    return svg[inicio_svg:] if inicio_svg != -1 else svg


@login_required(login_url='/admin/login/')
def vista_etiquetas(request, equipo_id=None):
    if equipo_id is not None:
        equipos = [get_object_or_404(Equipo.objects.select_related('categoria', 'marca'), pk=equipo_id)]
    else:
        equipos, _ = _filtrar_equipos(request)

    etiquetas = [
        {
            'equipo': eq,
            'svg': _generar_svg_codigo(eq.codigo_identificador),
        }
        for eq in equipos
    ]

    return render(request, 'inventario/etiquetas.html', {'etiquetas': etiquetas})

@login_required(login_url='/admin/login/')
def vista_dashboard(request):
    equipos = Equipo.objects.all()
    total_equipos = equipos.count()
    en_bodega = equipos.filter(estado=Equipo.Estado.EN_BODEGA).count()
    asignados = equipos.filter(estado=Equipo.Estado.ASIGNADO).count()
    en_reparacion = equipos.filter(estado=Equipo.Estado.EN_REPARACION).count()
    de_baja = equipos.filter(estado=Equipo.Estado.DE_BAJA).count()

    propios = equipos.filter(tipo_propiedad=Equipo.TipoPropiedad.PROPIO).count()
    renting = equipos.filter(tipo_propiedad=Equipo.TipoPropiedad.RENTING).count()

    porcentaje_bodega = round((en_bodega / total_equipos) * 100, 1) if total_equipos else 0

    # Gráfica 1: Equipos por categoría (top 10)
    por_categoria = (
        equipos.values('categoria__nombre')
        .annotate(total=Count('id'))
        .order_by('-total')[:10]
    )
    cat_labels = [item['categoria__nombre'] for item in por_categoria]
    cat_values = [item['total'] for item in por_categoria]

    # Gráfica 2: Movimientos de los últimos 7 días
    ahora_local = timezone.localtime(timezone.now())
    hoy = ahora_local.date()
    fechas = [hoy - timedelta(days=i) for i in range(6, -1, -1)]
    inicio_rango = ahora_local.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=6)

    conteo_dias = {
        f: {'ENTRADA': 0, 'SALIDA': 0, 'MANTENIMIENTO': 0}
        for f in fechas
    }
    movimientos_7d = Movimiento.objects.filter(fecha_hora__gte=inicio_rango).values('fecha_hora', 'tipo')
    for mov in movimientos_7d:
        dia_mov = timezone.localtime(mov['fecha_hora']).date()
        if dia_mov in conteo_dias and mov['tipo'] in conteo_dias[dia_mov]:
            conteo_dias[dia_mov][mov['tipo']] += 1

    mov_labels = [f.strftime('%d/%m') for f in fechas]
    mov_entradas = [conteo_dias[f]['ENTRADA'] for f in fechas]
    mov_salidas = [conteo_dias[f]['SALIDA'] for f in fechas]
    mov_mant = [conteo_dias[f]['MANTENIMIENTO'] for f in fechas]
    total_mov_hoy = sum(conteo_dias[hoy].values())

    # Alertas activas
    consumibles_bajos = Consumible.objects.filter(
        stock_actual__lte=F('stock_minimo')
    ).select_related('categoria')
    equipos_reparacion = Equipo.objects.filter(
        estado=Equipo.Estado.EN_REPARACION
    ).select_related('categoria', 'marca')[:10]

    datos_graficas = {
        'categorias': {'labels': cat_labels, 'values': cat_values},
        'estados': {
            'labels': ['En bodega', 'Asignados', 'En reparación', 'De baja'],
            'values': [en_bodega, asignados, en_reparacion, de_baja],
        },
        'propiedad': {
            'labels': ['Propio (Activo Fijo)', 'Renting'],
            'values': [propios, renting],
        },
        'movimientos': {
            'labels': mov_labels,
            'entradas': mov_entradas,
            'salidas': mov_salidas,
            'mantenimiento': mov_mant,
        },
    }

    contexto = {
        'stats': {
            'total': total_equipos,
            'en_bodega': en_bodega,
            'porcentaje_bodega': porcentaje_bodega,
            'asignados': asignados,
            'en_reparacion': en_reparacion,
            'propios': propios,
            'renting': renting,
            'mov_hoy': total_mov_hoy,
        },
        'consumibles_bajos': consumibles_bajos,
        'equipos_reparacion': equipos_reparacion,
        'datos_graficas': datos_graficas,
    }
    return render(request, 'inventario/dashboard.html', contexto)
