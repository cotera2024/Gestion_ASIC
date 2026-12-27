import hashlib
import sys
import tempfile
import threading
import time
import webbrowser
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
DJANGO_APP_DIR = SCRIPTS_DIR.parent.parent
sys.path.insert(0, str(SCRIPTS_DIR))
sys.path.insert(0, str(DJANGO_APP_DIR))

import qt_portable  # noqa: E402,F401
from PyQt5.QtCore import QLockFile, QRectF, Qt, QThread, QTimer, pyqtSignal  # noqa: E402
from PyQt5.QtNetwork import QLocalServer, QLocalSocket  # noqa: E402
from PyQt5.QtGui import QColor, QFont, QIcon, QPainter, QPixmap, QRadialGradient  # noqa: E402
from PyQt5.QtWidgets import (  # noqa: E402
    QAction, QApplication, QCheckBox, QDialog, QFileDialog, QGraphicsDropShadowEffect, QHBoxLayout, QLabel, QMenu,
    QMessageBox, QPushButton, QSystemTrayIcon, QVBoxLayout, QWidget,
)

from motor import LOG_DIR, ErrorMotor, Motor  # noqa: E402

FAVICON = DJANGO_APP_DIR / "static" / "assets" / "favicon" / "android-chrome-192x192.png"
COLORES = {"apagado": "#ef4444", "encendido": "#22c55e", "centralizado": "#3b82f6", "ocupado": "#f59e0b"}
TEXTOS = {
    "apagado": "Sistema apagado",
    "encendido": "Sistema encendido",
    "centralizado": "Encendido · Modo centralizado",
    "ocupado": "Trabajando...",
}
TAMANO_ICONO = 64


def pixmap_led(color, tamano=16):
    imagen = QPixmap(tamano, tamano)
    imagen.fill(Qt.transparent)
    pintor = QPainter(imagen)
    pintor.setRenderHint(QPainter.Antialiasing)
    gradiente = QRadialGradient(tamano * 0.4, tamano * 0.35, tamano * 0.6)
    gradiente.setColorAt(0, QColor(color).lighter(170))
    gradiente.setColorAt(1, QColor(color))
    pintor.setBrush(gradiente)
    pintor.setPen(Qt.NoPen)
    pintor.drawEllipse(QRectF(1, 1, tamano - 2, tamano - 2))
    pintor.end()
    return imagen


def icono_con_estado(color):
    imagen = QPixmap(str(FAVICON)).scaled(TAMANO_ICONO, TAMANO_ICONO, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    pintor = QPainter(imagen)
    pintor.setRenderHint(QPainter.Antialiasing)
    pintor.setBrush(QColor("#ffffff"))
    pintor.setPen(Qt.NoPen)
    pintor.drawEllipse(QRectF(TAMANO_ICONO - 28, TAMANO_ICONO - 28, 28, 28))
    pintor.drawPixmap(TAMANO_ICONO - 25, TAMANO_ICONO - 25, pixmap_led(color, 22))
    pintor.end()
    return QIcon(imagen)


def pixmap_qr(url, modulo=7, margen=4):
    import segno

    filas = list(segno.make(url, error="m", boost_error=False).matrix)
    lado = (len(filas) + margen * 2) * modulo
    imagen = QPixmap(lado, lado)
    imagen.fill(Qt.white)
    pintor = QPainter(imagen)
    for y, fila in enumerate(filas):
        for x, valor in enumerate(fila):
            if valor:
                pintor.fillRect((x + margen) * modulo, (y + margen) * modulo, modulo, modulo, Qt.black)
    pintor.end()
    return imagen


def imagen_para_imprimir(url):
    qr = pixmap_qr(url, modulo=14)
    margen_sup = 110
    margen_inf = 150
    ancho = max(qr.width(), 650)
    alto = qr.height() + margen_sup + margen_inf
    imagen = QPixmap(ancho, alto)
    imagen.fill(Qt.white)
    pintor = QPainter(imagen)
    pintor.setRenderHint(QPainter.Antialiasing)

    fuente_titulo = QFont("Arial", 28, QFont.Bold)
    pintor.setFont(fuente_titulo)
    pintor.setPen(QColor("#0d1b2a"))
    pintor.drawText(QRectF(0, 20, ancho, 40), Qt.AlignCenter, "SISTEMA ASIC")

    fuente_sub = QFont("Arial", 16, QFont.Bold)
    pintor.setFont(fuente_sub)
    pintor.setPen(QColor("#1e40af"))
    pintor.drawText(QRectF(0, 65, ancho, 30), Qt.AlignCenter, "Acceso Móvil y PC · Conexión Wi-Fi")

    offset_x = (ancho - qr.width()) // 2
    pintor.drawPixmap(offset_x, margen_sup, qr)

    pos_y_pie = qr.height() + margen_sup + 15
    fuente_pasos = QFont("Arial", 14, QFont.Bold)
    pintor.setFont(fuente_pasos)
    pintor.setPen(QColor("#0f172a"))
    pintor.drawText(QRectF(0, pos_y_pie, ancho, 25), Qt.AlignCenter, "1. Conéctate al Wi-Fi del centro  |  2. Escanea este código QR  |  3. Descarga la App o Conector")

    fuente_url = QFont("Monospace", 12, QFont.Normal)
    pintor.setFont(fuente_url)
    pintor.setPen(QColor("#334155"))
    pintor.drawText(QRectF(0, pos_y_pie + 35, ancho, 25), Qt.AlignCenter, url)

    fuente_nota = QFont("Arial", 11, QFont.Normal)
    pintor.setFont(fuente_nota)
    pintor.setPen(QColor("#64748b"))
    pintor.drawText(QRectF(0, pos_y_pie + 70, ancho, 35), Qt.AlignCenter, "Los teléfonos con la app y las PC con el conector se conectan automáticamente vía Wi-Fi.")

    pintor.end()
    return imagen


class VentanaQR(QDialog):
    def __init__(self, panel, aviso=False):
        super().__init__(panel)
        self.panel = panel
        motor = panel.motor
        self.url = motor.url_descarga_app() or motor.url_red()
        tiene_apk = motor.apk_disponible()

        self.setWindowTitle("Conexión en Red — Código QR e Instaladores")
        self.setFixedWidth(440)
        capa = QVBoxLayout(self)
        capa.setSpacing(10)

        titular = QLabel("<b>Acceso y Descargas ASIC</b>")
        titular.setStyleSheet("font-size: 16px; color: #93c5fd;")
        titular.setAlignment(Qt.AlignCenter)
        capa.addWidget(titular)

        subtitular = QLabel(
            "Escanea este código QR con cualquier teléfono o computadora conectada al Wi-Fi del centro "
            "para acceder al sistema o descargar las aplicaciones cliente."
        )
        subtitular.setStyleSheet("color: #cbd5e1; font-size: 12px;")
        subtitular.setWordWrap(True)
        subtitular.setAlignment(Qt.AlignCenter)
        capa.addWidget(subtitular)

        if tiene_apk:
            badge = QLabel("Instaladores listos en el servidor (APK · Windows EXE · Linux DEB)")
            badge.setStyleSheet("color: #86efac; font-weight: bold; font-size: 12px;")
            badge.setAlignment(Qt.AlignCenter)
            capa.addWidget(badge)
        else:
            badge = QLabel("Preparando instaladores en el servidor...")
            badge.setStyleSheet("color: #fde047; font-size: 12px;")
            badge.setAlignment(Qt.AlignCenter)
            capa.addWidget(badge)

        if self.url:
            imagen = QLabel()
            imagen.setPixmap(pixmap_qr(self.url, modulo=7))
            imagen.setAlignment(Qt.AlignCenter)
            imagen.setStyleSheet("background: white; padding: 12px; border-radius: 12px;")
            capa.addWidget(imagen)

            direccion = QLabel(self.url)
            direccion.setAlignment(Qt.AlignCenter)
            direccion.setStyleSheet("color: #67e8f9; font-weight: bold; font-size: 12px;")
            direccion.setTextInteractionFlags(Qt.TextSelectableByMouse)
            capa.addWidget(direccion)

        if not self.url:
            texto = "Este equipo no está conectado a ninguna red Wi-Fi o local."
        else:
            texto = "Conexión automática por Wi-Fi: los teléfonos con la app móvil y las computadoras con el conector se vinculan al instante sin configuraciones complejas."

        nota = QLabel(f"<small>{texto}</small>")
        nota.setStyleSheet("color: #94a3b8;")
        nota.setWordWrap(True)
        nota.setAlignment(Qt.AlignCenter)
        capa.addWidget(nota)

        if self.url:
            guardar = QPushButton("Guardar cartel para imprimir (PNG)")
            guardar.clicked.connect(self.guardar)
            capa.addWidget(guardar)

    def guardar(self):
        ruta, _ = QFileDialog.getSaveFileName(self, "Guardar código QR", str(Path.home() / "ASIC_QR.png"), "Imagen PNG (*.png)")
        if ruta and not imagen_para_imprimir(self.url).save(ruta, "PNG"):
            QMessageBox.critical(self, "Sistema ASIC", "No se pudo guardar la imagen.")


class Tarea(QThread):
    fallo = pyqtSignal(str)

    def __init__(self, funcion):
        super().__init__()
        self.funcion = funcion

    def run(self):
        try:
            self.funcion()
        except ErrorMotor as e:
            self.fallo.emit(str(e))
        except Exception as e:
            self.fallo.emit(f"Error inesperado: {e}")


class Panel(QWidget):
    def __init__(self, motor=None):
        super().__init__()
        self.motor = motor or Motor()
        self.tarea = None
        self.saliendo = False
        self.abrir_al_terminar = False
        self.estado_previo = None
        self.recuperaciones = []
        self.recuperacion_agotada = False
        self.sin_router = 0
        self.setWindowTitle("Sistema ASIC")
        self.setWindowIcon(QIcon(str(FAVICON)))
        self.setFixedWidth(400)
        self._crear_ventana()
        self._crear_bandeja()
        self.temporizador = QTimer(self)
        self.temporizador.timeout.connect(self.revisar)
        self.temporizador.start(2000)
        self.revisar()

    def _crear_ventana(self):
        self.setStyleSheet("""
            QWidget { background: #0d1b2a; color: #e6eef6; font-size: 13px; }
            QPushButton { background: #1b2f46; border: 1px solid #2c4663; border-radius: 8px; padding: 9px; }
            QPushButton:hover { background: #24405f; }
            QPushButton:disabled { color: #64748b; background: #14233a; }
            QPushButton#salir { border-color: #7f1d1d; color: #fca5a5; }
            QCheckBox:disabled { color: #64748b; }
            QCheckBox::indicator { width: 16px; height: 16px; border: 2px solid #93c5fd; border-radius: 4px; background: #14233a; }
            QCheckBox::indicator:checked { background: #3b82f6; }
            QCheckBox::indicator:disabled { border-color: #475569; }
            QLabel#direccion { color: #93c5fd; }
        """)
        capa = QVBoxLayout(self)
        fila = QHBoxLayout()
        self.led = QLabel()
        self.led.setFixedSize(18, 18)
        self.brillo = QGraphicsDropShadowEffect(self)
        self.brillo.setBlurRadius(18)
        self.brillo.setOffset(0, 0)
        self.led.setGraphicsEffect(self.brillo)
        self.texto_estado = QLabel()
        self.texto_estado.setStyleSheet("font-weight: bold; font-size: 15px;")
        fila.addWidget(self.led)
        fila.addWidget(self.texto_estado, 1)
        capa.addLayout(fila)
        self.direccion = QLabel()
        self.direccion.setObjectName("direccion")
        self.direccion.setTextInteractionFlags(Qt.TextSelectableByMouse)
        capa.addWidget(self.direccion)
        self.boton_iniciar = QPushButton("Iniciar sistema")
        self.boton_detener = QPushButton("Detener sistema")
        self.boton_abrir = QPushButton("Abrir navegador")
        self.casilla_central = QCheckBox("Modo centralizado (WiFi con HTTPS)")
        self.boton_qr = QPushButton("Descargar App y Clientes (QR)")
        self.boton_salir = QPushButton("Salir")
        self.boton_salir.setObjectName("salir")
        for elemento in (self.boton_iniciar, self.boton_detener, self.boton_abrir, self.casilla_central, self.boton_qr, self.boton_salir):
            capa.addWidget(elemento)
        self.boton_iniciar.clicked.connect(self.iniciar)
        self.boton_detener.clicked.connect(self.detener)
        self.boton_abrir.clicked.connect(self.abrir_navegador)
        self.casilla_central.clicked.connect(self.alternar_central)
        self.boton_qr.clicked.connect(self.ver_qr)
        self.boton_salir.clicked.connect(self.salir)
        self.casilla_central.setChecked(self.motor.preferencia_centralizado())

    def _crear_bandeja(self):
        self.bandeja = QSystemTrayIcon(self)
        menu = QMenu()
        self.accion_estado = QAction("", self)
        self.accion_estado.setEnabled(False)
        self.accion_iniciar = QAction("Iniciar sistema", self)
        self.accion_detener = QAction("Detener sistema", self)
        self.accion_abrir = QAction("Abrir navegador", self)
        self.accion_central = QAction("Modo centralizado", self)
        self.accion_central.setCheckable(True)
        self.accion_salir = QAction("Salir", self)
        menu.addAction(self.accion_estado)
        menu.addSeparator()
        for accion in (self.accion_iniciar, self.accion_detener, self.accion_abrir, self.accion_central):
            menu.addAction(accion)
        menu.addSeparator()
        menu.addAction(self.accion_salir)
        self.menu = menu
        self.bandeja.setContextMenu(menu)
        self.accion_iniciar.triggered.connect(self.iniciar)
        self.accion_detener.triggered.connect(self.detener)
        self.accion_abrir.triggered.connect(self.abrir_navegador)
        self.accion_central.triggered.connect(self._alternar_desde_menu)
        self.accion_salir.triggered.connect(self.salir)
        self.bandeja.activated.connect(self._clic_bandeja)

    def _clic_bandeja(self, motivo):
        if motivo == QSystemTrayIcon.Trigger:
            self.setVisible(not self.isVisible())
            if self.isVisible():
                self.raise_()
                self.activateWindow()

    def ocupado(self):
        return self.tarea is not None and self.tarea.isRunning()

    def estado_actual(self):
        if self.ocupado():
            return "ocupado"
        if not self.motor.encendido():
            return "apagado"
        return "centralizado" if self.motor.centralizado_activo() else "encendido"

    def _recuperar(self, funcion, que):
        ahora = time.monotonic()
        self.recuperaciones = [t for t in self.recuperaciones if ahora - t < 600]
        if len(self.recuperaciones) >= 3:
            if not self.recuperacion_agotada:
                self.recuperacion_agotada = True
                self.show()
                registro = LOG_DIR / "servidor.log"
                QMessageBox.warning(self, "Sistema ASIC", f"{que} sigue cayéndose y no se pudo recuperar solo.\n\nDetalles en: {registro}")
            return False
        self.recuperaciones.append(ahora)
        self.recuperacion_agotada = False
        self.avisar(f"{que} se detuvo. Recuperando...")

        def intento():
            try:
                funcion()
            except ErrorMotor as e:
                print(f"Recuperación fallida: {e}", flush=True)
        self._ejecutar(intento)
        return True

    def revisar(self):
        estado = self.estado_actual()
        if self.estado_previo in ("encendido", "centralizado") and estado == "apagado":
            centralizado = self.casilla_central.isChecked() and self.motor.permite_centralizado()
            if self._recuperar(lambda: self.motor.iniciar(centralizado), "El sistema"):
                estado = "ocupado"
        elif estado != "ocupado" and self.motor.caddy_caido():
            if self._recuperar(self.motor.reiniciar_caddy, "La conexión para otros equipos"):
                estado = "ocupado"
        if estado != "ocupado" and self.motor.red_cambio():
            self._ejecutar(self.motor.al_cambiar_de_red)
            estado = "ocupado"
        self.estado_previo = estado
        self.pintar(estado)

    def pintar(self, estado):
        color = COLORES[estado]
        self.led.setPixmap(pixmap_led(color, 18))
        self.brillo.setColor(QColor(color))
        self.texto_estado.setText(TEXTOS[estado])
        self.bandeja.setIcon(icono_con_estado(color))
        self.bandeja.setToolTip(f"Sistema ASIC: {TEXTOS[estado]}")
        self.accion_estado.setText(TEXTOS[estado])
        self.accion_estado.setIcon(QIcon(pixmap_led(color, 16)))

        apagado, ocupado = estado == "apagado", estado == "ocupado"
        for elemento in (self.boton_iniciar, self.accion_iniciar):
            elemento.setEnabled(apagado)
        for elemento in (self.boton_detener, self.accion_detener, self.boton_abrir, self.accion_abrir):
            elemento.setEnabled(not apagado and not ocupado)
        con_red = self.motor.modo_con_red()
        for elemento in (self.casilla_central, self.accion_central, self.boton_qr):
            elemento.setVisible(con_red)
        permitido = self.motor.permite_centralizado() and not ocupado
        for elemento in (self.casilla_central, self.accion_central):
            elemento.setEnabled(permitido)
        self.accion_central.setChecked(self.casilla_central.isChecked())
        self.boton_qr.setEnabled(self.motor.permite_centralizado() and not ocupado)
        self.boton_salir.setEnabled(not ocupado)
        self.accion_salir.setEnabled(not ocupado)
        if estado == "centralizado":
            url_red = self.motor.url_red()
            url_app = self.motor.url_descarga_app()
            aviso = ""
            if self.motor.firewall_pendiente():
                aviso = "\nEl firewall puede bloquear la conexión: verifica permisos de red."
            self.direccion.setText(
                f"Red Wi-Fi (Automática):\n"
                f"Servidor: {url_red}\n"
                f"Descarga de clientes: {url_app}\n"
                f"Teléfonos y PCs se vinculan automáticamente.{aviso}"
            )
        elif estado == "encendido":
            self.direccion.setText(f"Solo este equipo: {self.motor.url_local()}")
        elif self.motor.falta_caddy():
            self.direccion.setText("Falta un componente para conectar otros equipos. Descomprime de nuevo el paquete completo.")
        else:
            self.direccion.setText("")
        self.adjustSize()

    def avisar(self, mensaje):
        if self.bandeja.isVisible():
            self.bandeja.showMessage("Sistema ASIC", mensaje, QSystemTrayIcon.Information, 5000)

    def _ejecutar(self, funcion, al_terminar=None):
        if self.ocupado():
            return
        self.estado_previo = "ocupado"
        self.tarea = Tarea(funcion)
        self.tarea.fallo.connect(self._mostrar_error)
        self.tarea.finished.connect(al_terminar or self.revisar)
        self.tarea.start()
        self.pintar("ocupado")

    def _mostrar_error(self, mensaje):
        self.abrir_al_terminar = False
        self.show()
        QMessageBox.critical(self, "Sistema ASIC", mensaje)

    def iniciar(self):
        self.abrir_al_terminar = True
        centralizado = self.casilla_central.isChecked() and self.motor.permite_centralizado()
        self._ejecutar(lambda: self.motor.iniciar(centralizado), self._tras_iniciar)

    def _tras_iniciar(self):
        self.revisar()
        if self.abrir_al_terminar and self.motor.encendido():
            self.abrir_navegador()
            if self.casilla_central.isChecked() and self.motor.centralizado_activo():
                self.ver_qr()
        self.abrir_al_terminar = False

    def detener(self):
        self._ejecutar(self.motor.detener)

    def abrir_navegador(self):
        webbrowser.open(self.motor.url_local())

    def ver_qr(self):
        VentanaQR(self).exec_()

    def _alternar_desde_menu(self, marcado):
        self.casilla_central.setChecked(marcado)
        self.alternar_central()

    def alternar_central(self):
        marcado = self.casilla_central.isChecked()
        self.motor.guardar_preferencia(marcado)
        if self.motor.encendido():
            def al_terminar():
                self.revisar()
                if marcado and self.motor.centralizado_activo():
                    self.ver_qr()
            self._ejecutar(lambda: self.motor.cambiar_centralizado(marcado), al_terminar)
        else:
            self.revisar()

    def salir(self):
        self.saliendo = True
        self.temporizador.stop()
        self._ejecutar(self.motor.detener, self._cerrar_aplicacion)

    def _cerrar_aplicacion(self):
        self.bandeja.hide()
        QApplication.quit()

    def closeEvent(self, evento):
        if not self.saliendo and self.bandeja.isVisible():
            evento.ignore()
            self.hide()
        elif not self.saliendo:
            evento.ignore()
            self.salir()


def main():
    aplicacion = QApplication(sys.argv)
    aplicacion.setQuitOnLastWindowClosed(False)
    aplicacion.setApplicationName("Sistema ASIC")
    aplicacion.setDesktopFileName("sistema-asic")
    nombre_canal = f"asic_panel_{hashlib.sha256(str(DJANGO_APP_DIR).encode()).hexdigest()[:16]}"
    candado = QLockFile(str(Path(tempfile.gettempdir()) / f"asic_panel_{hashlib.sha256(str(DJANGO_APP_DIR).encode()).hexdigest()[:16]}.lock"))
    if not candado.tryLock(100):
        otro = QLocalSocket()
        otro.connectToServer(nombre_canal)
        otro.waitForConnected(1000)
        return 0
    panel = Panel()
    QLocalServer.removeServer(nombre_canal)
    canal = QLocalServer()
    canal.newConnection.connect(lambda: (canal.nextPendingConnection(), panel.showNormal(), panel.raise_(), panel.activateWindow()))
    canal.listen(nombre_canal)
    panel.show()
    if QSystemTrayIcon.isSystemTrayAvailable():
        panel.bandeja.show()
    return aplicacion.exec_()


if __name__ == "__main__":
    sys.exit(main())
