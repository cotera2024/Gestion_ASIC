# Guía de administración del centro

Lo básico para levantar, configurar y llevar ASIC en el día a día dentro de un CDI.

## Primer arranque

Arranca el sistema desde su carpeta con `HOSPITAL_OFFLINE.sh` en Linux, `HOSPITAL_OFFLINE.bat` en Windows o el acceso `Sistema ASIC`.

La primera vez sale un asistente gráfico que revisa la PC, te deja elegir el perfil (normal en red local u óptimo para una sola PC) y genera las claves internas. Cuando termine, abre `http://127.0.0.1:8000` en el navegador del **mismo servidor** y registra el primer administrador en `/adminsignup/`. Por seguridad, esa ruta no abre desde otros equipos de la red.

Antes de hacer más nada, descarga la llave de rescate `.key` y guarda una copia fuera de esa computadora (pendrive, otro equipo o nube) junto con el archivo `django_app/.env`. Si el disco falla y no tienes ese `.env`, no hay forma de descifrar los datos personales ni restaurar respaldos viejos.

| Inicio de sesión | Recuperación con `.key` | Preguntas de seguridad |
| :---: | :---: | :---: |
| ![Inicio de sesión](../capturas/acceso/login.webp) | ![Recuperar con llave](../capturas/acceso/recuperar_llave.webp) | ![Recuperar con preguntas](../capturas/acceso/recuperar_preguntas.webp) |

## Configuración inicial

Si vas a arrancar un centro desde cero, este orden te ahorra retrabajo:

1. Entra a `/configurar-plantel/` y carga nombre del centro, RIF, dirección, firmas, logos y sello oficial.
2. En `/admin-sistema/` define grados de instrucción, cargos (con sueldo de referencia si aplica) y funciones.
3. Si quieres cambiar colores o la portada pública, eso está en `/personalizacion/`.
4. Crea las cuentas de `Supervisor` en `/panel_supervisores/` para quienes solo necesitan consultar, emitir constancias, ver biblioteca, reportes y correo, sin permisos para borrar ni tocar ajustes delicados.
5. Correo SMTP y asistente de consultas (en línea o local) se configuran en `/ajustes/servicios/` si el centro los va a usar.

| Menú de ajustes | Datos del plantel | Catálogos |
| :---: | :---: | :---: |
| ![Menú de ajustes](../capturas/ajustes/menu_ajustes.webp) | ![Configurar plantel](../capturas/ajustes/configurar_plantel.webp) | ![Catálogos y estructura](../capturas/ajustes/catalogos_estructura.webp) |

| Personalización | Supervisores |
| :---: | :---: |
| ![Personalización](../capturas/ajustes/personalizacion.webp) | ![Panel de supervisores](../capturas/ajustes/panel_supervisores.webp) |

## En el día a día

El registro de personal se hace en `/trabajadores/registrar/`. Cuando alguien cambia de estatus (activo, reposo, jubilado, etc.) se actualiza ahí mismo, y los soportes digitalizados se suben en `/expedientes/trabajador/<id>/`.

Las constancias internas salen desde `/submenu/`. El portal público (`/publico/constancia-trabajo/`, `/publico/aceptacion/`, `/publico/ubicacion/`) solo atiende personal activo o en reposo.

Los formularios y encuestas viven en `/planillas/`, y los documentos internos en `/biblioteca/`. Para alertas automáticas, configúralas en `/configuracion-notificaciones/` y revísalas en `/notificaciones/`. Si toca revisar intentos fallidos, desbloquear IPs o usuarios o bajar la bitácora a Excel, ve a `/monitor-seguridad/`.

| Registro de personal | Listado de activos | Constancias internas |
| :---: | :---: | :---: |
| ![Registrar trabajador](../capturas/personal/registrar_trabajador.webp) | ![Listado de activos](../capturas/personal/listar_activos.webp) | ![Submenú de constancias](../capturas/constancias/submenu.webp) |

| Planillas dinámicas | Biblioteca documental | Monitor de seguridad |
| :---: | :---: | :---: |
| ![Planillas dinámicas](../capturas/planillas/planillas_completas.webp) | ![Biblioteca](../capturas/biblioteca/biblioteca.webp) | ![Monitor de seguridad](../capturas/seguridad/monitor_seguridad.webp) |

## Respaldos

Las rutas `/respaldos/local/`, `/monitor-respaldos/` y `/respaldos/` solo funcionan desde la PC servidor con cuenta `ADMIN`.

Deja activos los respaldos automáticos diarios en `/monitor-respaldos/` y, de vez en cuando, copia los `.zip` de `DataBase/backups_automaticos/` a un pendrive o a Google Drive. Si pierdes la clave y no hay correo configurado, todavía puedes entrar usando `/recuperar-llave/` (con el archivo `.key`) o `/recuperar-preguntas/`.

Si toca restaurar a mano por consola en una emergencia, sigue [MANUAL_RESTAURACION_SISTEMA.md](../arquitectura/MANUAL_RESTAURACION_SISTEMA.md).

| Respaldo local | Respaldos automáticos | Google Drive |
| :---: | :---: | :---: |
| ![Respaldo local](../capturas/respaldos/respaldo_local.webp) | ![Monitor de respaldos](../capturas/respaldos/monitor_respaldos.webp) | ![Respaldo en la nube](../capturas/respaldos/respaldo_nube.webp) |

## Conectar teléfonos y otras PCs

Desde el panel de escritorio activa el modo centralizado/multiusuario y luego abre `/app/` en el servidor. Ahí salen el código QR para la app Android y los conectores de Windows y Linux.

![Portal de descarga ASIC App y conectores](../capturas/publico/descarga_app.webp)

Ojo si los teléfonos no encuentran el servidor:
- Algunos routers traen activado *AP Isolation / Client Isolation*. Apágalo o mete la IP manual en la app Android.
- En Windows, el antivirus o el firewall suelen frenar el conector `.exe` o los puertos `50505` y `8443`. Añade la carpeta del sistema a las excepciones y vuelve a probar.
