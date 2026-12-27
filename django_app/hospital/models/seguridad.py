from django.contrib.auth.models import User
from django.db import models
from django.db.models import Q


class RegistroSeguridad(models.Model):
    SEVERIDADES = [
        ("INFO", "Informativo"),
        ("WARNING", "Advertencia"),
        ("CRITICAL", "Crítico"),
    ]

    MODULOS = [
        ("auth", "Inicio de Sesión y Cuentas"),
        ("personal", "Registro de Trabajadores"),
        ("expedientes", "Expedientes Digitales"),
        ("bunker", "Copias de Seguridad"),
        ("sistema", "Ajustes del Sistema"),
        ("amenaza", "Alertas y Seguridad"),
    ]

    fecha_hora = models.DateTimeField(auto_now_add=True, db_index=True)
    usuario = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="registros_seguridad")
    usuario_str = models.CharField(max_length=150, blank=True, db_index=True)
    ip_address = models.CharField(max_length=45, db_index=True)
    user_agent = models.CharField(max_length=255, blank=True)
    modulo = models.CharField(max_length=30, choices=MODULOS, default="auth", db_index=True)
    severidad = models.CharField(max_length=15, choices=SEVERIDADES, default="INFO", db_index=True)
    accion = models.CharField(max_length=80, db_index=True)
    descripcion = models.TextField()
    detalles = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-fecha_hora"]
        indexes = [
            models.Index(fields=["-fecha_hora", "severidad"]),
            models.Index(fields=["modulo", "-fecha_hora"]),
        ]
        constraints = [
            models.CheckConstraint(
                check=Q(severidad__in=["INFO", "WARNING", "CRITICAL"]),
                name="chk_seguridad_severidad"
            ),
            models.CheckConstraint(
                check=Q(modulo__in=["auth", "personal", "expedientes", "bunker", "sistema", "amenaza"]),
                name="chk_seguridad_modulo"
            ),
        ]
        verbose_name = "Registro de Seguridad"
        verbose_name_plural = "Registros de Seguridad"

    @property
    def accion_legible(self):
        MAPA_ACCIONES = {
            "LOGIN_EXITOSO": "Inicio de Sesión",
            "LOGIN_FALLIDO": "Intento Fallido de Acceso",
            "LOGOUT": "Cierre de Sesión",
            "ACCESO_DENEGADO": "Permiso Denegado",
            "ACCESO_PROHIBIDO_403": "Acceso Prohibido (403)",
            "CAMBIO_ESTATUS_PERSONAL": "Cambio de Estatus de Personal",
            "REGISTRO_TRABAJADOR": "Registro de Nuevo Trabajador",
            "MODIFICACION_TRABAJADOR": "Modificación de Trabajador",
            "PATRON_MALICIOSO_DETECTADO": "Patrón Sospechoso Bloqueado",
            "FUERZA_BRUTA_DETECTADA": "Equipo Bloqueado (Múltiples Fallos)",
            "FUERZA_BRUTA_ADMIN": "Equipo/Admin Bloqueado por Intentos Fallidos",
            "FUERZA_BRUTA_SUPERVISOR": "Supervisor Bloqueado por Intentos Fallidos",
            "FUERZA_BRUTA_PREGUNTAS": "Bloqueo por Fallos en Preguntas de Seguridad",
            "ESCANEO_RUTAS_DETECTADO": "Escaneo de Rutas Detectado",
            "EXFILTRACION_SOSPECHOSA": "Descarga Inusual de Expedientes",
            "RESPALDO_ELIMINADO": "Copia de Seguridad Eliminada",
            "RESPALDO_DESCARGADO": "Copia de Seguridad Descargada",
            "RESTAURACION_SISTEMA": "Restauración del Sistema",
            "IP_DESBLOQUEADA_MANUAL": "Desbloqueo Manual de Acceso",
            "BITACORA_VACIADA": "Historial de Registros Vaciado",
            "AUDITORIA_EXPORTADA": "Exportación de Bitácora a Excel",
            "CONFIG_IA_ACTUALIZADA": "Configuración de Asistente IA Actualizada",
            "CONFIG_CORREO_ACTUALIZADA": "Configuración de Correo Actualizada",
            "CORREO_ENVIADO": "Correo Institucional Enviado",
            "CLAVE_CAMBIADA": "Cambio de Contraseña de Administrador",
            "SUPERVISOR_ESTADO_CAMBIADO": "Cambio de Estado de Supervisor",
            "SUPERVISOR_CLAVE_RESTABLECIDA": "Restablecimiento de Clave de Supervisor",
            "NAVEGACION_SECCION": "Ingreso a Sección",
            "NAVEGACION_SISTEMA": "Navegación / Consulta",
            "ACCESO_MODULO": "Acceso a Módulo",
            "CREACION_SUPERVISOR": "Creación de Supervisor",
            "ELIMINACION_SUPERVISOR": "Eliminación de Supervisor",
            "BUSQUEDA_PERSONAL": "Búsqueda de Personal",
            "REGISTRO_DATOS": "Registro de Información",
            "MODIFICACION_DATOS": "Modificación de Información",
            "ELIMINACION_REGISTRO": "Eliminación de Registro",
            "EXPORTACION_DATOS": "Exportación de Datos",
            "OPERACION_SISTEMA": "Operación del Sistema",
            "ENVIO_CORREO": "Envío de Mensaje / Correo",
            "AJUSTE_SUELDOS": "Asignación Masiva de Sueldos",
            "CONSULTA_EXPEDIENTE": "Consulta de Expediente",
            "INTERACCION_NOTICIA": "Reacción en Noticia",
            "CONFIGURACION_SISTEMA": "Configuración del Sistema",
            "RESPALDO_SISTEMA": "Copia de Seguridad",
        }
        return MAPA_ACCIONES.get(self.accion, self.accion.replace("_", " ").title())

    @property
    def parsed_ua(self):
        if not hasattr(self, "_cached_parsed_ua"):
            ua = (self.user_agent or "").strip()
            if ua:
                try:
                    import user_agents
                    self._cached_parsed_ua = user_agents.parse(ua)
                except Exception:
                    self._cached_parsed_ua = None
            else:
                self._cached_parsed_ua = None
        return self._cached_parsed_ua

    @property
    def tipo_dispositivo(self):
        ip = (self.ip_address or "").strip()
        p = self.parsed_ua
        if p:
            if p.is_tablet:
                return "tablet"
            if p.is_mobile:
                return "mobile"
            if p.is_pc:
                return "pc"
        ua_lower = (self.user_agent or "").lower()
        if "ipad" in ua_lower or "tablet" in ua_lower:
            return "tablet"
        if "mobi" in ua_lower or "android" in ua_lower or "iphone" in ua_lower:
            return "mobile"
        if "windows" in ua_lower or "macintosh" in ua_lower or "linux" in ua_lower:
            return "pc"
        return "servidor" if not ip or ip in ["127.0.0.1", "localhost", "::1"] else "pc"

    @property
    def icono_dispositivo(self):
        t = self.tipo_dispositivo
        if t == "mobile":
            return "fa-mobile-alt"
        if t == "tablet":
            return "fa-tablet-alt"
        if t == "servidor":
            return "fa-server"
        return "fa-desktop"

    @property
    def dispositivo_legible(self):
        ip = (self.ip_address or "").strip()
        p = self.parsed_ua
        if p:
            os_fam = p.os.family
            if p.is_tablet:
                return f"Tablet ({os_fam})" if os_fam != "Other" else "Tablet"
            if p.is_mobile:
                return f"Teléfono ({os_fam})" if os_fam != "Other" else "Teléfono Móvil"
            if p.is_pc:
                return f"PC ({os_fam})" if os_fam != "Other" else "Computadora PC"
        if not ip or ip in ["127.0.0.1", "localhost", "::1"]:
            return "Servidor Local"
        return "Computadora PC"

    @property
    def navegador_legible(self):
        p = self.parsed_ua
        if p:
            b_fam = p.browser.family
            b_ver = p.browser.version_string
            if b_fam and b_fam != "Other":
                return f"{b_fam} {b_ver}".strip()
        return "Navegador Web"

    @property
    def sistema_operativo_legible(self):
        p = self.parsed_ua
        if p:
            os_fam = p.os.family
            os_ver = p.os.version_string
            if os_fam and os_fam != "Other":
                return f"{os_fam} {os_ver}".strip()
        return "S.O. Desconocido"

    @property
    def origen_legible(self):
        ip = self.ip_address.strip() if self.ip_address else ""
        if not ip or ip in ["127.0.0.1", "localhost", "::1"]:
            return "Servidor (Este Equipo)"
        disp = self.dispositivo_legible
        if ip.startswith(("192.168.", "10.", "172.")):
            return f"{disp} en Red ({ip})"
        return f"{disp} Remoto ({ip})"

    @property
    def es_incidente(self):
        return self.severidad in ["WARNING", "CRITICAL"] or self.modulo == "amenaza"

    @property
    def rol_usuario(self):
        if not self.usuario:
            return "Sistema / Externo"
        try:
            grupos = {grupo.name for grupo in self.usuario.groups.all()}
            if "ADMIN" in grupos or self.usuario.is_superuser:
                return "Administrador"
            if "Supervisor" in grupos:
                return "Supervisor"
            return "Usuario"
        except Exception:
            return "Usuario"

    @property
    def tiempo_ms(self):
        if isinstance(self.detalles, dict):
            return self.detalles.get("tiempo_ms")
        return None

    @property
    def cpu_uso(self):
        if isinstance(self.detalles, dict):
            return self.detalles.get("cpu")
        return None

    @property
    def ram_uso(self):
        if isinstance(self.detalles, dict):
            return self.detalles.get("ram")
        return None

    @property
    def tiene_recursos(self):
        return self.tiempo_ms is not None

    @property
    def funcion_alias(self):
        if isinstance(self.detalles, dict) and self.detalles.get("funcion"):
            return self.detalles.get("funcion")
        return self.accion_legible

    def __str__(self):
        return f"[{self.severidad}] {self.accion} - {self.usuario_str} ({self.fecha_hora.strftime('%Y-%m-%d %H:%M')})"
