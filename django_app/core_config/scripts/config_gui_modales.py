import sys

from PyQt5.QtCore import QEasingCurve, QPropertyAnimation, QRect, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import (
    QApplication,
    QDialog,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from config_gui_widgets import FluentRingSpinner

def _crear_boton_cerrar(on_click, tooltip="Cerrar ventana"):
    btn = QPushButton("✕")
    btn.setToolTip(tooltip)
    btn.setCursor(Qt.PointingHandCursor)
    btn.setFixedSize(30, 30)
    btn.setStyleSheet("""
        QPushButton {
            background-color: #141c2c;
            color: #94a3b8;
            border: 1px solid #334155;
            border-radius: 15px;
            font-size: 12px;
            font-weight: 800;
        }
        QPushButton:hover {
            background-color: #ef4444;
            color: #ffffff;
            border: 1px solid #dc2626;
        }
    """)
    btn.clicked.connect(on_click)
    return btn

ES_WINDOWS = sys.platform.startswith("win")

class AnimatedDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Dialog)
        self.setModal(True)
        self._drag_pos = None

        if ES_WINDOWS:
            self.setStyleSheet("QDialog { background-color: #0d1424; border: 1px solid #334155; }")
            self.animation = None
            self.scale_animation = None
        else:
            self.setAttribute(Qt.WA_TranslucentBackground)
            self.setStyleSheet("background: transparent;")

            self.animation = QPropertyAnimation(self, b"windowOpacity")
            self.animation.setDuration(240)
            self.animation.setStartValue(0.0)
            self.animation.setEndValue(1.0)
            self.animation.setEasingCurve(QEasingCurve.OutCubic)

            self.scale_animation = QPropertyAnimation(self, b"geometry")
            self.scale_animation.setDuration(240)
            self.scale_animation.setEasingCurve(QEasingCurve.OutBack)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_pos = event.globalPos() - self.frameGeometry().topLeft()
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag_pos is not None and event.buttons() == Qt.LeftButton:
            self.move(event.globalPos() - self._drag_pos)
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._drag_pos = None
        super().mouseReleaseEvent(event)

    def showEvent(self, event):
        if self.parent():
            parent_geo = self.parent().geometry()
            center = parent_geo.center()
        else:
            center = QApplication.primaryScreen().availableGeometry().center()
        final_rect = self.geometry()
        final_rect.moveCenter(center)
        if ES_WINDOWS:
            self.setGeometry(final_rect)
            super().showEvent(event)
            self.raise_()
            self.activateWindow()
            self.update()
            return
        scaled_width = int(final_rect.width() * 0.92)
        scaled_height = int(final_rect.height() * 0.92)
        scaled_rect = QRect(0, 0, scaled_width, scaled_height)
        scaled_rect.moveCenter(center)
        self.setGeometry(scaled_rect)
        self.scale_animation.setStartValue(scaled_rect)
        self.scale_animation.setEndValue(final_rect)
        self.scale_animation.start()
        self.animation.start()
        super().showEvent(event)

class ExitConfirmModal(AnimatedDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(480, 290)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setAlignment(Qt.AlignCenter)

        frame = QFrame()
        frame.setObjectName("ExitCard")
        frame.setStyleSheet("""
            QFrame#ExitCard {
                background-color: #0d1424;
                border: 1px solid #334155;
                border-radius: 18px;
            }
        """)
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(36)
        shadow.setOffset(0, 10)
        shadow.setColor(QColor(0, 0, 0, 180))
        frame.setGraphicsEffect(shadow)

        f_layout = QVBoxLayout(frame)
        f_layout.setContentsMargins(24, 16, 24, 22)
        f_layout.setSpacing(12)
        f_layout.setAlignment(Qt.AlignCenter)

        exit_header = QHBoxLayout()
        exit_header.setContentsMargins(0, 0, 0, 0)
        exit_header.addStretch()
        exit_header.addWidget(_crear_boton_cerrar(self.reject, "Cancelar y volver"))
        f_layout.addLayout(exit_header)

        title = QLabel("¿Desea salir sin terminar la configuración?")
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("font-size: 17px; font-weight: 800; color: #f8fafc; border: none;")
        f_layout.addWidget(title)

        desc = QLabel("El sistema necesita configurarse al menos una vez para preparar la base de datos y sus claves de seguridad.")
        desc.setWordWrap(True)
        desc.setAlignment(Qt.AlignCenter)
        desc.setStyleSheet("font-size: 12px; color: #94a3b8; line-height: 1.4; border: none;")
        f_layout.addWidget(desc)

        f_layout.addSpacing(6)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(12)

        cancel_btn = QPushButton("Cancelar")
        cancel_btn.setCursor(Qt.PointingHandCursor)
        cancel_btn.setFixedHeight(36)
        cancel_btn.setStyleSheet("""
            QPushButton {
                background-color: #1e293b;
                color: #e2e8f0;
                border: none;
                border-radius: 8px;
                padding: 0px 22px;
                font-size: 12px;
                font-weight: 700;
            }
            QPushButton:hover { background-color: #334155; }
        """)
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(cancel_btn)

        exit_btn = QPushButton("Sí, salir")
        exit_btn.setCursor(Qt.PointingHandCursor)
        exit_btn.setFixedHeight(36)
        exit_btn.setStyleSheet("""
            QPushButton {
                background-color: #ef4444;
                color: #ffffff;
                border: none;
                border-radius: 8px;
                padding: 0px 24px;
                font-size: 12px;
                font-weight: 800;
            }
            QPushButton:hover { background-color: #dc2626; }
        """)
        exit_btn.clicked.connect(self.accept)
        btn_row.addWidget(exit_btn)

        f_layout.addLayout(btn_row)
        layout.addWidget(frame)

class DiagnosticModal(AnimatedDialog):
    result_ready = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(680, 520)

        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(16, 16, 16, 16)
        self.layout.setAlignment(Qt.AlignCenter)

        self.content_frame = QFrame()
        self.content_frame.setObjectName("DiagCard")
        self.content_frame.setStyleSheet("""
            QFrame#DiagCard {
                background-color: #0d1424;
                border: 1px solid #334155;
                border-radius: 18px;
            }
        """)
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(36)
        shadow.setOffset(0, 10)
        shadow.setColor(QColor(0, 0, 0, 180))
        self.content_frame.setGraphicsEffect(shadow)

        content_layout = QVBoxLayout(self.content_frame)
        content_layout.setContentsMargins(28, 18, 28, 22)
        content_layout.setSpacing(14)

        header_row = QHBoxLayout()
        header_row.setContentsMargins(0, 0, 0, 0)
        header_title = QLabel("Diagnóstico del Equipo")
        header_title.setStyleSheet("font-size: 14px; font-weight: 800; color: #94a3b8; border: none;")
        header_row.addWidget(header_title)
        header_row.addStretch()
        self.top_close_btn = _crear_boton_cerrar(self.reject, "Cerrar diagnóstico")
        header_row.addWidget(self.top_close_btn)
        content_layout.addLayout(header_row)

        self.spinner_container = QWidget()
        spinner_layout = QVBoxLayout(self.spinner_container)
        spinner_layout.setAlignment(Qt.AlignCenter)
        spinner_layout.setSpacing(14)

        self.ring = FluentRingSpinner(size=56, color="#38bdf8", thickness=4)
        spinner_layout.addWidget(self.ring, alignment=Qt.AlignCenter)

        self.message_label = QLabel("Analizando componentes de su equipo...")
        self.message_label.setStyleSheet("font-size: 18px; font-weight: 700; color: #f8fafc; border: none;")
        self.message_label.setAlignment(Qt.AlignCenter)
        spinner_layout.addWidget(self.message_label)

        sub_lbl = QLabel("Revisando memoria RAM, procesador, disco y conexión de red.")
        sub_lbl.setStyleSheet("font-size: 12px; color: #94a3b8; border: none;")
        sub_lbl.setAlignment(Qt.AlignCenter)
        spinner_layout.addWidget(sub_lbl)

        content_layout.addWidget(self.spinner_container)

        self.result_scroll = QScrollArea()
        self.result_scroll.setWidgetResizable(True)
        self.result_scroll.setFrameShape(QFrame.NoFrame)
        self.result_scroll.setStyleSheet("""
            QScrollArea { background: transparent; }
            QScrollBar:vertical {
                background: #0d1424;
                width: 6px;
                border-radius: 3px;
            }
            QScrollBar::handle:vertical {
                background: #334155;
                min-height: 20px;
                border-radius: 3px;
            }
        """)
        self.result_label = QLabel()
        self.result_label.setWordWrap(True)
        self.result_label.setStyleSheet("font-size: 13px; color: #e2e8f0; line-height: 1.5; border: none;")
        self.result_label.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        self.result_label.setTextFormat(Qt.RichText)
        self.result_scroll.setWidget(self.result_label)
        content_layout.addWidget(self.result_scroll)
        self.result_scroll.hide()

        self.close_btn = QPushButton("Entendido, volver a las opciones")
        self.close_btn.setCursor(Qt.PointingHandCursor)
        self.close_btn.setStyleSheet("""
            QPushButton {
                background-color: #38bdf8;
                color: #090d16;
                border: none;
                border-radius: 8px;
                padding: 10px 24px;
                font-weight: 800;
                font-size: 12px;
            }
            QPushButton:hover { background-color: #7dd3fc; }
        """)
        self.close_btn.clicked.connect(self.accept)
        self.close_btn.hide()
        content_layout.addWidget(self.close_btn, alignment=Qt.AlignCenter)

        self.layout.addWidget(self.content_frame)
        self.result_ready.connect(self.on_result_ready)

    def show_spinner(self):
        self.spinner_container.show()
        self.result_scroll.hide()
        self.close_btn.hide()
        self.ring.start()
        self.show()

    def on_result_ready(self, text):
        QTimer.singleShot(700, lambda: self._display_result(text))

    def _display_result(self, text):
        self.ring.stop()
        self.spinner_container.hide()
        self.result_label.setText(text)
        self.result_scroll.show()
        self.close_btn.show()
        self.content_frame.updateGeometry()
        self.update()
        self.repaint()

class ProgressModal(AnimatedDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(520, 290)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setAlignment(Qt.AlignCenter)

        self.frame = QFrame()
        self.frame.setObjectName("ProgFrame")
        self.frame.setStyleSheet("""
            QFrame#ProgFrame {
                background-color: #0d1424;
                border: 1px solid #334155;
                border-radius: 20px;
            }
        """)
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(36)
        shadow.setOffset(0, 10)
        shadow.setColor(QColor(0, 0, 0, 180))
        self.frame.setGraphicsEffect(shadow)

        frame_layout = QVBoxLayout(self.frame)
        frame_layout.setContentsMargins(30, 26, 30, 26)
        frame_layout.setSpacing(14)
        frame_layout.setAlignment(Qt.AlignCenter)

        self.ring = FluentRingSpinner(size=58, color="#38bdf8", thickness=4)
        self.ring.start()
        frame_layout.addWidget(self.ring, alignment=Qt.AlignCenter)

        self.title_label = QLabel("Estamos trabajando para usted")
        self.title_label.setStyleSheet("font-size: 18px; font-weight: 800; color: #f8fafc; border: none;")
        self.title_label.setAlignment(Qt.AlignCenter)
        frame_layout.addWidget(self.title_label)

        self.message_label = QLabel("Preparando su entorno de trabajo personalizado...")
        self.message_label.setStyleSheet("font-size: 13px; font-weight: 500; color: #94a3b8; border: none;")
        self.message_label.setAlignment(Qt.AlignCenter)
        self.message_label.setWordWrap(True)
        frame_layout.addWidget(self.message_label)

        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(6)
        self.progress.setStyleSheet("""
            QProgressBar {
                border: none;
                background-color: #1e293b;
                border-radius: 3px;
            }
            QProgressBar::chunk {
                background-color: #38bdf8;
                border-radius: 3px;
            }
        """)
        frame_layout.addWidget(self.progress)

        layout.addWidget(self.frame)

    def update_progress(self, value):
        self.progress.setValue(value)

    def set_message(self, msg):
        self.message_label.setText(msg)

    def show_completion_animation(self, on_done_callback):
        self.ring.show_success()
        self.progress.setValue(100)
        self.progress.setStyleSheet("""
            QProgressBar {
                border: none;
                background-color: #1e293b;
                border-radius: 3px;
            }
            QProgressBar::chunk {
                background-color: #10b981;
                border-radius: 3px;
            }
        """)
        self.title_label.setText("¡El sistema está configurado y listo para usar!")
        self.title_label.setStyleSheet("font-size: 18px; font-weight: 800; color: #10b981; border: none;")
        self.message_label.setText("Iniciando su aplicación...")
        self.message_label.setStyleSheet("font-size: 13px; font-weight: 500; color: #e2e8f0; border: none;")
        QTimer.singleShot(1600, on_done_callback)

    def closeEvent(self, event):
        self.ring.stop()
        super().closeEvent(event)
