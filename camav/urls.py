"""
URL configuration for camav project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
from amortiguador import views , views_crud

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', views.home, name='home'),
    path('createpedido/', views.createpedido, name='createpedido'),
    path('detalle_pedido/<int:pedido_id>/', views.detalle_pedido, name='detalle_pedido'),
    path('create_tarea/<int:pedido_id>/', views.create_tarea, name='create_tarea'),
    path('paneltareas/', views.paneltareas, name='paneltareas'),
    path('detalle_tarea/<int:tarea_id>/', views.detalle_tarea, name='detalle_tarea'),
   

    path('tarea/<int:tarea_id>/observacion/', views.crear_o_editar_observacion, name='crear_o_editar_observacion'),
    path('inventario/', views.control_inventario, name='control_inventario'),
    path('inventario/material/<int:material_id>/', views.detalle_material, name='detalle_material'),
    path('inventario/buscar-proveedor/', views.buscar_proveedor_api, name='buscar_proveedor_api'),
    path('inventario/informe-stock/', views.informe_stock_minimo, name='informe_stock'),
    path('inventario/generar-pdf-stock/', views.generar_pdf_stock, name='generar_pdf_stock'),


    path('fichas/', views.lista_fichas, name='lista_fichas'),
    path('fichas/<int:ficha_id>/', views.detalle_ficha, name='detalle_ficha'),

    path('operarios/', views.lista_operarios, name='lista_operarios'),
    path('operarios/<int:operario_id>/', views.detalle_operario, name='detalle_operario'),
    path('operarios/<int:operario_id>/editar/', views.editar_operario, name='editar_operario'),
    path('operarios/crear/', views.crear_operario, name='crear_operario'),

    path('clientes/', views.lista_clientes, name='lista_clientes'),
    path('clientes/<int:cliente_id>/', views.detalle_cliente, name='detalle_cliente'),

    path('listapedidos/', views.listapedidos, name='listapedidos'),
    path('panel_notificaciones/', views.panel_notificaciones, name='panel_notificaciones'),
    path('historial_amortiguador/<int:tarea_id>/', views.historial_amortiguador, name='historial_amortiguador'),
    path('descargar_comprobante/<int:pedido_id>/', views.descargar_comprobante, name='descargar_comprobante'),
    path('login/', views.login_view, name='login'),
    # auth
    path('accounts/', include('django.contrib.auth.urls')),
    path('pedido/crear/', views.crear_pedido_dinamico, name='crear_pedido_dinamico'),
    path('pedido/crear/<int:pedido_id>/', views.crear_pedido_dinamico, name='crear_pedido_dinamico_con_id'),
    path('gestion/', views_crud.panel_crud, name='panel_crud'),

    # Pedidos
    path('gestion/pedidos/', views_crud.crud_pedidos, name='crud_pedidos'),
    path('gestion/pedidos/crear/', views_crud.crear_pedido_crud, name='crear_pedido_crud'),
    path('gestion/pedidos/<int:pk>/editar/', views_crud.editar_pedido_crud, name='editar_pedido_crud'),
    path('gestion/pedidos/<int:pk>/eliminar/', views_crud.eliminar_pedido_crud, name='eliminar_pedido_crud'),

    # Comprobantes
    path('gestion/comprobantes/', views_crud.crud_comprobantes, name='crud_comprobantes'),
    path('gestion/comprobantes/crear/', views_crud.crear_comprobante, name='crear_comprobante'),
    path('gestion/comprobantes/<int:pk>/editar/', views_crud.editar_comprobante, name='editar_comprobante'),
    path('gestion/comprobantes/<int:pk>/eliminar/', views_crud.eliminar_comprobante, name='eliminar_comprobante'),

    # Proveedores
    path('gestion/proveedores/', views_crud.crud_proveedores, name='crud_proveedores'),
    path('gestion/proveedores/crear/', views_crud.crear_proveedor, name='crear_proveedor'),
    path('gestion/proveedores/<int:pk>/editar/', views_crud.editar_proveedor, name='editar_proveedor'),
    path('gestion/proveedores/<int:pk>/eliminar/', views_crud.eliminar_proveedor, name='eliminar_proveedor'),

    # Compras
    path('gestion/compras/', views_crud.crud_compras, name='crud_compras'),
    path('gestion/compras/crear/', views_crud.crear_compra, name='crear_compra'),
    path('gestion/compras/<int:pk>/editar/', views_crud.editar_compra, name='editar_compra'),
    path('gestion/compras/<int:pk>/eliminar/', views_crud.eliminar_compra, name='eliminar_compra'),

    # Material-Proveedor
    path('gestion/material-proveedor/', views_crud.crud_material_proveedor, name='crud_material_proveedor'),
    path('gestion/material-proveedor/crear/', views_crud.crear_material_proveedor, name='crear_material_proveedor'),
    path('gestion/material-proveedor/<int:pk>/editar/', views_crud.editar_material_proveedor, name='editar_material_proveedor'),
    path('gestion/material-proveedor/<int:pk>/eliminar/', views_crud.eliminar_material_proveedor, name='eliminar_material_proveedor'),

    # Notificaciones
    path('gestion/notificaciones/', views_crud.crud_notificaciones, name='crud_notificaciones'),
    path('gestion/notificaciones/crear/', views_crud.crear_notificacion, name='crear_notificacion'),
    path('gestion/notificaciones/<int:pk>/editar/', views_crud.editar_notificacion, name='editar_notificacion'),
    path('gestion/notificaciones/<int:pk>/eliminar/', views_crud.eliminar_notificacion, name='eliminar_notificacion'),

    # Materiales
    path('gestion/materiales/', views_crud.crud_materiales, name='crud_materiales'),
    path('gestion/materiales/crear/', views_crud.crear_material, name='crear_material'),
    path('gestion/materiales/<int:pk>/editar/', views_crud.editar_material, name='editar_material'),
    path('gestion/materiales/<int:pk>/eliminar/', views_crud.eliminar_material, name='eliminar_material'),

    # Histórico Precios Material
    path('gestion/historico-precios/', views_crud.crud_historico_precios, name='crud_historico_precios'),
    path('gestion/historico-precios/crear/', views_crud.crear_historico_precio, name='crear_historico_precio'),
    path('gestion/historico-precios/<int:pk>/editar/', views_crud.editar_historico_precio, name='editar_historico_precio'),
    path('gestion/historico-precios/<int:pk>/eliminar/', views_crud.eliminar_historico_precio, name='eliminar_historico_precio'),

    # Material-Tarea
    path('gestion/material-tarea/', views_crud.crud_material_tarea, name='crud_material_tarea'),
    path('gestion/material-tarea/crear/', views_crud.crear_material_tarea, name='crear_material_tarea'),
    path('gestion/material-tarea/<int:pk>/editar/', views_crud.editar_material_tarea, name='editar_material_tarea'),
    path('gestion/material-tarea/<int:pk>/eliminar/', views_crud.eliminar_material_tarea, name='eliminar_material_tarea'),

    # Material-Ficha Amortiguador
    path('gestion/material-ficha/', views_crud.crud_material_ficha, name='crud_material_ficha'),
    path('gestion/material-ficha/crear/', views_crud.crear_material_ficha, name='crear_material_ficha'),
    path('gestion/material-ficha/<int:pk>/editar/', views_crud.editar_material_ficha, name='editar_material_ficha'),
    path('gestion/material-ficha/<int:pk>/eliminar/', views_crud.eliminar_material_ficha, name='eliminar_material_ficha'),

    # Operarios
    path('gestion/operarios/', views_crud.crud_operarios, name='crud_operarios'),
    path('gestion/operarios/crear/', views_crud.crear_operario, name='crear_operario'),
    path('gestion/operarios/<int:pk>/editar/', views_crud.editar_operario, name='editar_operario'),
    path('gestion/operarios/<int:pk>/eliminar/', views_crud.eliminar_operario, name='eliminar_operario'),

    # Amortiguadores
    path('gestion/amortiguadores/', views_crud.crud_amortiguadores, name='crud_amortiguadores'),
    path('gestion/amortiguadores/crear/', views_crud.crear_amortiguador, name='crear_amortiguador'),
    path('gestion/amortiguadores/<int:pk>/editar/', views_crud.editar_amortiguador, name='editar_amortiguador'),
    path('gestion/amortiguadores/<int:pk>/eliminar/', views_crud.eliminar_amortiguador, name='eliminar_amortiguador'),

    # Tareas
    path('gestion/tareas/', views_crud.crud_tareas, name='crud_tareas'),
    path('gestion/tareas/crear/', views_crud.crear_tarea_crud, name='crear_tarea_crud'),
    path('gestion/tareas/<int:pk>/editar/', views_crud.editar_tarea_crud, name='editar_tarea_crud'),
    path('gestion/tareas/<int:pk>/eliminar/', views_crud.eliminar_tarea_crud, name='eliminar_tarea_crud'),

    # Historial Revisiones Tarea
    path('gestion/historial-revisiones/', views_crud.crud_historial_revisiones, name='crud_historial_revisiones'),
    path('gestion/historial-revisiones/crear/', views_crud.crear_historial_revision, name='crear_historial_revision'),
    path('gestion/historial-revisiones/<int:pk>/editar/', views_crud.editar_historial_revision, name='editar_historial_revision'),
    path('gestion/historial-revisiones/<int:pk>/eliminar/', views_crud.eliminar_historial_revision, name='eliminar_historial_revision'),

    # Observaciones
    path('gestion/observaciones/', views_crud.crud_observaciones, name='crud_observaciones'),
    path('gestion/observaciones/crear/', views_crud.crear_observacion, name='crear_observacion'),
    path('gestion/observaciones/<int:pk>/editar/', views_crud.editar_observacion, name='editar_observacion'),
    path('gestion/observaciones/<int:pk>/eliminar/', views_crud.eliminar_observacion, name='eliminar_observacion'),

]

