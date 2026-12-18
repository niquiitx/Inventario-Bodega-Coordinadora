from django.db import models
from django.contrib.auth.models import User


class Categoria(models.Model):
    nombre = models.CharField(max_length=100, unique=True)

    class Meta:
        verbose_name = 'Categoría'
        verbose_name_plural = 'Categorías'
        ordering = ['nombre']

    def __str__(self):
        return self.nombre


class Marca(models.Model):
    nombre = models.CharField(max_length=100, unique=True)

    class Meta:
        ordering = ['nombre']

    def __str__(self):
        return self.nombre


class Equipo(models.Model):
    class TipoPropiedad(models.TextChoices):
        PROPIO = 'PROPIO', 'Propio (Activo Fijo)'
        RENTING = 'RENTING', 'Renting'

    class Estado(models.TextChoices):
        EN_BODEGA = 'EN_BODEGA', 'En bodega'
        ASIGNADO = 'ASIGNADO', 'Asignado / Fuera de bodega'
        EN_REPARACION = 'EN_REPARACION', 'En reparación'
        DE_BAJA = 'DE_BAJA', 'Dado de baja'

    codigo_identificador = models.CharField(
        max_length=100,
        unique=True,
        db_index=True,
        verbose_name='Código (Activo Fijo / Renting)'
    )
    tipo_propiedad = models.CharField(
        max_length=20,
        choices=TipoPropiedad.choices,
        default=TipoPropiedad.PROPIO
    )
    categoria = models.ForeignKey(
        Categoria,
        on_delete=models.PROTECT,
        related_name='equipos'
    )
    marca = models.ForeignKey(
        Marca,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='equipos'
    )
    modelo = models.CharField(max_length=100, blank=True)
    estado = models.CharField(
        max_length=20,
        choices=Estado.choices,
        default=Estado.EN_BODEGA
    )
    equipo_asociado = models.ForeignKey(
        'self',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='repuestos',
        verbose_name='Equipo asociado (si es repuesto)'
    )
    observaciones = models.TextField(blank=True)
    fecha_registro = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['codigo_identificador']

    def __str__(self):
        marca_str = self.marca.nombre if self.marca else 'Sin marca'
        return f"{self.codigo_identificador} - {self.categoria.nombre} {marca_str}"


class Consumible(models.Model):
    codigo_sku = models.CharField(max_length=100, unique=True, db_index=True)
    nombre = models.CharField(max_length=150)
    categoria = models.ForeignKey(Categoria, on_delete=models.PROTECT)
    stock_actual = models.PositiveIntegerField(default=0)
    stock_minimo = models.PositiveIntegerField(default=5)

    class Meta:
        ordering = ['nombre']

    def __str__(self):
        return f"{self.nombre} (Stock: {self.stock_actual})"


class Movimiento(models.Model):
    class TipoMovimiento(models.TextChoices):
        ENTRADA = 'ENTRADA', 'Entrada a bodega'
        SALIDA = 'SALIDA', 'Salida de bodega'
        MANTENIMIENTO = 'MANTENIMIENTO', 'Envío a mantenimiento'

    tipo = models.CharField(max_length=20, choices=TipoMovimiento.choices)
    equipo = models.ForeignKey(
        Equipo,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='movimientos'
    )
    consumible = models.ForeignKey(
        Consumible,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='movimientos'
    )
    cantidad = models.PositiveIntegerField(default=1)
    responsable = models.ForeignKey(User, on_delete=models.PROTECT)
    motivo_o_destino = models.CharField(max_length=255, blank=True)
    ticket_soporte = models.CharField(max_length=50, blank=True)
    fecha_hora = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-fecha_hora']

    def __str__(self):
        item = self.equipo or self.consumible
        return f"{self.tipo} - {item} ({self.fecha_hora:%Y-%m-%d %H:%M})"