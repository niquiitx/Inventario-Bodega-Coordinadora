import re
import pandas as pd
from django.core.management.base import BaseCommand
from inventario.models import Categoria, Marca, Equipo


MARCAS_CONOCIDAS = [
    'DELL', 'HP', 'LENOVO', 'LG', 'SAMSUNG', 'MIKROTIK',
    'KODAK', 'HIKVISION', 'CDP', 'APC', 'KYOCERA', 'EPSON'
]

# Orden importa: las categorías más específicas van primero
REGLAS_CATEGORIA = [
    ('REPUESTO', 'Repuesto'),
    ('TODO EN 1', 'Computador Todo en 1'),
    ('PORTATIL', 'Portátil'),
    ('PORTATILL', 'Portátil'),
    ('PORTATITL', 'Portátil'),
    ('EQUIPO DE MESA', 'Equipo de Mesa'),
    ('MONITOR', 'Monitor'),
    ('MIKROTIK', 'MikroTik'),
    ('RACK', 'Rack'),
    ('CAMARA', 'Cámara'),
    ('UPS', 'UPS'),
    ('LECTOR DE HUELLA', 'Lector de Huella'),
    ('LECTOR DE CODIGO DE BARRAS', 'Lector de Código de Barras'),
    ('IMPRESORA', 'Impresora'),
]


def limpiar_texto(texto):
    """Normaliza espacios y reemplaza caracteres confusos (ej. letras griegas)."""
    if pd.isna(texto):
        return ''
    t = str(texto).strip().upper()
    # Reemplaza posibles letras griegas M, O, I copiadas en algunos Excel
    t = t.replace('Μ', 'M').replace('Ο', 'O').replace('Ι', 'I')
    return re.sub(r'\s+', ' ', t)


def detectar_categoria(descripcion):
    for palabra_clave, nombre_limpio in REGLAS_CATEGORIA:
        if palabra_clave in descripcion:
            return nombre_limpio
    return 'Otro'


def detectar_marca(descripcion):
    for marca in MARCAS_CONOCIDAS:
        if re.search(rf'\b{marca}\b', descripcion):
            return marca.title() if marca not in ('HP', 'LG', 'CDP', 'APC') else marca
    return None


class Command(BaseCommand):
    help = 'Importa el inventario inicial desde un archivo Excel (.xlsx) a MySQL'

    def add_arguments(self, parser):
        parser.add_argument('ruta_excel', type=str, help='Ruta del archivo Excel (ej. inventario.xlsx)')

    def handle(self, *args, **options):
        ruta = options['ruta_excel']
        self.stdout.write(f'Leyendo archivo: {ruta}...')

        try:
            # dtype=str evita que los códigos numéricos queden con ".0" al final
            hojas = pd.read_excel(ruta, sheet_name=None, dtype=str)
        except Exception as e:
            self.stderr.write(self.style.ERROR(f'No se pudo abrir el archivo: {e}'))
            return

        creados = 0
        existentes = 0
        pendientes_vincular = []
        contador_repuestos = 1

        for nombre_hoja, df in hojas.items():
            if df.empty or len(df.columns) < 2:
                continue

            col_codigo = df.columns[0]
            col_dispositivo = df.columns[1]

            encabezado_codigo = limpiar_texto(col_codigo)
            es_renting = 'RENTING' in encabezado_codigo or 'SERIE' in encabezado_codigo
            tipo_propiedad = Equipo.TipoPropiedad.RENTING if es_renting else Equipo.TipoPropiedad.PROPIO

            self.stdout.write(f'Procesando hoja "{nombre_hoja}" ({tipo_propiedad})...')

            for _, fila in df.iterrows():
                codigo = limpiar_texto(fila[col_codigo])
                descripcion = limpiar_texto(fila[col_dispositivo])

                if not codigo and not descripcion:
                    continue

                categoria_nombre = detectar_categoria(descripcion)
                marca_nombre = detectar_marca(descripcion)

                categoria_obj, _ = Categoria.objects.get_or_create(nombre=categoria_nombre)
                marca_obj = None
                if marca_nombre:
                    marca_obj, _ = Marca.objects.get_or_create(nombre=marca_nombre)

                # Detectar si es un repuesto con referencia a un activo fijo (ej. ACTIVO FIJO:3801)
                codigo_equipo_padre = None
                match_padre = re.search(r'ACTIVO\s*FIJO\s*[:\-]?\s*([A-Z0-9\-]+)', descripcion)
                if categoria_nombre == 'Repuesto' and match_padre:
                    codigo_equipo_padre = match_padre.group(1)
                    if not codigo:
                        codigo = f'REP-{codigo_equipo_padre}-{contador_repuestos:02d}'
                        contador_repuestos += 1

                if not codigo:
                    self.stdout.write(self.style.WARNING(f'Fila omitida sin código: {descripcion}'))
                    continue

                # Guardar notas útiles en observaciones (daños físicos o detalle completo de repuestos)
                observaciones = ''
                if 'SIN ' in descripcion or categoria_nombre == 'Repuesto':
                    observaciones = descripcion

                equipo, creado = Equipo.objects.get_or_create(
                    codigo_identificador=codigo,
                    defaults={
                        'tipo_propiedad': tipo_propiedad,
                        'categoria': categoria_obj,
                        'marca': marca_obj,
                        'estado': Equipo.Estado.EN_BODEGA,
                        'observaciones': observaciones,
                    }
                )

                if creado:
                    creados += 1
                    if codigo_equipo_padre:
                        pendientes_vincular.append((equipo, codigo_equipo_padre))
                else:
                    existentes += 1

        # Segunda pasada: vincular repuestos a su equipo principal
        vinculados = 0
        for repuesto_obj, codigo_padre in pendientes_vincular:
            padre = Equipo.objects.filter(codigo_identificador=codigo_padre).first()
            if padre:
                repuesto_obj.equipo_asociado = padre
                repuesto_obj.save()
                vinculados += 1

        self.stdout.write(self.style.SUCCESS(
            f'\nImportación finalizada: {creados} equipos creados, '
            f'{existentes} ya existían (omitidos), {vinculados} repuestos vinculados.'
        ))