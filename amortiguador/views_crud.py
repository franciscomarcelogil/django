import json
from decimal import Decimal, InvalidOperation
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from .models import (
    Amortiguador,
    Cliente,
    Compra,
    Comprobante,
    Fichaamortiguador,
    HistoricoPrecioMaterial,
    HistorialRevisionTarea,
    Material,
    MaterialFichaAmortiguador,
    MaterialTarea,
    Notificacion,
    Observacion,
    Operario,
    Pedido,
    Proveedor,
    Tarea,
    MaterialProveedor
)

# ==========================================
# HELPERS GENERALES
# ==========================================

def _es_admin(request):
    user = request.user
    if not user.is_authenticated:
        return False
    if user.is_superuser or user.is_staff:
        return True
    operario = getattr(user, 'operario', None)
    return bool(operario and operario.role == 'administrador')


def _parse_dt(valor, default=None):
    if not valor:
        return default
    dt = parse_datetime(valor)
    if dt and settings.USE_TZ and timezone.is_naive(dt):
        dt = timezone.make_aware(dt, timezone.get_current_timezone())
    return dt or default


def _parse_decimal(valor, default=Decimal('0.00'), allow_none=False):
    if valor in (None, ''):
        return None if allow_none else default
    return Decimal(str(valor).replace(',', '.'))


def _parse_int(valor, default=0):
    if valor in (None, ''):
        return default
    return int(valor)


# ==========================================
# PANEL CENTRAL DE ADMINISTRACIÓN CRUD
# ==========================================

@login_required
def panel_crud(request):
    modulos = [
        {
            'titulo': 'Clientes y Pedidos',
            'icono': 'bi-people-fill',
            'items': [
                {'nombre': 'Clientes', 'url': 'lista_clientes', 'total': Cliente.objects.count(), 'desc': 'Alta, edición y consulta de clientes'},
                {'nombre': 'Pedidos', 'url': 'crud_pedidos', 'total': Pedido.objects.count(), 'desc': 'Gestión completa de órdenes de trabajo'},
                {'nombre': 'Comprobantes', 'url': 'crud_comprobantes', 'total': Comprobante.objects.count(), 'desc': 'Comprobantes JSON emitidos por pedido'},
            ],
        },
        {
            'titulo': 'Compras y Proveedores',
            'icono': 'bi-truck',
            'items': [
                {'nombre': 'Proveedores', 'url': 'crud_proveedores', 'total': Proveedor.objects.count(), 'desc': 'Directorio y CUIT de proveedores'},
                {'nombre': 'Compras', 'url': 'crud_compras', 'total': Compra.objects.count(), 'desc': 'Registro de compras e ingreso de stock'},
                {'nombre': 'Materiales por Proveedor', 'url': 'crud_material_proveedor', 'total': MaterialProveedor.objects.count(), 'desc': 'Catálogo de precios por proveedor'},
                {'nombre': 'Notificaciones de Stock', 'url': 'crud_notificaciones', 'total': Notificacion.objects.count(), 'desc': 'Solicitudes de materiales desde tareas'},
            ],
        },
        {
            'titulo': 'Inventario y Precios',
            'icono': 'bi-box-seam',
            'items': [
                {'nombre': 'Materiales', 'url': 'crud_materiales', 'total': Material.objects.count(), 'desc': 'Insumos, precios y control de stock'},
                {'nombre': 'Histórico de Precios', 'url': 'crud_historico_precios', 'total': HistoricoPrecioMaterial.objects.count(), 'desc': 'Vigencia histórica de precios de venta'},
                {'nombre': 'Materiales por Tarea', 'url': 'crud_material_tarea', 'total': MaterialTarea.objects.count(), 'desc': 'Stock recomendado y usado en tareas'},
                {'nombre': 'Materiales por Ficha', 'url': 'crud_material_ficha', 'total': MaterialFichaAmortiguador.objects.count(), 'desc': 'Receta base de insumos por ficha técnica'},
            ],
        },
        {
            'titulo': 'Personal',
            'icono': 'bi-person-badge',
            'items': [
                {'nombre': 'Operarios y Roles', 'url': 'crud_operarios', 'total': Operario.objects.count(), 'desc': 'Legajos, roles y usuarios del sistema'},
            ],
        },
        {
            'titulo': 'Área Técnica',
            'icono': 'bi-wrench-adjustable-circle',
            'items': [
                {'nombre': 'Fichas Amortiguador', 'url': 'lista_fichas', 'total': Fichaamortiguador.objects.count(), 'desc': 'Modelos genéricos, rangos y mano de obra'},
                {'nombre': 'Amortiguadores', 'url': 'crud_amortiguadores', 'total': Amortiguador.objects.count(), 'desc': 'Unidades físicas por número de serie'},
                {'nombre': 'Tareas', 'url': 'crud_tareas', 'total': Tarea.objects.count(), 'desc': 'Asignaciones de revisión y reparación'},
                {'nombre': 'Historial de Revisiones', 'url': 'crud_historial_revisiones', 'total': HistorialRevisionTarea.objects.count(), 'desc': 'Auditoría de aprobaciones y rechazos'},
                {'nombre': 'Observaciones Técnicas', 'url': 'crud_observaciones', 'total': Observacion.objects.count(), 'desc': 'Mediciones de diagrama y diagnósticos'},
            ],
        },
    ]
    return render(request, 'crud/panel_crud.html', {
        'modulos': modulos,
        'es_admin': _es_admin(request),
    })


# ==========================================
# 1. PEDIDOS (clientes.Pedido)
# ==========================================

ESTADOS_PEDIDO = [
    'ingresado', 'en revision', 'esperando aprobacion', 'pendiente materiales',
    'aprobado', 'en reparacion', 'listo para retirar', 'retirado', 'cancelado',
]


@login_required
def crud_pedidos(request):
    query = request.GET.get('q', '').strip()
    pedidos = Pedido.objects.select_related('cliente').all().order_by('-fechaingreso')
    if query:
        filtro = (
            Q(estado__icontains=query) |
            Q(cliente__nombre__icontains=query) |
            Q(cliente__apellido__icontains=query) |
            Q(cliente__dni__icontains=query)
        )
        if query.isdigit():
            filtro |= Q(id=int(query))
        pedidos = pedidos.filter(filtro)

    return render(request, 'crud/crud_pedidos.html', {
        'items': pedidos,
        'clientes': Cliente.objects.all().order_by('apellido', 'nombre'),
        'estados': ESTADOS_PEDIDO,
        'query': query,
        'es_admin': _es_admin(request),
    })


@login_required
def crear_pedido_crud(request):
    if request.method == 'POST':
        try:
            cliente = get_object_or_404(Cliente, id=request.POST.get('cliente'))
            Pedido.objects.create(
                cliente=cliente,
                estado=request.POST.get('estado', 'ingresado').strip(),
                fechaingreso=_parse_dt(request.POST.get('fechaingreso'), timezone.now()),
                fechaSalidaEstimada=_parse_dt(request.POST.get('fechaSalidaEstimada')),
                fechaSalidaReal=_parse_dt(request.POST.get('fechaSalidaReal')),
                fecha_finalizacion=_parse_dt(request.POST.get('fecha_finalizacion')),
                fecha_presupuesto=_parse_dt(request.POST.get('fecha_presupuesto')),
                total_estimado=_parse_decimal(request.POST.get('total_estimado')),
                cancelado=bool(request.POST.get('cancelado')),
                fecha_ultimo_cambio=timezone.now(),
            )
            messages.success(request, 'Pedido creado correctamente.')
        except (InvalidOperation, ValueError):
            messages.error(request, 'Verificá los datos numéricos o fechas ingresadas.')
    return redirect('crud_pedidos')


@login_required
def editar_pedido_crud(request, pk):
    pedido = get_object_or_404(Pedido, id=pk)
    if request.method == 'POST':
        try:
            pedido.cliente = get_object_or_404(Cliente, id=request.POST.get('cliente'))
            pedido.estado = request.POST.get('estado', pedido.estado).strip()
            pedido.fechaingreso = _parse_dt(request.POST.get('fechaingreso'), pedido.fechaingreso)
            pedido.fechaSalidaEstimada = _parse_dt(request.POST.get('fechaSalidaEstimada'))
            pedido.fechaSalidaReal = _parse_dt(request.POST.get('fechaSalidaReal'))
            pedido.fecha_finalizacion = _parse_dt(request.POST.get('fecha_finalizacion'))
            pedido.fecha_presupuesto = _parse_dt(request.POST.get('fecha_presupuesto'))
            pedido.total_estimado = _parse_decimal(request.POST.get('total_estimado'))
            pedido.cancelado = bool(request.POST.get('cancelado'))
            pedido.fecha_ultimo_cambio = timezone.now()
            pedido.save()
            messages.success(request, f'Pedido #{pedido.id} actualizado.')
        except (InvalidOperation, ValueError):
            messages.error(request, 'Error en los valores ingresados.')
    return redirect('crud_pedidos')


@login_required
def eliminar_pedido_crud(request, pk):
    if not _es_admin(request):
        return HttpResponseForbidden('Solo un administrador puede eliminar pedidos.')
    if request.method == 'POST':
        pedido = get_object_or_404(Pedido, id=pk)
        if pedido.tarea_set.exists():
            messages.error(request, f'No se puede eliminar el Pedido #{pedido.id} porque tiene tareas asociadas.')
            return redirect('crud_pedidos')
        pedido.delete()
        messages.success(request, f'Pedido #{pk} eliminado.')
    return redirect('crud_pedidos')


# ==========================================
# 2. COMPROBANTES (clientes.Comprobante)
# ==========================================

@login_required
def crud_comprobantes(request):
    query = request.GET.get('q', '').strip()
    comprobantes = Comprobante.objects.select_related('pedido', 'pedido__cliente').all().order_by('-fecha_creacion')
    if query:
        filtro = Q(pedido__cliente__dni__icontains=query) | Q(pedido__cliente__apellido__icontains=query)
        if query.isdigit():
            filtro |= Q(id=int(query)) | Q(pedido__id=int(query))
        comprobantes = comprobantes.filter(filtro)

    for c in comprobantes:
        c.contenido_str = json.dumps(c.contenido, ensure_ascii=False, indent=2)

    return render(request, 'crud/crud_comprobantes.html', {
        'items': comprobantes,
        'pedidos': Pedido.objects.select_related('cliente').all().order_by('-id'),
        'query': query,
        'es_admin': _es_admin(request),
    })


@login_required
def crear_comprobante(request):
    if request.method == 'POST':
        pedido = get_object_or_404(Pedido, id=request.POST.get('pedido'))
        raw_json = request.POST.get('contenido', '').strip() or '{}'
        try:
            contenido = json.loads(raw_json)
        except json.JSONDecodeError:
            messages.error(request, 'El contenido debe tener formato JSON válido (ej: {"detalle": "Seña"}).')
            return redirect('crud_comprobantes')

        Comprobante.objects.create(pedido=pedido, contenido=contenido)
        messages.success(request, 'Comprobante creado correctamente.')
    return redirect('crud_comprobantes')


@login_required
def editar_comprobante(request, pk):
    comp = get_object_or_404(Comprobante, id=pk)
    if request.method == 'POST':
        comp.pedido = get_object_or_404(Pedido, id=request.POST.get('pedido'))
        raw_json = request.POST.get('contenido', '').strip() or '{}'
        try:
            comp.contenido = json.loads(raw_json)
        except json.JSONDecodeError:
            messages.error(request, 'El contenido debe tener formato JSON válido.')
            return redirect('crud_comprobantes')

        comp.save()
        messages.success(request, f'Comprobante #{comp.id} actualizado.')
    return redirect('crud_comprobantes')


@login_required
def eliminar_comprobante(request, pk):
    if not _es_admin(request):
        return HttpResponseForbidden('Solo un administrador puede eliminar comprobantes.')
    if request.method == 'POST':
        comp = get_object_or_404(Comprobante, id=pk)
        comp.delete()
        messages.success(request, f'Comprobante #{pk} eliminado.')
    return redirect('crud_comprobantes')


# ==========================================
# 3. PROVEEDORES (compras.Proveedor)
# ==========================================

@login_required
def crud_proveedores(request):
    query = request.GET.get('q', '').strip()
    proveedores = Proveedor.objects.all().order_by('apellido', 'nombre')
    if query:
        proveedores = proveedores.filter(
            Q(cuit__icontains=query) |
            Q(nombre__icontains=query) |
            Q(apellido__icontains=query) |
            Q(telefono__icontains=query)
        )
    return render(request, 'crud/crud_proveedores.html', {
        'items': proveedores,
        'query': query,
        'es_admin': _es_admin(request),
    })


@login_required
def crear_proveedor(request):
    if request.method == 'POST':
        cuit = request.POST.get('cuit', '').strip()
        nombre = request.POST.get('nombre', '').strip()
        apellido = request.POST.get('apellido', '').strip()
        telefono = request.POST.get('telefono', '').strip()

        if not cuit or not nombre or not apellido:
            messages.error(request, 'CUIT, Nombre y Apellido son obligatorios.')
            return redirect('crud_proveedores')
        if Proveedor.objects.filter(cuit=cuit).exists():
            messages.error(request, f'Ya existe un proveedor con CUIT {cuit}.')
            return redirect('crud_proveedores')

        Proveedor.objects.create(cuit=cuit, nombre=nombre, apellido=apellido, telefono=telefono)
        messages.success(request, f'Proveedor {nombre} {apellido} creado.')
    return redirect('crud_proveedores')


@login_required
def editar_proveedor(request, pk):
    prov = get_object_or_404(Proveedor, id=pk)
    if request.method == 'POST':
        cuit = request.POST.get('cuit', '').strip()
        if Proveedor.objects.filter(cuit=cuit).exclude(id=prov.id).exists():
            messages.error(request, f'Otro proveedor ya usa el CUIT {cuit}.')
            return redirect('crud_proveedores')
        prov.cuit = cuit
        prov.nombre = request.POST.get('nombre', '').strip()
        prov.apellido = request.POST.get('apellido', '').strip()
        prov.telefono = request.POST.get('telefono', '').strip()
        prov.save()
        messages.success(request, 'Proveedor actualizado.')
    return redirect('crud_proveedores')


@login_required
def eliminar_proveedor(request, pk):
    if not _es_admin(request):
        return HttpResponseForbidden('Solo un administrador puede eliminar proveedores.')
    if request.method == 'POST':
        prov = get_object_or_404(Proveedor, id=pk)
        if prov.compra_set.exists() or prov.materialproveedor_set.exists():
            messages.error(request, 'No se puede eliminar: tiene compras o materiales asociados.')
            return redirect('crud_proveedores')
        prov.delete()
        messages.success(request, 'Proveedor eliminado.')
    return redirect('crud_proveedores')


# ==========================================
# 4. COMPRAS (compras.Compra)
# ==========================================

@login_required
def crud_compras(request):
    query = request.GET.get('q', '').strip()
    compras = Compra.objects.select_related('material', 'proveedor').all().order_by('-fecha_compra')
    if query:
        compras = compras.filter(
            Q(material__nombre__icontains=query) |
            Q(proveedor__nombre__icontains=query) |
            Q(proveedor__apellido__icontains=query) |
            Q(proveedor__cuit__icontains=query)
        )
    return render(request, 'crud/crud_compras.html', {
        'items': compras,
        'materiales': Material.objects.all().order_by('nombre'),
        'proveedores': Proveedor.objects.all().order_by('apellido', 'nombre'),
        'query': query,
        'es_admin': _es_admin(request),
    })


@login_required
def crear_compra(request):
    if request.method == 'POST':
        try:
            with transaction.atomic():
                material = get_object_or_404(Material, id=request.POST.get('material'))
                proveedor = get_object_or_404(Proveedor, id=request.POST.get('proveedor'))
                cantidad = _parse_int(request.POST.get('cantidad'), 0)
                costo_unitario = _parse_decimal(request.POST.get('costo_unitario'))
                fecha_compra = _parse_dt(request.POST.get('fecha_compra'), timezone.now())

                if cantidad <= 0:
                    messages.error(request, 'La cantidad debe ser mayor a 0.')
                    return redirect('crud_compras')

                Compra.objects.create(
                    material=material,
                    proveedor=proveedor,
                    cantidad=cantidad,
                    costo_unitario=costo_unitario,
                    fecha_compra=fecha_compra,
                )
                material.stockActual += cantidad
                material.costo_unidad = costo_unitario
                material.save(update_fields=['stockActual', 'costo_unidad'])

            messages.success(request, f'Compra registrada (+{cantidad} {material.unidad} en stock).')
        except (InvalidOperation, ValueError):
            messages.error(request, 'Datos numéricos inválidos.')
    return redirect('crud_compras')


@login_required
def editar_compra(request, pk):
    compra = get_object_or_404(Compra, id=pk)
    if request.method == 'POST':
        try:
            with transaction.atomic():
                mat_anterior = compra.material
                cant_anterior = compra.cantidad

                mat_nueva = get_object_or_404(Material, id=request.POST.get('material'))
                proveedor = get_object_or_404(Proveedor, id=request.POST.get('proveedor'))
                cant_nueva = _parse_int(request.POST.get('cantidad'), 0)
                costo_unitario = _parse_decimal(request.POST.get('costo_unitario'))

                if cant_nueva <= 0:
                    messages.error(request, 'La cantidad debe ser mayor a 0.')
                    return redirect('crud_compras')

                if mat_anterior.id == mat_nueva.id:
                    mat_nueva.stockActual = max(0, mat_nueva.stockActual - cant_anterior + cant_nueva)
                    mat_nueva.costo_unidad = costo_unitario
                    mat_nueva.save(update_fields=['stockActual', 'costo_unidad'])
                else:
                    mat_anterior.stockActual = max(0, mat_anterior.stockActual - cant_anterior)
                    mat_anterior.save(update_fields=['stockActual'])
                    mat_nueva.stockActual += cant_nueva
                    mat_nueva.costo_unidad = costo_unitario
                    mat_nueva.save(update_fields=['stockActual', 'costo_unidad'])

                compra.material = mat_nueva
                compra.proveedor = proveedor
                compra.cantidad = cant_nueva
                compra.costo_unitario = costo_unitario
                compra.fecha_compra = _parse_dt(request.POST.get('fecha_compra'), compra.fecha_compra)
                compra.save()

            messages.success(request, 'Compra actualizada y stock ajustado.')
        except (InvalidOperation, ValueError):
            messages.error(request, 'Datos numéricos inválidos.')
    return redirect('crud_compras')


@login_required
def eliminar_compra(request, pk):
    if not _es_admin(request):
        return HttpResponseForbidden('Solo un administrador puede eliminar compras.')
    if request.method == 'POST':
        with transaction.atomic():
            compra = get_object_or_404(Compra, id=pk)
            mat = compra.material
            mat.stockActual = max(0, mat.stockActual - compra.cantidad)
            mat.save(update_fields=['stockActual'])
            compra.delete()
        messages.success(request, 'Compra eliminada y stock descontado.')
    return redirect('crud_compras')


# ==========================================
# 5. MATERIAL PROVEEDOR (compras.MaterialProveedor)
# ==========================================

@login_required
def crud_material_proveedor(request):
    query = request.GET.get('q', '').strip()
    registros = MaterialProveedor.objects.select_related('material', 'proveedor').all().order_by('material__nombre')
    if query:
        registros = registros.filter(
            Q(material__nombre__icontains=query) |
            Q(proveedor__nombre__icontains=query) |
            Q(proveedor__apellido__icontains=query) |
            Q(proveedor__cuit__icontains=query)
        )
    return render(request, 'crud/crud_material_proveedor.html', {
        'items': registros,
        'materiales': Material.objects.all().order_by('nombre'),
        'proveedores': Proveedor.objects.all().order_by('apellido', 'nombre'),
        'query': query,
        'es_admin': _es_admin(request),
    })


@login_required
def crear_material_proveedor(request):
    if request.method == 'POST':
        try:
            material = get_object_or_404(Material, id=request.POST.get('material'))
            proveedor = get_object_or_404(Proveedor, id=request.POST.get('proveedor'))
            precio = _parse_decimal(request.POST.get('precio_unitario'))

            if MaterialProveedor.objects.filter(material=material, proveedor=proveedor).exists():
                messages.error(request, 'Ese proveedor ya tiene un precio cargado para ese material.')
                return redirect('crud_material_proveedor')

            MaterialProveedor.objects.create(material=material, proveedor=proveedor, precio_unitario=precio)
            messages.success(request, 'Relación Material-Proveedor creada.')
        except (InvalidOperation, ValueError):
            messages.error(request, 'Precio inválido.')
    return redirect('crud_material_proveedor')


@login_required
def editar_material_proveedor(request, pk):
    reg = get_object_or_404(MaterialProveedor, id=pk)
    if request.method == 'POST':
        try:
            material = get_object_or_404(Material, id=request.POST.get('material'))
            proveedor = get_object_or_404(Proveedor, id=request.POST.get('proveedor'))
            if MaterialProveedor.objects.filter(material=material, proveedor=proveedor).exclude(id=reg.id).exists():
                messages.error(request, 'Ya existe esa combinación de material y proveedor.')
                return redirect('crud_material_proveedor')

            reg.material = material
            reg.proveedor = proveedor
            reg.precio_unitario = _parse_decimal(request.POST.get('precio_unitario'))
            reg.save()
            messages.success(request, 'Registro actualizado.')
        except (InvalidOperation, ValueError):
            messages.error(request, 'Precio inválido.')
    return redirect('crud_material_proveedor')


@login_required
def eliminar_material_proveedor(request, pk):
    if not _es_admin(request):
        return HttpResponseForbidden('Solo un administrador puede eliminar registros.')
    if request.method == 'POST':
        get_object_or_404(MaterialProveedor, id=pk).delete()
        messages.success(request, 'Registro eliminado.')
    return redirect('crud_material_proveedor')


# ==========================================
# 6. NOTIFICACIONES (compras.Notificacion)
# ==========================================

@login_required
def crud_notificaciones(request):
    query = request.GET.get('q', '').strip()
    notifs = Notificacion.objects.select_related('tarea', 'tarea__amortiguador').prefetch_related('materiales').all().order_by('-fecha_solicitud')
    if query:
        filtro = Q(tarea__amortiguador__nroSerieamortiguador__icontains=query) | Q(materiales__nombre__icontains=query)
        if query.isdigit():
            filtro |= Q(tarea__id=int(query))
        notifs = notifs.filter(filtro).distinct()

    for n in notifs:
        n.materiales_ids = ','.join(str(m.id) for m in n.materiales.all())
        n.materiales_nombres = ', '.join(m.nombre for m in n.materiales.all()) or '-'

    return render(request, 'crud/crud_notificaciones.html', {
        'items': notifs,
        'tareas': Tarea.objects.select_related('amortiguador').all().order_by('-id'),
        'materiales': Material.objects.all().order_by('nombre'),
        'query': query,
        'es_admin': _es_admin(request),
    })


@login_required
def crear_notificacion(request):
    if request.method == 'POST':
        tarea = get_object_or_404(Tarea, id=request.POST.get('tarea'))
        mat_ids = request.POST.getlist('materiales')
        if not mat_ids:
            messages.error(request, 'Seleccioná al menos un material.')
            return redirect('crud_notificaciones')

        notif = Notificacion.objects.create(
            tarea=tarea,
            fecha_solicitud=_parse_dt(request.POST.get('fecha_solicitud'), timezone.now()),
            resolved=bool(request.POST.get('resolved')),
        )
        notif.materiales.set(Material.objects.filter(id__in=mat_ids))
        messages.success(request, 'Notificación creada.')
    return redirect('crud_notificaciones')


@login_required
def editar_notificacion(request, pk):
    notif = get_object_or_404(Notificacion, id=pk)
    if request.method == 'POST':
        notif.tarea = get_object_or_404(Tarea, id=request.POST.get('tarea'))
        notif.fecha_solicitud = _parse_dt(request.POST.get('fecha_solicitud'), notif.fecha_solicitud)
        notif.resolved = bool(request.POST.get('resolved'))
        notif.save()
        mat_ids = request.POST.getlist('materiales')
        notif.materiales.set(Material.objects.filter(id__in=mat_ids))
        messages.success(request, 'Notificación actualizada.')
    return redirect('crud_notificaciones')


@login_required
def eliminar_notificacion(request, pk):
    if not _es_admin(request):
        return HttpResponseForbidden('Solo un administrador puede eliminar notificaciones.')
    if request.method == 'POST':
        get_object_or_404(Notificacion, id=pk).delete()
        messages.success(request, 'Notificación eliminada.')
    return redirect('crud_notificaciones')


# ==========================================
# 7. MATERIALES (inventario.Material)
# ==========================================

@login_required
def crud_materiales(request):
    query = request.GET.get('q', '').strip()
    materiales = Material.objects.all().order_by('nombre')
    if query:
        materiales = materiales.filter(
            Q(nombre__icontains=query) |
            Q(tipo__icontains=query) |
            Q(unidad__icontains=query)
        )
    return render(request, 'crud/crud_materiales.html', {
        'items': materiales,
        'query': query,
        'es_admin': _es_admin(request),
    })


@login_required
def crear_material(request):
    if request.method == 'POST':
        try:
            nombre = request.POST.get('nombre', '').strip()
            tipo = request.POST.get('tipo', '').strip()
            unidad = request.POST.get('unidad', '').strip()
            if not nombre or not tipo or not unidad:
                messages.error(request, 'Nombre, Tipo y Unidad son obligatorios.')
                return redirect('crud_materiales')

            costo = _parse_decimal(request.POST.get('costo_unidad'))
            precio = _parse_decimal(request.POST.get('precio_venta'))
            mat = Material.objects.create(
                nombre=nombre,
                tipo=tipo,
                unidad=unidad,
                costo_unidad=costo,
                precio_venta=precio,
                stockActual=_parse_int(request.POST.get('stockActual'), 0),
                stockMinimo=_parse_int(request.POST.get('stockMinimo'), 0),
                stockreservado=_parse_int(request.POST.get('stockreservado'), 0),
            )
            if precio > 0:
                HistoricoPrecioMaterial.objects.create(material=mat, precio_venta=precio)
            messages.success(request, f'Material "{mat.nombre}" creado.')
        except (InvalidOperation, ValueError):
            messages.error(request, 'Valores numéricos inválidos.')
    return redirect('crud_materiales')


@login_required
def editar_material(request, pk):
    mat = get_object_or_404(Material, id=pk)
    if request.method == 'POST':
        try:
            precio_anterior = mat.precio_venta
            nuevo_precio = _parse_decimal(request.POST.get('precio_venta'))

            mat.nombre = request.POST.get('nombre', '').strip()
            mat.tipo = request.POST.get('tipo', '').strip()
            mat.unidad = request.POST.get('unidad', '').strip()
            mat.costo_unidad = _parse_decimal(request.POST.get('costo_unidad'))
            mat.precio_venta = nuevo_precio
            mat.stockActual = _parse_int(request.POST.get('stockActual'), 0)
            mat.stockMinimo = _parse_int(request.POST.get('stockMinimo'), 0)
            mat.stockreservado = _parse_int(request.POST.get('stockreservado'), 0)
            mat.save()

            if nuevo_precio != precio_anterior:
                HistoricoPrecioMaterial.objects.create(material=mat, precio_venta=nuevo_precio)

            messages.success(request, f'Material "{mat.nombre}" actualizado.')
        except (InvalidOperation, ValueError):
            messages.error(request, 'Valores numéricos inválidos.')
    return redirect('crud_materiales')


@login_required
def eliminar_material(request, pk):
    if not _es_admin(request):
        return HttpResponseForbidden('Solo un administrador puede eliminar materiales.')
    if request.method == 'POST':
        mat = get_object_or_404(Material, id=pk)
        if mat.materialtarea_set.exists() or mat.materialfichaamortiguador_set.exists() or mat.compra_set.exists():
            messages.error(request, 'No se puede eliminar: el material está asociado a fichas, tareas o compras.')
            return redirect('crud_materiales')
        mat.delete()
        messages.success(request, 'Material eliminado.')
    return redirect('crud_materiales')


# ==========================================
# 8. HISTÓRICO PRECIOS (inventario.HistoricoPrecioMaterial)
# ==========================================

@login_required
def crud_historico_precios(request):
    query = request.GET.get('q', '').strip()
    registros = HistoricoPrecioMaterial.objects.select_related('material').all().order_by('-fecha_de_vigencia')
    if query:
        registros = registros.filter(Q(material__nombre__icontains=query))
    return render(request, 'crud/crud_historico_precios.html', {
        'items': registros,
        'materiales': Material.objects.all().order_by('nombre'),
        'query': query,
        'es_admin': _es_admin(request),
    })


@login_required
def crear_historico_precio(request):
    if request.method == 'POST':
        try:
            material = get_object_or_404(Material, id=request.POST.get('material'))
            precio = _parse_decimal(request.POST.get('precio_venta'))
            fecha = _parse_dt(request.POST.get('fecha_de_vigencia'), timezone.now())
            HistoricoPrecioMaterial.objects.create(material=material, precio_venta=precio, fecha_de_vigencia=fecha)
            material.precio_venta = precio
            material.save(update_fields=['precio_venta'])
            messages.success(request, 'Precio histórico registrado y actualizado en el material.')
        except (InvalidOperation, ValueError):
            messages.error(request, 'Precio inválido.')
    return redirect('crud_historico_precios')


@login_required
def editar_historico_precio(request, pk):
    reg = get_object_or_404(HistoricoPrecioMaterial, id=pk)
    if request.method == 'POST':
        try:
            reg.material = get_object_or_404(Material, id=request.POST.get('material'))
            reg.precio_venta = _parse_decimal(request.POST.get('precio_venta'))
            reg.fecha_de_vigencia = _parse_dt(request.POST.get('fecha_de_vigencia'), reg.fecha_de_vigencia)
            reg.save()
            messages.success(request, 'Registro histórico actualizado.')
        except (InvalidOperation, ValueError):
            messages.error(request, 'Precio inválido.')
    return redirect('crud_historico_precios')


@login_required
def eliminar_historico_precio(request, pk):
    if not _es_admin(request):
        return HttpResponseForbidden('Solo un administrador puede eliminar registros históricos.')
    if request.method == 'POST':
        get_object_or_404(HistoricoPrecioMaterial, id=pk).delete()
        messages.success(request, 'Registro histórico eliminado.')
    return redirect('crud_historico_precios')


# ==========================================
# 9. MATERIAL TAREA (inventario.MaterialTarea)
# ==========================================

@login_required
def crud_material_tarea(request):
    query = request.GET.get('q', '').strip()
    registros = MaterialTarea.objects.select_related('material', 'tarea', 'tarea__amortiguador').all().order_by('-id')
    if query:
        filtro = Q(material__nombre__icontains=query) | Q(tarea__amortiguador__nroSerieamortiguador__icontains=query)
        if query.isdigit():
            filtro |= Q(tarea__id=int(query))
        registros = registros.filter(filtro)
    return render(request, 'crud/crud_material_tarea.html', {
        'items': registros,
        'materiales': Material.objects.all().order_by('nombre'),
        'tareas': Tarea.objects.select_related('amortiguador').all().order_by('-id'),
        'query': query,
        'es_admin': _es_admin(request),
    })


@login_required
def crear_material_tarea(request):
    if request.method == 'POST':
        try:
            MaterialTarea.objects.create(
                material=get_object_or_404(Material, id=request.POST.get('material')),
                tarea=get_object_or_404(Tarea, id=request.POST.get('tarea')),
                stockrecomendado=_parse_int(request.POST.get('stockrecomendado'), 0),
                stockusado=_parse_int(request.POST.get('stockusado'), 0),
            )
            messages.success(request, 'Material asignado a la tarea.')
        except ValueError:
            messages.error(request, 'Cantidades inválidas.')
    return redirect('crud_material_tarea')


@login_required
def editar_material_tarea(request, pk):
    reg = get_object_or_404(MaterialTarea, id=pk)
    if request.method == 'POST':
        try:
            reg.material = get_object_or_404(Material, id=request.POST.get('material'))
            reg.tarea = get_object_or_404(Tarea, id=request.POST.get('tarea'))
            reg.stockrecomendado = _parse_int(request.POST.get('stockrecomendado'), 0)
            reg.stockusado = _parse_int(request.POST.get('stockusado'), 0)
            reg.save()
            messages.success(request, 'Asignación actualizada.')
        except ValueError:
            messages.error(request, 'Cantidades inválidas.')
    return redirect('crud_material_tarea')


@login_required
def eliminar_material_tarea(request, pk):
    if not _es_admin(request):
        return HttpResponseForbidden('Solo un administrador puede eliminar asignaciones.')
    if request.method == 'POST':
        get_object_or_404(MaterialTarea, id=pk).delete()
        messages.success(request, 'Asignación eliminada.')
    return redirect('crud_material_tarea')


# ==========================================
# 10. MATERIAL FICHA AMORTIGUADOR (inventario.MaterialFichaAmortiguador)
# ==========================================

@login_required
def crud_material_ficha(request):
    query = request.GET.get('q', '').strip()
    registros = MaterialFichaAmortiguador.objects.select_related('material', 'fichaamortiguador').all().order_by('fichaamortiguador__nroseriegenerico')
    if query:
        registros = registros.filter(
            Q(material__nombre__icontains=query) |
            Q(fichaamortiguador__nroseriegenerico__icontains=query) |
            Q(fichaamortiguador__nombregenerico__icontains=query)
        )
    return render(request, 'crud/crud_material_ficha.html', {
        'items': registros,
        'materiales': Material.objects.all().order_by('nombre'),
        'fichas': Fichaamortiguador.objects.all().order_by('nroseriegenerico'),
        'query': query,
        'es_admin': _es_admin(request),
    })


@login_required
def crear_material_ficha(request):
    if request.method == 'POST':
        try:
            MaterialFichaAmortiguador.objects.create(
                material=get_object_or_404(Material, id=request.POST.get('material')),
                fichaamortiguador=get_object_or_404(Fichaamortiguador, id=request.POST.get('fichaamortiguador')),
                cantidadrecomendada=_parse_int(request.POST.get('cantidadrecomendada'), 1),
            )
            messages.success(request, 'Material agregado a la ficha técnica.')
        except ValueError:
            messages.error(request, 'Cantidad inválida.')
    return redirect('crud_material_ficha')


@login_required
def editar_material_ficha(request, pk):
    reg = get_object_or_404(MaterialFichaAmortiguador, id=pk)
    if request.method == 'POST':
        try:
            reg.material = get_object_or_404(Material, id=request.POST.get('material'))
            reg.fichaamortiguador = get_object_or_404(Fichaamortiguador, id=request.POST.get('fichaamortiguador'))
            reg.cantidadrecomendada = _parse_int(request.POST.get('cantidadrecomendada'), 1)
            reg.save()
            messages.success(request, 'Receta de ficha actualizada.')
        except ValueError:
            messages.error(request, 'Cantidad inválida.')
    return redirect('crud_material_ficha')


@login_required
def eliminar_material_ficha(request, pk):
    if not _es_admin(request):
        return HttpResponseForbidden('Solo un administrador puede eliminar recetas de ficha.')
    if request.method == 'POST':
        get_object_or_404(MaterialFichaAmortiguador, id=pk).delete()
        messages.success(request, 'Registro eliminado.')
    return redirect('crud_material_ficha')


# ==========================================
# 11. OPERARIOS (personal.Operario)
# ==========================================

@login_required
def crud_operarios(request):
    query = request.GET.get('q', '').strip()
    operarios = Operario.objects.select_related('user').all().order_by('legajo')
    if query:
        filtro = Q(nombre__icontains=query) | Q(apellido__icontains=query) | Q(role__icontains=query) | Q(estado__icontains=query)
        if query.isdigit():
            filtro |= Q(legajo=int(query))
        operarios = operarios.filter(filtro)

    return render(request, 'crud/crud_operarios.html', {
        'items': operarios,
        'roles': Operario.ROLE_CHOICES,
        'query': query,
        'es_admin': _es_admin(request),
    })


@login_required
def crear_operario(request):
    if not _es_admin(request):
        return HttpResponseForbidden('Solo un administrador puede gestionar operarios.')
    if request.method == 'POST':
        try:
            legajo = _parse_int(request.POST.get('legajo'), 0)
            nombre = request.POST.get('nombre', '').strip()
            apellido = request.POST.get('apellido', '').strip()
            estado = request.POST.get('estado', 'activo').strip()
            role = request.POST.get('role', 'operario').strip()
            username = request.POST.get('username', '').strip()
            password = request.POST.get('password', '').strip()

            if not legajo or not nombre or not apellido:
                messages.error(request, 'Legajo, Nombre y Apellido son obligatorios.')
                return redirect('crud_operarios')

            if Operario.objects.filter(legajo=legajo).exists():
                messages.error(request, f'Ya existe un operario con el legajo {legajo}.')
                return redirect('crud_operarios')

            with transaction.atomic():
                django_user = None
                if username:
                    if User.objects.filter(username=username).exists():
                        messages.error(request, f'El usuario "{username}" ya existe.')
                        return redirect('crud_operarios')
                    django_user = User.objects.create_user(
                        username=username,
                        password=password or str(legajo),
                        first_name=nombre,
                        last_name=apellido,
                        is_staff=(role == 'administrador'),
                    )

                Operario.objects.create(
                    legajo=legajo,
                    nombre=nombre,
                    apellido=apellido,
                    estado=estado,
                    password=password,
                    user=django_user,
                    role=role,
                )
            messages.success(request, f'Operario {nombre} {apellido} creado.')
        except ValueError:
            messages.error(request, 'El legajo debe ser numérico.')
    return redirect('crud_operarios')


@login_required
def editar_operario(request, pk):
    if not _es_admin(request):
        return HttpResponseForbidden('Solo un administrador puede editar operarios.')
    op = get_object_or_404(Operario, id=pk)
    if request.method == 'POST':
        try:
            legajo = _parse_int(request.POST.get('legajo'), op.legajo)
            if Operario.objects.filter(legajo=legajo).exclude(id=op.id).exists():
                messages.error(request, f'Otro operario ya usa el legajo {legajo}.')
                return redirect('crud_operarios')

            nombre = request.POST.get('nombre', '').strip()
            apellido = request.POST.get('apellido', '').strip()
            estado = request.POST.get('estado', 'activo').strip()
            role = request.POST.get('role', 'operario').strip()
            username = request.POST.get('username', '').strip()
            password = request.POST.get('password', '').strip()

            with transaction.atomic():
                if op.user:
                    if username and User.objects.filter(username=username).exclude(id=op.user.id).exists():
                        messages.error(request, f'El usuario "{username}" ya está en uso.')
                        return redirect('crud_operarios')
                    if username:
                        op.user.username = username
                    op.user.first_name = nombre
                    op.user.last_name = apellido
                    op.user.is_staff = (role == 'administrador')
                    op.user.is_active = (estado == 'activo')
                    if password:
                        op.user.set_password(password)
                    op.user.save()
                elif username:
                    if User.objects.filter(username=username).exists():
                        messages.error(request, f'El usuario "{username}" ya está en uso.')
                        return redirect('crud_operarios')
                    op.user = User.objects.create_user(
                        username=username,
                        password=password or str(legajo),
                        first_name=nombre,
                        last_name=apellido,
                        is_staff=(role == 'administrador'),
                        is_active=(estado == 'activo'),
                    )

                op.legajo = legajo
                op.nombre = nombre
                op.apellido = apellido
                op.estado = estado
                op.role = role
                if password:
                    op.password = password
                op.save()

            messages.success(request, 'Operario actualizado.')
        except ValueError:
            messages.error(request, 'El legajo debe ser numérico.')
    return redirect('crud_operarios')


@login_required
def eliminar_operario(request, pk):
    if not _es_admin(request):
        return HttpResponseForbidden('Solo un administrador puede eliminar operarios.')
    if request.method == 'POST':
        op = get_object_or_404(Operario, id=pk)
        if op.tarea_set.exists():
            op.estado = 'inactivo'
            op.save(update_fields=['estado'])
            if op.user:
                op.user.is_active = False
                op.user.save(update_fields=['is_active'])
            messages.warning(request, 'El operario tiene tareas históricas, por lo que fue marcado como INACTIVO.')
        else:
            if op.user:
                op.user.delete()
            else:
                op.delete()
            messages.success(request, 'Operario eliminado.')
    return redirect('crud_operarios')


# ==========================================
# 12. AMORTIGUADORES (tecnico.Amortiguador)
# ==========================================

@login_required
def crud_amortiguadores(request):
    query = request.GET.get('q', '').strip()
    amortiguadores = Amortiguador.objects.select_related('fichaamortiguador').all().order_by('nroSerieamortiguador')
    if query:
        amortiguadores = amortiguadores.filter(
            Q(nroSerieamortiguador__icontains=query) |
            Q(fichaamortiguador__nroseriegenerico__icontains=query) |
            Q(fichaamortiguador__nombregenerico__icontains=query)
        )
    return render(request, 'crud/crud_amortiguadores.html', {
        'items': amortiguadores,
        'fichas': Fichaamortiguador.objects.all().order_by('nroseriegenerico'),
        'query': query,
        'es_admin': _es_admin(request),
    })


@login_required
def crear_amortiguador(request):
    if request.method == 'POST':
        serie = request.POST.get('nroSerieamortiguador', '').strip().upper()
        ficha = get_object_or_404(Fichaamortiguador, id=request.POST.get('fichaamortiguador'))
        if not serie:
            messages.error(request, 'El número de serie es obligatorio.')
            return redirect('crud_amortiguadores')
        if Amortiguador.objects.filter(nroSerieamortiguador__iexact=serie).exists():
            messages.error(request, f'Ya existe un amortiguador con serie {serie}.')
            return redirect('crud_amortiguadores')

        Amortiguador.objects.create(nroSerieamortiguador=serie, fichaamortiguador=ficha)
        messages.success(request, f'Amortiguador {serie} creado.')
    return redirect('crud_amortiguadores')


@login_required
def editar_amortiguador(request, pk):
    amort = get_object_or_404(Amortiguador, id=pk)
    if request.method == 'POST':
        serie = request.POST.get('nroSerieamortiguador', '').strip().upper()
        if Amortiguador.objects.filter(nroSerieamortiguador__iexact=serie).exclude(id=amort.id).exists():
            messages.error(request, f'Otro amortiguador ya usa la serie {serie}.')
            return redirect('crud_amortiguadores')

        amort.nroSerieamortiguador = serie
        amort.fichaamortiguador = get_object_or_404(Fichaamortiguador, id=request.POST.get('fichaamortiguador'))
        amort.save()
        messages.success(request, 'Amortiguador actualizado.')
    return redirect('crud_amortiguadores')


@login_required
def eliminar_amortiguador(request, pk):
    if not _es_admin(request):
        return HttpResponseForbidden('Solo un administrador puede eliminar amortiguadores.')
    if request.method == 'POST':
        amort = get_object_or_404(Amortiguador, id=pk)
        if amort.tarea_set.exists():
            messages.error(request, 'No se puede eliminar: posee tareas asociadas en el historial.')
            return redirect('crud_amortiguadores')
        amort.delete()
        messages.success(request, 'Amortiguador eliminado.')
    return redirect('crud_amortiguadores')


# ==========================================
# 13. TAREAS (tecnico.Tarea)
# ==========================================

ESTADOS_TAREA = ['pendiente', 'en proceso', 'no revisada', 'por reparar', 'en reparacion', 'finalizada', 'cancelada']
TIPOS_TAREA = ['revision', 'reparacion']


@login_required
def crud_tareas(request):
    query = request.GET.get('q', '').strip()
    tareas = Tarea.objects.select_related('pedido', 'operario', 'amortiguador').all().order_by('-id')
    if query:
        filtro = (
            Q(estado__icontains=query) |
            Q(tipoTarea__icontains=query) |
            Q(amortiguador__nroSerieamortiguador__icontains=query) |
            Q(operario__nombre__icontains=query) |
            Q(operario__apellido__icontains=query)
        )
        if query.isdigit():
            filtro |= Q(id=int(query)) | Q(pedido__id=int(query))
        tareas = tareas.filter(filtro)

    return render(request, 'crud/crud_tareas.html', {
        'items': tareas,
        'pedidos': Pedido.objects.select_related('cliente').all().order_by('-id'),
        'operarios': Operario.objects.filter(estado='activo').order_by('apellido', 'nombre'),
        'amortiguadores': Amortiguador.objects.all().order_by('nroSerieamortiguador'),
        'estados': ESTADOS_TAREA,
        'tipos': TIPOS_TAREA,
        'query': query,
        'es_admin': _es_admin(request),
    })


@login_required
def crear_tarea_crud(request):
    if request.method == 'POST':
        Tarea.objects.create(
            pedido=get_object_or_404(Pedido, id=request.POST.get('pedido')),
            operario=get_object_or_404(Operario, id=request.POST.get('operario')),
            amortiguador=get_object_or_404(Amortiguador, id=request.POST.get('amortiguador')),
            estado=request.POST.get('estado', 'pendiente').strip(),
            tipoTarea=request.POST.get('tipoTarea', 'revision').strip(),
            fechaAsignacion=_parse_dt(request.POST.get('fechaAsignacion'), timezone.now()),
            fechaLimite=_parse_dt(request.POST.get('fechaLimite')),
            fecha_inicio_reparacion=_parse_dt(request.POST.get('fecha_inicio_reparacion')),
            fecha_finalizacion=_parse_dt(request.POST.get('fecha_finalizacion')),
            devuelta=bool(request.POST.get('devuelta')),
            fecha_ultimo_cambio=timezone.now(),
        )
        messages.success(request, 'Tarea creada correctamente.')
    return redirect('crud_tareas')


@login_required
def editar_tarea_crud(request, pk):
    tarea = get_object_or_404(Tarea, id=pk)
    if request.method == 'POST':
        tarea.pedido = get_object_or_404(Pedido, id=request.POST.get('pedido'))
        tarea.operario = get_object_or_404(Operario, id=request.POST.get('operario'))
        tarea.amortiguador = get_object_or_404(Amortiguador, id=request.POST.get('amortiguador'))
        tarea.estado = request.POST.get('estado', tarea.estado).strip()
        tarea.tipoTarea = request.POST.get('tipoTarea', tarea.tipoTarea).strip()
        tarea.fechaAsignacion = _parse_dt(request.POST.get('fechaAsignacion'), tarea.fechaAsignacion)
        tarea.fechaLimite = _parse_dt(request.POST.get('fechaLimite'))
        tarea.fecha_inicio_reparacion = _parse_dt(request.POST.get('fecha_inicio_reparacion'))
        tarea.fecha_finalizacion = _parse_dt(request.POST.get('fecha_finalizacion'))
        tarea.devuelta = bool(request.POST.get('devuelta'))
        tarea.fecha_ultimo_cambio = timezone.now()
        tarea.save()
        messages.success(request, f'Tarea #{tarea.id} actualizada.')
    return redirect('crud_tareas')


@login_required
def eliminar_tarea_crud(request, pk):
    if not _es_admin(request):
        return HttpResponseForbidden('Solo un administrador puede eliminar tareas.')
    if request.method == 'POST':
        get_object_or_404(Tarea, id=pk).delete()
        messages.success(request, f'Tarea #{pk} eliminada.')
    return redirect('crud_tareas')


# ==========================================
# 14. HISTORIAL REVISIÓN TAREA (tecnico.HistorialRevisionTarea)
# ==========================================

@login_required
def crud_historial_revisiones(request):
    query = request.GET.get('q', '').strip()
    revisiones = HistorialRevisionTarea.objects.select_related('tarea', 'tarea__amortiguador', 'usuario').all().order_by('-fecha')
    if query:
        filtro = (
            Q(accion__icontains=query) |
            Q(motivo__icontains=query) |
            Q(usuario__nombre__icontains=query) |
            Q(usuario__apellido__icontains=query) |
            Q(tarea__amortiguador__nroSerieamortiguador__icontains=query)
        )
        if query.isdigit():
            filtro |= Q(tarea__id=int(query))
        revisiones = revisiones.filter(filtro)

    return render(request, 'crud/crud_historial_revisiones.html', {
        'items': revisiones,
        'tareas': Tarea.objects.select_related('amortiguador').all().order_by('-id'),
        'operarios': Operario.objects.all().order_by('apellido', 'nombre'),
        'acciones': HistorialRevisionTarea.ACCION_CHOICES,
        'query': query,
        'es_admin': _es_admin(request),
    })


@login_required
def crear_historial_revision(request):
    if request.method == 'POST':
        usuario_id = request.POST.get('usuario')
        usuario = get_object_or_404(Operario, id=usuario_id) if usuario_id else None
        HistorialRevisionTarea.objects.create(
            tarea=get_object_or_404(Tarea, id=request.POST.get('tarea')),
            usuario=usuario,
            fecha=_parse_dt(request.POST.get('fecha'), timezone.now()),
            accion=request.POST.get('accion', 'aprobada'),
            motivo=request.POST.get('motivo', '').strip(),
        )
        messages.success(request, 'Registro de revisión creado.')
    return redirect('crud_historial_revisiones')


@login_required
def editar_historial_revision(request, pk):
    rev = get_object_or_404(HistorialRevisionTarea, id=pk)
    if request.method == 'POST':
        usuario_id = request.POST.get('usuario')
        rev.tarea = get_object_or_404(Tarea, id=request.POST.get('tarea'))
        rev.usuario = get_object_or_404(Operario, id=usuario_id) if usuario_id else None
        rev.fecha = _parse_dt(request.POST.get('fecha'), rev.fecha)
        rev.accion = request.POST.get('accion', rev.accion)
        rev.motivo = request.POST.get('motivo', '').strip()
        rev.save()
        messages.success(request, 'Registro de revisión actualizado.')
    return redirect('crud_historial_revisiones')


@login_required
def eliminar_historial_revision(request, pk):
    if not _es_admin(request):
        return HttpResponseForbidden('Solo un administrador puede eliminar historial de revisiones.')
    if request.method == 'POST':
        get_object_or_404(HistorialRevisionTarea, id=pk).delete()
        messages.success(request, 'Registro eliminado.')
    return redirect('crud_historial_revisiones')


# ==========================================
# 15. OBSERVACIONES (tecnico.Observacion)
# ==========================================

@login_required
def crud_observaciones(request):
    query = request.GET.get('q', '').strip()
    observaciones = Observacion.objects.select_related('tarea', 'amortiguador').all().order_by('-fecha')
    if query:
        filtro = (
            Q(amortiguador__nroSerieamortiguador__icontains=query) |
            Q(sugerencia_tecnica__icontains=query) |
            Q(detalle_operario__icontains=query) |
            Q(comentariofinal__icontains=query)
        )
        if query.isdigit():
            filtro |= Q(tarea__id=int(query))
        observaciones = observaciones.filter(filtro)

    return render(request, 'crud/crud_observaciones.html', {
        'items': observaciones,
        'tareas': Tarea.objects.select_related('amortiguador').all().order_by('-id'),
        'amortiguadores': Amortiguador.objects.all().order_by('nroSerieamortiguador'),
        'query': query,
        'es_admin': _es_admin(request),
    })


@login_required
def crear_observacion(request):
    if request.method == 'POST':
        try:
            tarea_id = request.POST.get('tarea')
            Observacion.objects.create(
                tarea=get_object_or_404(Tarea, id=tarea_id) if tarea_id else None,
                amortiguador=get_object_or_404(Amortiguador, id=request.POST.get('amortiguador')),
                fecha=_parse_dt(request.POST.get('fecha'), timezone.now()),
                sugerencia_tecnica=request.POST.get('sugerencia_tecnica', 'Sin definir').strip() or 'Sin definir',
                valor_diagrama=_parse_decimal(request.POST.get('valor_diagrama'), allow_none=True),
                valor_diagrama_final=_parse_decimal(request.POST.get('valor_diagrama_final'), allow_none=True),
                detalle_operario=request.POST.get('detalle_operario', '').strip(),
                detalle_autogenerado=request.POST.get('detalle_autogenerado', '').strip(),
                comentariofinal=request.POST.get('comentariofinal', '').strip(),
            )
            messages.success(request, 'Observación creada correctamente.')
        except (InvalidOperation, ValueError):
            messages.error(request, 'Valores de diagrama inválidos.')
    return redirect('crud_observaciones')


@login_required
def editar_observacion(request, pk):
    obs = get_object_or_404(Observacion, id=pk)
    if request.method == 'POST':
        try:
            tarea_id = request.POST.get('tarea')
            obs.tarea = get_object_or_404(Tarea, id=tarea_id) if tarea_id else None
            obs.amortiguador = get_object_or_404(Amortiguador, id=request.POST.get('amortiguador'))
            obs.fecha = _parse_dt(request.POST.get('fecha'), obs.fecha)
            obs.sugerencia_tecnica = request.POST.get('sugerencia_tecnica', 'Sin definir').strip() or 'Sin definir'
            obs.valor_diagrama = _parse_decimal(request.POST.get('valor_diagrama'), allow_none=True)
            obs.valor_diagrama_final = _parse_decimal(request.POST.get('valor_diagrama_final'), allow_none=True)
            obs.detalle_operario = request.POST.get('detalle_operario', '').strip()
            obs.detalle_autogenerado = request.POST.get('detalle_autogenerado', '').strip()
            obs.comentariofinal = request.POST.get('comentariofinal', '').strip()
            obs.save()
            messages.success(request, 'Observación actualizada.')
        except (InvalidOperation, ValueError):
            messages.error(request, 'Valores de diagrama inválidos.')
    return redirect('crud_observaciones')


@login_required
def eliminar_observacion(request, pk):
    if not _es_admin(request):
        return HttpResponseForbidden('Solo un administrador puede eliminar observaciones.')
    if request.method == 'POST':
        get_object_or_404(Observacion, id=pk).delete()
        messages.success(request, 'Observación eliminada.')
    return redirect('crud_observaciones')