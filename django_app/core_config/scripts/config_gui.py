import sys
import json
import threading
from datetime import datetime
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import qt_portable  # noqa: E402,F401
from PyQt5.QtWidgets import (  # noqa: E402
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QFrame, QMessageBox, QScrollArea,
    QSizePolicy, QDialog, QGraphicsDropShadowEffect, QProgressBar,
    QShortcut, QGridLayout, QStackedWidget, QGraphicsOpacityEffect,
)
from PyQt5.QtCore import (  # noqa: E402
    Qt, QTimer, QPropertyAnimation, QEasingCurve, pyqtSignal,
    QRect, QRectF, QThread, QPoint,
)
from PyQt5.QtGui import (  # noqa: E402
    QPixmap, QIcon, QFont, QColor, QLinearGradient, QKeySequence,
    QPainter, QPainterPath, QPen,
)

from config_gui_modales import (  # noqa: E402
    AnimatedDialog, DiagnosticModal, ExitConfirmModal, ProgressModal,
)
from config_gui_widgets import (  # noqa: E402
    FluentRingSpinner, ModeCard, ResponsiveGridContainer, get_rounded_pixmap,
)
from config_gui_worker import (  # noqa: E402
    InitThread as _BaseInitThread,
    SplashScreen as _BaseSplashScreen,
    StdoutRedirector,
    _medida,
    marcar_instalacion_completa as _marcar_instalacion_completa,
)
from diagnostics import describir_equipo, hay_internet, recomendar_modo  # noqa: E402
from leer_config import guardar_config  # noqa: E402
from setup_first_run import inicializar_sistema  # noqa: E402

CORE_CONFIG_DIR = SCRIPT_DIR.parent
DJANGO_APP_DIR = CORE_CONFIG_DIR.parent
STATIC_DIR = DJANGO_APP_DIR / "static"
ASSETS_IMAGES_DIR = STATIC_DIR / "assets" / "images"
DATA_DIR = CORE_CONFIG_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)
CONFIG_FILE = DATA_DIR / "system_config.json"

def marcar_instalacion_completa():
    _marcar_instalacion_completa(CONFIG_FILE)

class InitThread(_BaseInitThread):
    def __init__(self, parent=None):
        super().__init__(CONFIG_FILE, parent=parent)

class ConfigWindow(QMainWindow):
    hardware_loaded = pyqtSignal(dict)

    def __init__(self, start_with_intro=True):
        super().__init__()
        self.setWindowTitle("ASIC — Configuración Inicial")
        self.setMinimumSize(960, 640)
        self.setWindowIcon(QIcon(str(ASSETS_IMAGES_DIR / "logos" / "asic" / "admin_profile.png")))
        self.setStyleSheet("""
            QMainWindow {
                background-color: #070a12;
            }
            QLabel {
                color: #f8fafc;
                font-family: 'Segoe UI', 'Inter', system-ui, sans-serif;
            }
            QMessageBox {
                background-color: #0d1424;
            }
            QMessageBox QLabel {
                color: #f8fafc;
                background-color: transparent;
                font-size: 13px;
            }
            QMessageBox QPushButton {
                background-color: #1e293b;
                color: #f8fafc;
                border: 1px solid #334155;
                border-radius: 6px;
                padding: 6px 18px;
                min-width: 78px;
                font-size: 12px;
                font-weight: 700;
            }
            QMessageBox QPushButton:hover {
                background-color: #334155;
                border-color: #475569;
            }
            QMessageBox QPushButton:default {
                background-color: #0284c7;
                border-color: #38bdf8;
                color: #ffffff;
            }
            QMessageBox QPushButton:default:hover {
                background-color: #0369a1;
            }
        """)
        self.hardware_info = {}
        self.setup_ui()
        self.hardware_loaded.connect(self.update_hardware_ui)
        self.load_hardware_info()

        self.showFullScreen()
        self.fullscreen_shortcut = QShortcut(QKeySequence(Qt.Key_F11), self)
        self.fullscreen_shortcut.activated.connect(self.toggle_fullscreen)

        if start_with_intro:
            self.stack.setCurrentIndex(0)
            QTimer.singleShot(150, self.play_intro_sequence)
        else:
            self.stack.setCurrentIndex(1)

    def toggle_fullscreen(self):
        if self.isFullScreen():
            self.showMaximized()
        else:
            self.showFullScreen()

    def setup_ui(self):
        self.stack = QStackedWidget()
        self.setCentralWidget(self.stack)

        self.intro_page = QWidget()
        self.intro_page.setStyleSheet("background-color: #05070d;")
        intro_layout = QVBoxLayout(self.intro_page)
        intro_layout.setAlignment(Qt.AlignCenter)

        self.intro_box = QWidget(self.intro_page)
        self.intro_box.setFixedSize(920, 160)
        box_layout = QVBoxLayout(self.intro_box)
        box_layout.setAlignment(Qt.AlignCenter)
        box_layout.setSpacing(10)

        self.intro_sub = QLabel("BIENVENIDO A ASIC")
        self.intro_sub.setAlignment(Qt.AlignCenter)
        self.intro_sub.setStyleSheet("font-size: 13px; font-weight: 800; color: #38bdf8; letter-spacing: 3px;")
        box_layout.addWidget(self.intro_sub)

        self.intro_label = QLabel("Escojamos la mejor configuración para usted")
        self.intro_label.setAlignment(Qt.AlignCenter)
        self.intro_label.setWordWrap(True)
        self.intro_label.setStyleSheet("font-size: 34px; font-weight: 800; color: #ffffff; letter-spacing: -0.5px;")
        box_layout.addWidget(self.intro_label)

        self.intro_opacity = QGraphicsOpacityEffect(self.intro_box)
        self.intro_opacity.setOpacity(0.0)
        self.intro_box.setGraphicsEffect(self.intro_opacity)

        intro_layout.addWidget(self.intro_box)
        self.stack.addWidget(self.intro_page)

        self.menu_page = QWidget()
        self.menu_page.setStyleSheet("background-color: #070a12;")

        page_scroll = QScrollArea()
        page_scroll.setWidgetResizable(True)
        page_scroll.setFrameShape(QFrame.NoFrame)
        page_scroll.setStyleSheet("""
            QScrollArea { background: transparent; border: none; }
            QScrollBar:vertical {
                background: #070a12;
                width: 8px;
            }
            QScrollBar::handle:vertical {
                background: #1e293b;
                min-height: 25px;
                border-radius: 4px;
            }
            QScrollBar::handle:vertical:hover {
                background: #334155;
            }
        """)

        menu_content = QWidget()
        menu_content.setStyleSheet("background: transparent;")
        main_layout = QVBoxLayout(menu_content)
        main_layout.setContentsMargins(32, 22, 32, 22)
        main_layout.setSpacing(16)

        top_bar = QHBoxLayout()
        top_bar.setContentsMargins(0, 0, 0, 0)
        top_bar.setSpacing(14)

        logo_left_path = ASSETS_IMAGES_DIR / "logos" / "asic" / "admin_profile.png"
        if logo_left_path.exists():
            pix = QPixmap(str(logo_left_path)).scaled(42, 42, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            logo_left = QLabel()
            logo_left.setPixmap(pix)
            top_bar.addWidget(logo_left)

        title_col = QVBoxLayout()
        title_col.setSpacing(1)
        title = QLabel("Seleccione su Modo de Trabajo")
        title.setStyleSheet("font-size: 22px; font-weight: 800; color: #f8fafc;")
        subtitle = QLabel("Elija cómo desea que funcione el sistema en esta computadora.")
        subtitle.setStyleSheet("font-size: 12px; color: #94a3b8;")
        title_col.addWidget(title)
        title_col.addWidget(subtitle)
        top_bar.addLayout(title_col)
        top_bar.addStretch()

        self.net_pill = QLabel("Verificando conexión...")
        self.net_pill.setStyleSheet("""
            background-color: #0d1424;
            color: #94a3b8;
            font-size: 11px;
            font-weight: 600;
            padding: 6px 14px;
            border-radius: 14px;
            border: 1px solid #1e293b;
        """)
        top_bar.addWidget(self.net_pill)

        self.btn_exit = QPushButton("✕")
        self.btn_exit.setToolTip("Cerrar configuración")
        self.btn_exit.setCursor(Qt.PointingHandCursor)
        self.btn_exit.setFixedSize(32, 32)
        self.btn_exit.setStyleSheet("""
            QPushButton {
                background-color: #0d1424;
                color: #94a3b8;
                border: 1px solid #1e293b;
                border-radius: 16px;
                font-size: 13px;
                font-weight: 800;
            }
            QPushButton:hover {
                background-color: #ef4444;
                color: #ffffff;
                border: 1px solid #dc2626;
            }
        """)
        self.btn_exit.clicked.connect(self.close)
        top_bar.addWidget(self.btn_exit)

        main_layout.addLayout(top_bar)

        info_row = QHBoxLayout()
        info_row.setSpacing(16)

        pc_card = QFrame()
        pc_card.setObjectName("PcSpecsCard")
        pc_card.setStyleSheet("""
            QFrame#PcSpecsCard {
                background-color: #0d1424;
                border: 1px solid #1e293b;
                border-radius: 14px;
            }
        """)
        pc_layout = QHBoxLayout(pc_card)
        pc_layout.setContentsMargins(18, 12, 18, 12)
        pc_layout.setSpacing(14)

        self.os_logo_label = QLabel()
        self.os_logo_label.setFixedSize(48, 48)
        self.os_logo_label.setAlignment(Qt.AlignCenter)
        self.os_logo_label.setStyleSheet("background-color: #141c2c; border: 1px solid #243044; border-radius: 10px;")
        pc_layout.addWidget(self.os_logo_label)

        specs_col = QVBoxLayout()
        specs_col.setSpacing(3)
        pc_hdr = QLabel("COMPONENTES DETECTADOS EN SU EQUIPO")
        pc_hdr.setStyleSheet("font-size: 10px; font-weight: 800; color: #38bdf8; letter-spacing: 0.8px; border: none;")
        specs_col.addWidget(pc_hdr)

        self.os_text = QLabel("Analizando los recursos de su computadora...")
        self.os_text.setWordWrap(True)
        self.os_text.setStyleSheet("font-size: 12px; color: #e2e8f0; font-weight: 500; line-height: 1.35; border: none;")
        specs_col.addWidget(self.os_text)
        pc_layout.addLayout(specs_col, 1)

        info_row.addWidget(pc_card, 3)

        diag_card = QFrame()
        diag_card.setObjectName("DiagPromptCard")
        diag_card.setStyleSheet("""
            QFrame#DiagPromptCard {
                background-color: #0d1424;
                border: 1px solid #1e3a8a;
                border-radius: 14px;
            }
        """)
        diag_layout = QHBoxLayout(diag_card)
        diag_layout.setContentsMargins(18, 12, 18, 12)
        diag_layout.setSpacing(14)

        diag_txt_col = QVBoxLayout()
        diag_txt_col.setSpacing(2)
        diag_title = QLabel("¿No sabe cuál es su mejor configuración?")
        diag_title.setStyleSheet("font-size: 14px; font-weight: 800; color: #ffffff; border: none; background: transparent;")
        diag_sub = QLabel("Analizamos su computadora y le sugerimos la opción ideal.")
        diag_sub.setWordWrap(True)
        diag_sub.setStyleSheet("font-size: 11px; color: #94a3b8; border: none; background: transparent;")
        diag_txt_col.addWidget(diag_title)
        diag_txt_col.addWidget(diag_sub)
        diag_layout.addLayout(diag_txt_col, 1)

        self.diag_button = QPushButton("Diagnosticar mi PC")
        self.diag_button.setCursor(Qt.PointingHandCursor)
        self.diag_button.setFixedHeight(38)
        self.diag_button.setStyleSheet("""
            QPushButton {
                background-color: #38bdf8;
                color: #090d16;
                border: none;
                border-radius: 9px;
                padding: 0px 18px;
                font-size: 12px;
                font-weight: 800;
            }
            QPushButton:hover {
                background-color: #7dd3fc;
            }
            QPushButton:disabled {
                background-color: #334155;
                color: #64748b;
            }
        """)
        self.diag_button.clicked.connect(self.run_diagnostic)
        diag_layout.addWidget(self.diag_button)

        info_row.addWidget(diag_card, 2)
        main_layout.addLayout(info_row)

        self.card_completo = ModeCard(
            str(ASSETS_IMAGES_DIR / "config" / "modes" / "full_mode.jpg"),
            "Interfaz de Alto Rendimiento",
            "Versión completa con funciones en línea, sincronización multiusuario y asistente con Inteligencia Artificial."
        )
        self.card_completo.clicked.connect(self.on_card_click)

        self.card_offline = ModeCard(
            str(ASSETS_IMAGES_DIR / "config" / "modes" / "offline_mode.jpg"),
            "Gestión Local Segura",
            "Trabajo autónomo sin necesidad de internet. Los datos se guardan directamente en el equipo con total seguridad."
        )
        self.card_offline.clicked.connect(self.on_card_click)

        self.card_lite = ModeCard(
            str(ASSETS_IMAGES_DIR / "config" / "modes" / "lite_mode.jpg"),
            "Optimización Profunda",
            "Bajo consumo de procesador y memoria. Ideal para garantizar máxima velocidad en computadoras sencillas."
        )
        self.card_lite.clicked.connect(self.on_card_click)

        self.cards_list = [self.card_completo, self.card_offline, self.card_lite]
        self.cards_container = ResponsiveGridContainer(self.cards_list)
        main_layout.addWidget(self.cards_container)
        main_layout.addStretch(1)

        page_scroll.setWidget(menu_content)

        menu_page_layout = QVBoxLayout(self.menu_page)
        menu_page_layout.setContentsMargins(0, 0, 0, 0)
        menu_page_layout.addWidget(page_scroll)

        self.stack.addWidget(self.menu_page)

    def play_intro_sequence(self):
        target_pos = self.intro_box.pos()
        start_pos = QPoint(target_pos.x(), target_pos.y() + 35)
        self.intro_box.move(start_pos)

        self.anim_in_op = QPropertyAnimation(self.intro_opacity, b"opacity", self)
        self.anim_in_op.setDuration(600)
        self.anim_in_op.setStartValue(0.0)
        self.anim_in_op.setEndValue(1.0)
        self.anim_in_op.setEasingCurve(QEasingCurve.OutCubic)

        self.anim_in_pos = QPropertyAnimation(self.intro_box, b"pos", self)
        self.anim_in_pos.setDuration(600)
        self.anim_in_pos.setStartValue(start_pos)
        self.anim_in_pos.setEndValue(target_pos)
        self.anim_in_pos.setEasingCurve(QEasingCurve.OutCubic)

        self.anim_in_op.start()
        self.anim_in_pos.start()

        QTimer.singleShot(1700, self._fade_out_intro)

    def _fade_out_intro(self):
        current_pos = self.intro_box.pos()
        end_pos = QPoint(current_pos.x(), current_pos.y() - 30)

        self.anim_out_op = QPropertyAnimation(self.intro_opacity, b"opacity", self)
        self.anim_out_op.setDuration(400)
        self.anim_out_op.setStartValue(1.0)
        self.anim_out_op.setEndValue(0.0)
        self.anim_out_op.setEasingCurve(QEasingCurve.InCubic)

        self.anim_out_pos = QPropertyAnimation(self.intro_box, b"pos", self)
        self.anim_out_pos.setDuration(400)
        self.anim_out_pos.setStartValue(current_pos)
        self.anim_out_pos.setEndValue(end_pos)
        self.anim_out_pos.setEasingCurve(QEasingCurve.InCubic)

        self.anim_out_op.finished.connect(self._show_menu_view)
        self.anim_out_op.start()
        self.anim_out_pos.start()

    def _show_menu_view(self):
        self.stack.setCurrentIndex(1)
        QTimer.singleShot(60, lambda: self.animate_cards(self.cards_list))

    def animate_cards(self, cards):
        for card in cards:
            anim = QPropertyAnimation(card, b"geometry", self)
            anim.setDuration(400)
            anim.setStartValue(QRect(card.x(), card.y() + 30, card.width(), card.height()))
            anim.setEndValue(QRect(card.x(), card.y(), card.width(), card.height()))
            anim.setEasingCurve(QEasingCurve.OutBack)
            anim.start()

    def on_card_click(self):
        btn = self.sender()
        if hasattr(btn, 'animate_click'):
            btn.animate_click()
        mode = btn.mode
        QTimer.singleShot(100, lambda: self.select_mode(mode))

    def load_hardware_info(self):
        def get_info():
            equipo = describir_equipo()
            info = {**equipo, "internet": None}
            try:
                self.hardware_loaded.emit(dict(info))
                info["internet"] = hay_internet()
                self.hardware_loaded.emit(info)
            except RuntimeError:
                pass
        threading.Thread(target=get_info, daemon=True).start()

    def closeEvent(self, event):
        modal = ExitConfirmModal(self)
        if modal.exec_() == QDialog.Accepted:
            event.accept()
        else:
            event.ignore()

    def update_hardware_ui(self, info):
        self.hardware_info = info
        logo_path = self.get_os_logo(info["os_name"])
        if logo_path.exists():
            pix = QPixmap(str(logo_path)).scaled(38, 38, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            self.os_logo_label.setPixmap(pix)
        else:
            self.os_logo_label.setText("PC")
            self.os_logo_label.setStyleSheet("font-size: 14px; font-weight: bold; color: #38bdf8;")

        estado_internet = (
            "Verificando..." if info["internet"] is None
            else ("Conectado" if info["internet"] else "Sin internet")
        )

        if info["internet"] is None:
            self.net_pill.setText("Verificando conexión...")
        elif info["internet"]:
            self.net_pill.setText("Conectado a Internet")
            self.net_pill.setStyleSheet("background-color: rgba(16, 185, 129, 0.14); color: #34d399; font-size: 11px; font-weight: 700; padding: 6px 14px; border-radius: 14px; border: 1px solid rgba(16, 185, 129, 0.35);")
        else:
            self.net_pill.setText("Sin conexión a Internet")
            self.net_pill.setStyleSheet("background-color: rgba(245, 158, 11, 0.14); color: #fbbf24; font-size: 11px; font-weight: 700; padding: 6px 14px; border-radius: 14px; border: 1px solid rgba(245, 158, 11, 0.35);")

        self.os_text.setText(
            f"Sistema: {info['os_full']}   |   "
            f"RAM: {_medida(info['ram'], ' GB')}   |   "
            f"Procesador: {_medida(info['cores'], ' núcleos')}\n"
            f"Gráficos: {info['gpu_texto']}   |   "
            f"Disco: {info['disco_texto']}   |   "
            f"Red: {estado_internet}"
        )

        resultado = recomendar_modo(info)
        modo_rec = resultado["modo"]
        self.card_completo.set_recommended(modo_rec == "completo")
        self.card_offline.set_recommended(modo_rec == "offline")
        self.card_lite.set_recommended(modo_rec == "lite")

    def get_os_logo(self, os_name):
        mapping = {
            "Windows 7": "windows7.png",
            "Windows 8": "windows8.png",
            "Windows 10": "windows10.png",
            "Windows 11": "windows10.png",
            "Linux Mint": "linuxmint.png",
            "Ubuntu": "ubuntu.png"
        }
        filename = mapping.get(os_name, "crossplatform.png")
        return ASSETS_IMAGES_DIR / "config" / "os_logos" / filename

    def run_diagnostic(self):
        if not self.hardware_info:
            QMessageBox.information(self, "Diagnóstico", "Un momento por favor, estamos leyendo los componentes de su equipo...")
            return
        self.diag_button.setEnabled(False)
        modal = DiagnosticModal(self)
        modal.show_spinner()

        def worker():
            try:
                info = self.hardware_info
                resultado = recomendar_modo(info)
                nombres = {
                    "completo": "Interfaz de Alto Rendimiento",
                    "offline": "Gestión Local Segura",
                    "lite": "Optimización Profunda"
                }
                razones = "".join(f"<li style='margin-bottom:5px;'>{r}</li>" for r in resultado["razones"])
                dudas = "".join(f"<li style='margin-bottom:5px;'>{d}</li>" for d in resultado["dudas"])
                result_text = (
                    f"<h3 style='color:#38bdf8; margin:0 0 10px 0;'>Especificaciones de su Computadora</h3>"
                    f"<div style='background-color:#141c2c; padding:12px 16px; border-radius:10px; margin-bottom:12px;'>"
                    f"<p style='margin:3px 0;'>• <b>Sistema Operativo:</b> {info['os_full']}</p>"
                    f"<p style='margin:3px 0;'>• <b>Memoria RAM:</b> {_medida(info['ram'], ' GB')}</p>"
                    f"<p style='margin:3px 0;'>• <b>Procesador:</b> {_medida(info['cores'], ' núcleos')}</p>"
                    f"<p style='margin:3px 0;'>• <b>Gráficos:</b> {info['gpu_texto']}</p>"
                    f"<p style='margin:3px 0;'>• <b>Disco:</b> {info['disco_texto']}</p>"
                    f"<p style='margin:3px 0;'>• <b>Conexión a Internet:</b> {'Conectado' if info['internet'] else ('Comprobando...' if info['internet'] is None else 'Sin conexión')}</p>"
                    f"</div>"
                    f"<h4 style='color:#f8fafc; margin:10px 0 6px 0;'>Evaluación de Rendimiento:</h4>"
                    f"<ul style='margin:0 0 10px 20px; padding:0; color:#cbd5e1;'>{razones}</ul>"
                    + (f"<h4 style='color:#fbbf24; margin:10px 0 6px 0;'>Observaciones:</h4><ul style='margin:0 0 10px 20px; padding:0; color:#cbd5e1;'>{dudas}</ul>" if dudas else "")
                    + f"<div style='background-color:rgba(16, 185, 129, 0.15); border:1px solid #10b981; padding:12px 16px; border-radius:10px; margin-top:14px;'>"
                    f"<b style='color:#34d399; font-size:14px;'>Sugerencia recomendada: {nombres[resultado['modo']]}</b><br/>"
                    f"<span style='color:#e2e8f0; font-size:12px;'>Esta opción ofrece el mejor balance de velocidad y comodidad para su equipo.</span>"
                    f"</div>"
                )
            except Exception as exc:
                result_text = (
                    f"<h3 style='color:#f87171; margin:0 0 10px 0;'>No se pudo completar el diagnóstico</h3>"
                    f"<p style='color:#cbd5e1;'>Ocurrió un inconveniente al analizar el equipo: {exc}</p>"
                )
            modal.result_ready.emit(result_text)

        threading.Thread(target=worker, daemon=True).start()
        modal.finished.connect(lambda: self.diag_button.setEnabled(True))

    def select_mode(self, mode):
        if CONFIG_FILE.exists():
            with open(CONFIG_FILE, encoding="utf-8") as f:
                config = json.load(f)
        else:
            config = {}

        resultado = recomendar_modo(self.hardware_info) if self.hardware_info else None
        recommended_mode = resultado["modo"] if resultado else mode
        recommendation_reason = " ".join(resultado["razones"]) if resultado else ""

        if self.hardware_info and mode != recommended_mode:
            nombres_cortos = {
                "completo": "Interfaz de Alto Rendimiento",
                "offline": "Gestión Local Segura",
                "lite": "Optimización Profunda"
            }
            warning_msg = (
                f"El modo <b>{nombres_cortos.get(mode, mode)}</b> no es el más recomendado para su equipo.<br/><br/>"
                f"<b>Motivo:</b> {recommendation_reason}<br/>"
                f"<b>Opción sugerida:</b> {nombres_cortos.get(recommended_mode, recommended_mode)}<br/><br/>"
                f"¿Desea continuar igualmente con su selección?"
            )
            reply = QMessageBox.warning(
                self, "Sugerencia de rendimiento",
                warning_msg,
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No
            )
            if reply == QMessageBox.No:
                return

        if mode == "completo":
            config.update({
                "graficos": "enabled",
                "online": "enabled",
                "multiusuarios": "enabled",
                "optimizacion": "disabled"
            })
            title = "Interfaz de Alto Rendimiento"
            accent = "#38bdf8"
            message = (
                "Ha elegido la <b>Interfaz de Alto Rendimiento</b>.<br/><br/>"
                "El sistema quedará listo con:<br/>"
                "• Conectividad en red y acceso multiusuario<br/>"
                "• Asistente con Inteligencia Artificial<br/>"
                "• Entorno visual completo y fluido<br/><br/>"
                "Presione <b>Comenzar</b> para preparar el sistema."
            )
        elif mode == "offline":
            config.update({
                "graficos": "enabled",
                "online": "disabled",
                "multiusuarios": "disabled",
                "optimizacion": "disabled"
            })
            title = "Gestión Local Segura"
            accent = "#10b981"
            message = (
                "Ha elegido la <b>Gestión Local Segura</b>.<br/><br/>"
                "El sistema funcionará con total independencia:<br/>"
                "• Los datos se guardan directamente en este equipo<br/>"
                "• Operación garantizada sin depender de internet<br/>"
                "• Interfaz completa y rápida<br/><br/>"
                "Presione <b>Comenzar</b> para preparar el sistema."
            )
        else:
            config.update({
                "graficos": "disabled",
                "online": "disabled",
                "multiusuarios": "disabled",
                "optimizacion": "enabled"
            })
            title = "Optimización Profunda"
            accent = "#f59e0b"
            message = (
                "Ha elegido la <b>Optimización Profunda</b>.<br/><br/>"
                "Ajustes de máxima ligereza:<br/>"
                "• Consumo mínimo de procesador y memoria<br/>"
                "• Procesos visuales secundarios desactivados<br/>"
                "• Respuesta rápida en equipos de recursos modestos<br/><br/>"
                "Presione <b>Comenzar</b> para preparar el sistema."
            )

        modo_db = "mariadb" if mode == "completo" else "sqlite"
        config["fecha"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        config["sistema_operativo"] = self.hardware_info.get("os_full", "Desconocido")
        config["gui_done"] = False
        config["modo_db"] = modo_db

        guardar_config(config, CONFIG_FILE)

        confirm_dialog = AnimatedDialog(self)
        confirm_dialog.setFixedSize(500, 390)
        layout = QVBoxLayout(confirm_dialog)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setAlignment(Qt.AlignCenter)

        card = QFrame()
        card.setObjectName("ConfCard")
        card.setStyleSheet("""
            QFrame#ConfCard {
                background-color: #0d1424;
                border: 1px solid #334155;
                border-radius: 18px;
            }
        """)
        shadow = QGraphicsDropShadowEffect(confirm_dialog)
        shadow.setBlurRadius(32)
        shadow.setOffset(0, 10)
        shadow.setColor(QColor(0, 0, 0, 180))
        card.setGraphicsEffect(shadow)

        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(28, 18, 28, 22)
        card_layout.setSpacing(12)

        conf_header = QHBoxLayout()
        conf_header.setContentsMargins(0, 0, 0, 0)
        conf_header.addStretch()
        conf_close_btn = QPushButton("✕")
        conf_close_btn.setToolTip("Cerrar")
        conf_close_btn.setCursor(Qt.PointingHandCursor)
        conf_close_btn.setFixedSize(28, 28)
        conf_close_btn.setStyleSheet("""
            QPushButton {
                background-color: #141c2c;
                color: #94a3b8;
                border: 1px solid #334155;
                border-radius: 14px;
                font-size: 12px;
                font-weight: 800;
            }
            QPushButton:hover {
                background-color: #ef4444;
                color: #ffffff;
                border-color: #dc2626;
            }
        """)
        conf_close_btn.clicked.connect(confirm_dialog.reject)
        conf_header.addWidget(conf_close_btn)
        card_layout.addLayout(conf_header)

        title_label = QLabel(title)
        title_label.setStyleSheet("font-size: 19px; font-weight: 800; color: #f8fafc; border: none;")
        title_label.setAlignment(Qt.AlignCenter)
        card_layout.addWidget(title_label)

        msg_label = QLabel(message)
        msg_label.setWordWrap(True)
        msg_label.setStyleSheet("font-size: 12px; color: #cbd5e1; line-height: 1.45; border: none;")
        msg_label.setAlignment(Qt.AlignCenter)
        msg_label.setTextFormat(Qt.RichText)
        card_layout.addWidget(msg_label, 1)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)

        cancel_btn = QPushButton("Volver")
        cancel_btn.setCursor(Qt.PointingHandCursor)
        cancel_btn.setStyleSheet("""
            QPushButton {
                background-color: #1e293b;
                color: #cbd5e1;
                border: none;
                border-radius: 8px;
                padding: 9px 20px;
                font-size: 12px;
                font-weight: 600;
            }
            QPushButton:hover { background-color: #334155; }
        """)
        cancel_btn.clicked.connect(confirm_dialog.reject)
        btn_row.addWidget(cancel_btn)

        ok_btn = QPushButton("Comenzar  →")
        ok_btn.setCursor(Qt.PointingHandCursor)
        ok_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {accent};
                color: #090d16;
                border: none;
                border-radius: 8px;
                padding: 9px 24px;
                font-size: 12px;
                font-weight: 800;
            }}
            QPushButton:hover {{ opacity: 0.9; }}
        """)
        ok_btn.clicked.connect(confirm_dialog.accept)
        btn_row.addWidget(ok_btn)

        card_layout.addLayout(btn_row)
        layout.addWidget(card)

        if confirm_dialog.exec_() != QDialog.Accepted:
            return

        self.run_initialization()

    def run_initialization(self):
        progress_modal = ProgressModal(self)
        progress_modal.show()
        self.init_thread = InitThread()
        self.init_thread.message.connect(progress_modal.set_message)
        self.init_thread.progress.connect(progress_modal.update_progress)
        self.init_thread.finished_signal.connect(lambda: self.on_init_finished(progress_modal))
        self.init_thread.failed_signal.connect(lambda detalle: self.on_init_failed(progress_modal, detalle))
        self.init_thread.start()

    def on_init_finished(self, modal):
        def cerrar_todo():
            modal.accept()
            self.closeEvent = lambda event: event.accept()
            self.close()
        modal.show_completion_animation(cerrar_todo)

    def on_init_failed(self, modal, detalle):
        modal.accept()
        QMessageBox.critical(
            self,
            "La configuración no pudo completarse",
            f"Ocurrió un inconveniente al preparar el sistema:\n\n{detalle}\n\n"
            "Por favor verifique e intente abrir el sistema nuevamente.",
        )
        QApplication.exit(1)

class SplashScreen(_BaseSplashScreen):
    def __init__(self):
        super().__init__(ASSETS_IMAGES_DIR, ConfigWindow)

def main():
    app = QApplication(sys.argv)
    app.setFont(QFont("Segoe UI", 10))
    splash = SplashScreen()
    splash.show()
    sys.exit(app.exec_())

if __name__ == "__main__":
    main()
