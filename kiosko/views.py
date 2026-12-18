from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import redirect, render
from inventario.models import Consumible, Equipo, Movimiento


@login_required(login_url='/admin/login/')
def vista_kiosko(request):
    tipo_actual = request.session.get('kiosko_tipo', Movimiento.TipoMovimiento.SALIDA)

    if request.method == 'POST':
        codigo = request.POST.get('codigo', '').strip().upper()
        tipo = request.POST.get('tipo', Movimiento.TipoMovimiento.SALIDA)
        motivo = request.POST.get('motivo_o_destino', '').strip()
        ticket = request.POST.get('ticket_soporte', '').strip()

        try:
            cantidad = max(1, int(request.POST.get('cantidad', 1)))
        except ValueError:
            cantidad = 1

        request.session['kiosko_tipo'] = tipo

        if not codigo:
            messages.error(request, 'Escanea o escribe un código de barras válido.')
            return redirect('kiosko_inicio')

        with transaction.atomic():
            equipo = Equipo.objects.filter(codigo_identificador__iexact=codigo).first()

            if equipo:
                if tipo == Movimiento.TipoMovimiento.ENTRADA and equipo.estado == Equipo.Estado.EN_BODEGA:
                    messages.warning(request, f'El equipo {equipo} ya se encontraba registrado EN BODEGA.')
                else:
                    mapa_estados = {
                        Movimiento.TipoMovimiento.ENTRADA: Equipo.Estado.EN_BODEGA,
                        Movimiento.TipoMovimiento.SALIDA: Equipo.Estado.ASIGNADO,
                        Movimiento.TipoMovimiento.MANTENIMIENTO: Equipo.Estado.EN_REPARACION,
                    }
                    equipo.estado = mapa_estados.get(tipo, Equipo.Estado.EN_BODEGA)
                    equipo.save()

                    Movimiento.objects.create(
                        tipo=tipo,
                        equipo=equipo,
                        cantidad=1,
                        responsable=request.user,
                        motivo_o_destino=motivo,
                        ticket_soporte=ticket,
                    )
                    messages.success(
                        request,
                        f'{tipo} registrada: {equipo} -> Estado actual: {equipo.get_estado_display()}.'
                    )
                return redirect('kiosko_inicio')

            consumible = Consumible.objects.filter(codigo_sku__iexact=codigo).first()

            if consumible:
                if tipo == Movimiento.TipoMovimiento.SALIDA:
                    if consumible.stock_actual < cantidad:
                        messages.error(
                            request,
                            f'Stock insuficiente de {consumible.nombre}. Disponible: {consumible.stock_actual}.'
                        )
                        return redirect('kiosko_inicio')
                    consumible.stock_actual -= cantidad
                elif tipo == Movimiento.TipoMovimiento.ENTRADA:
                    consumible.stock_actual += cantidad

                consumible.save()
                Movimiento.objects.create(
                    tipo=tipo,
                    consumible=consumible,
                    cantidad=cantidad,
                    responsable=request.user,
                    motivo_o_destino=motivo,
                    ticket_soporte=ticket,
                )
                messages.success(
                    request,
                    f'{tipo} registrada: {cantidad} x {consumible.nombre} (Stock restante: {consumible.stock_actual}).'
                )
                if consumible.stock_actual <= consumible.stock_minimo:
                    messages.warning(
                        request,
                        f'Alerta de stock bajo: {consumible.nombre} tiene {consumible.stock_actual} unidades.'
                    )
                return redirect('kiosko_inicio')

            messages.error(request, f'El código "{codigo}" no existe en el inventario.')
            return redirect('kiosko_inicio')

    contexto = {
        'tipo_actual': tipo_actual,
        'ultimos_movimientos': Movimiento.objects.select_related('equipo', 'consumible', 'responsable')[:10],
        'total_en_bodega': Equipo.objects.filter(estado=Equipo.Estado.EN_BODEGA).count(),
        'total_fuera': Equipo.objects.exclude(estado=Equipo.Estado.EN_BODEGA).count(),
    }
    return render(request, 'kiosko/index.html', contexto)