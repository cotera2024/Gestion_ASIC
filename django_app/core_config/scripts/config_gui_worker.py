import io
import json
import sys

from PyQt5.QtCore import QEasingCurve, QPropertyAnimation, QRect, Qt, QThread, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QLinearGradient, QPixmap
from PyQt5.QtWidgets import QApplication, QLabel, QProgressBar, QWidget

from leer_config import guardar_config
from setup_first_run import inicializar_sistema


class StdoutRedirector(io.StringIO):
    def __init__(self, signal, progress_signal):
        super().__init__()
        self.signal = signal
        self.progress_signal = progress_signal
        self.current_progress = 0
        self.friendly_steps = [
            ("Preparando entorno", 20, "Estamos trabajando para usted: protegiendo su información..."),
            ("Generando .env", 25, "Configurando las llaves de seguridad de su equipo..."),
            ("Optimizando componentes del sistema", 40, "Ajustando el rendimiento óptimo para su computadora..."),
            ("Configurando MariaDB", 60, "Preparando el servidor de datos principal..."),
            ("Modo SQLite", 60, "Configurando la base de datos local de alta velocidad..."),
            ("Construyendo estructura de base de datos", 80, "Organizando la base de datos y sus módulos..."),
            ("Aplicando migraciones", 85, "Ultimando los detalles de almacenamiento..."),
            ("Configurando acceso administrativo", 92, "Preparando su cuenta de acceso principal..."),
            ("Finalizando", 96, "Verificando que todo funcione a la perfección..."),
            ("SISTEMA ASIC LISTO PARA USAR", 100, "¡El sistema está configurado y listo para usar!"),
        ]

    def write(self, text):
        super().write(text)
        clean = text.strip()
        if not clean:
            return
        for key, value, friendly_msg in self.friendly_steps:
            if key.lower() in clean.lower():
                self.signal.emit(friendly_msg)
                if value > self.current_progress:
                    self.current_progress = value
                    self.progress_signal.emit(self.current_progress)
                return


def marcar_instalacion_completa(config_file):
    with open(config_file, encoding="utf-8") as f:
        config = json.load(f)
    config["gui_done"] = True
    guardar_config(config, config_file)


def _medida(valor, unidad):
    if not valor:
        return "No detectado"
    return f"{valor:.1f}{unidad}" if isinstance(valor, float) else f"{valor}{unidad}"


class InitThread(QThread):
    progress = pyqtSignal(int)
    message = pyqtSignal(str)
    finished_signal = pyqtSignal()
    failed_signal = pyqtSignal(str)

    def __init__(self, config_file, parent=None):
        super().__init__(parent)
        self._config_file = config_file

    def run(self):
        old_stdout = sys.stdout
        redirector = StdoutRedirector(self.message, self.progress)
        try:
            sys.stdout = redirector
            inicializar_sistema()
            sys.stdout = old_stdout
            marcar_instalacion_completa(self._config_file)
            self.progress.emit(100)
            self.message.emit("¡El sistema está configurado y listo para usar!")
            self.finished_signal.emit()
        except (Exception, SystemExit) as e:
            sys.stdout = old_stdout
            errores = [linea for linea in redirector.getvalue().splitlines() if "[ERROR]" in linea]
            detalle = "\n".join(errores[-5:]) or str(e) or "Error desconocido."
            self.failed_signal.emit(detalle)


class SplashScreen(QWidget):
    def __init__(self, assets_images_dir, window_factory):
        super().__init__()
        self._window_factory = window_factory
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedSize(550, 450)
        self.setAutoFillBackground(False)
        self.gradient = QLinearGradient(0, 0, self.width(), self.height())
        self.gradient.setColorAt(0, QColor(240, 247, 255))
        self.gradient.setColorAt(1, QColor(230, 240, 250))
        splash_path = assets_images_dir / "logos" / "asic" / "asic_logo.png"
        self.pixmap = QPixmap(str(splash_path))
        if self.pixmap.isNull():
            self.pixmap = QPixmap(300, 300)
            self.pixmap.fill(Qt.white)
        self.label = QLabel(self)
        self.label.setAlignment(Qt.AlignCenter)
        self.label.setGeometry(0, 0, self.width(), self.height())
        self.update_logo(0.8)
        self.progress = QProgressBar(self)
        self.progress.setGeometry(int(self.width() * 0.2), self.height() - 50, int(self.width() * 0.6), 6)
        self.progress.setTextVisible(False)
        self.progress.setStyleSheet("""
            QProgressBar {
                border: none;
                background-color: rgba(0,0,0,0.1);
                border-radius: 3px;
            }
            QProgressBar::chunk {
                background-color: #1abc9c;
                border-radius: 3px;
            }
        """)
        self.progress.setValue(0)
        self.center()
        self.setWindowOpacity(0.0)
        self.fade_in = QPropertyAnimation(self, b"windowOpacity")
        self.fade_in.setDuration(300)
        self.fade_in.setStartValue(0.0)
        self.fade_in.setEndValue(1.0)
        self.scale_anim = QPropertyAnimation(self, b"geometry")
        self.scale_anim.setDuration(300)
        self.scale_anim.setEasingCurve(QEasingCurve.OutBack)
        self.progress_timer = QTimer()
        self.progress_timer.timeout.connect(self.update_progress)
        self.progress_value = 0
        self.fade_in.finished.connect(self.start_loading)
        self.fade_in.start()

    def center(self):
        qr = self.frameGeometry()
        cp = QApplication.primaryScreen().availableGeometry().center()
        qr.moveCenter(cp)
        self.move(qr.topLeft())

    def update_logo(self, scale_factor):
        scaled = self.pixmap.scaled(
            int(300 * scale_factor), int(300 * scale_factor),
            Qt.KeepAspectRatio, Qt.SmoothTransformation
        )
        self.label.setPixmap(scaled)
        self.label.setGeometry(
            (self.width() - scaled.width()) // 2,
            (self.height() - scaled.height()) // 2 - 20,
            scaled.width(), scaled.height()
        )

    def start_loading(self):
        self.scale_anim.setStartValue(self.geometry())
        final_geo = self.geometry()
        self.scale_anim.setKeyValueAt(0, QRect(final_geo.x(), final_geo.y() - 10, final_geo.width(), final_geo.height()))
        self.scale_anim.setEndValue(final_geo)
        self.scale_anim.start()
        self.progress_timer.start(12)
        QTimer.singleShot(700, self.finish_splash)

    def update_progress(self):
        self.progress_value += 2
        if self.progress_value > 100:
            self.progress_value = 100
            self.progress_timer.stop()
        self.progress.setValue(self.progress_value)

    def finish_splash(self):
        self.fade_out = QPropertyAnimation(self, b"windowOpacity")
        self.fade_out.setDuration(200)
        self.fade_out.setStartValue(1.0)
        self.fade_out.setEndValue(0.0)
        self.fade_out.finished.connect(self.on_fade_out_finished)
        self.fade_out.start()

    def on_fade_out_finished(self):
        self.hide()
        self.main_window = self._window_factory()
        self.main_window.show()
