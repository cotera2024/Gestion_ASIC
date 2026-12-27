import math

from PyQt5.QtCore import QPoint, QRectF, Qt, QTimer
from PyQt5.QtGui import QColor, QPainter, QPainterPath, QPen, QPixmap
from PyQt5.QtWidgets import (
    QGraphicsDropShadowEffect,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)


def get_rounded_pixmap(image_path, width, height, radius=10):
    pix = QPixmap(str(image_path))
    if pix.isNull():
        out = QPixmap(width, height)
        out.fill(QColor("#1e293b"))
        return out

    scaled = pix.scaled(width, height, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
    x = max(0, (scaled.width() - width) // 2)
    y = max(0, (scaled.height() - height) // 2)
    cropped = scaled.copy(x, y, width, height)

    out = QPixmap(width, height)
    out.fill(Qt.transparent)
    painter = QPainter(out)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setRenderHint(QPainter.SmoothPixmapTransform)
    path = QPainterPath()
    path.addRoundedRect(QRectF(0, 0, width, height), radius, radius)
    painter.setClipPath(path)
    painter.drawPixmap(0, 0, cropped)
    painter.end()
    return out


class FluentRingSpinner(QWidget):
    def __init__(self, size=56, color="#38bdf8", thickness=4, parent=None):
        super().__init__(parent)
        self.setFixedSize(size, size)
        self._angle = 0
        self._color = QColor(color)
        self._thickness = thickness
        self._success = False
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._rotate)

    def start(self):
        self._success = False
        if not self._timer.isActive():
            self._timer.start(16)
        self.update()

    def stop(self):
        self._timer.stop()

    def show_success(self):
        self._timer.stop()
        self._success = True
        self.update()

    def _rotate(self):
        self._angle = (self._angle + 7) % 360
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        m = self._thickness + 2
        rect = QRectF(m, m, self.width() - m * 2, self.height() - m * 2)

        if self._success:
            painter.setBrush(QColor("#10b981"))
            painter.setPen(Qt.NoPen)
            painter.drawEllipse(rect)

            pen = QPen(QColor("#ffffff"), self._thickness, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
            painter.setPen(pen)
            w = self.width()
            h = self.height()
            p1 = QPoint(int(w * 0.30), int(h * 0.52))
            p2 = QPoint(int(w * 0.45), int(h * 0.67))
            p3 = QPoint(int(w * 0.72), int(h * 0.36))
            painter.drawLine(p1, p2)
            painter.drawLine(p2, p3)
            return

        track_pen = QPen(QColor(30, 41, 59), self._thickness, Qt.SolidLine, Qt.RoundCap)
        painter.setPen(track_pen)
        painter.drawEllipse(rect)

        arc_pen = QPen(self._color, self._thickness, Qt.SolidLine, Qt.RoundCap)
        painter.setPen(arc_pen)
        span = 110 + int(65 * math.sin(math.radians(self._angle * 1.5)))
        painter.drawArc(rect, -self._angle * 16, -span * 16)


class ModeCard(QPushButton):
    def __init__(self, image_path, title, description, parent=None):
        super().__init__(parent)
        self.setMinimumWidth(260)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self.setCursor(Qt.PointingHandCursor)

        meta_map = {
            "Interfaz de Alto Rendimiento": {
                "mode": "completo",
                "badge": "EXPERIENCIA COMPLETA",
                "accent": "#38bdf8",
                "accent_bg": "rgba(56, 189, 248, 0.14)",
                "features": [
                    "Acceso multiusuario y red local",
                    "Asistente IA y herramientas en línea",
                    "Efectos visuales y gráficas activas"
                ],
                "cta": "Seleccionar Alto Rendimiento"
            },
            "Gestión Local Segura": {
                "mode": "offline",
                "badge": "TRABAJO SIN INTERNET",
                "accent": "#10b981",
                "accent_bg": "rgba(16, 185, 129, 0.14)",
                "features": [
                    "Funciona 100% sin conexión a internet",
                    "Datos seguros en este equipo",
                    "Interfaz visual completa y rápida"
                ],
                "cta": "Seleccionar Gestión Local"
            },
            "Optimización Profunda": {
                "mode": "lite",
                "badge": "MÁXIMA LIGEREZA",
                "accent": "#f59e0b",
                "accent_bg": "rgba(245, 158, 11, 0.14)",
                "features": [
                    "Mínimo uso de memoria y procesador",
                    "Sin animaciones ni procesos pesados",
                    "Fluidez total en equipos básicos"
                ],
                "cta": "Seleccionar Optimización"
            }
        }
        info = meta_map.get(title, meta_map["Interfaz de Alto Rendimiento"])
        self.mode = info["mode"]
        self.accent = info["accent"]
        self.accent_bg = info["accent_bg"]
        self.is_recommended = False

        self.shadow = QGraphicsDropShadowEffect(self)
        self.shadow.setBlurRadius(24)
        self.shadow.setOffset(0, 8)
        self.shadow.setColor(QColor(0, 0, 0, 100))
        self.setGraphicsEffect(self.shadow)

        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignTop)
        layout.setSpacing(10)
        layout.setContentsMargins(16, 16, 16, 16)

        top_row = QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)
        badge_lbl = QLabel(info["badge"])
        badge_lbl.setStyleSheet(f"""
            background-color: {self.accent_bg};
            color: {self.accent};
            font-size: 10px;
            font-weight: 800;
            padding: 3px 8px;
            border-radius: 5px;
            border: none;
            letter-spacing: 0.5px;
        """)
        top_row.addWidget(badge_lbl)
        top_row.addStretch()

        self.rec_badge = QLabel("RECOMENDADO")
        self.rec_badge.setStyleSheet("""
            background-color: #10b981;
            color: #042f1a;
            font-size: 10px;
            font-weight: 800;
            padding: 3px 8px;
            border-radius: 5px;
            border: none;
            letter-spacing: 0.5px;
        """)
        self.rec_badge.hide()
        top_row.addWidget(self.rec_badge)
        layout.addLayout(top_row)

        self.img_label = QLabel()
        self.img_label.setFixedHeight(115)
        self.img_label.setAlignment(Qt.AlignCenter)
        self.img_label.setStyleSheet("border: none; background: transparent;")
        self.img_label.setPixmap(get_rounded_pixmap(image_path, 340, 115, radius=8))
        layout.addWidget(self.img_label)

        title_label = QLabel(title)
        title_label.setStyleSheet("font-size: 16px; font-weight: 800; color: #f8fafc; border: none; background: transparent;")
        title_label.setWordWrap(True)
        layout.addWidget(title_label)

        desc_label = QLabel(description)
        desc_label.setStyleSheet("font-size: 12px; color: #94a3b8; line-height: 1.4; border: none; background: transparent;")
        desc_label.setWordWrap(True)
        layout.addWidget(desc_label)

        feats_box = QVBoxLayout()
        feats_box.setSpacing(4)
        feats_box.setContentsMargins(0, 4, 0, 8)
        for f_txt in info["features"]:
            row = QHBoxLayout()
            row.setSpacing(8)
            dot = QLabel("•")
            dot.setStyleSheet(f"font-size: 16px; font-weight: 900; color: {self.accent}; border: none; background: transparent;")
            dot.setFixedWidth(10)
            dot.setAlignment(Qt.AlignCenter)
            row.addWidget(dot)

            lbl = QLabel(f_txt)
            lbl.setWordWrap(True)
            lbl.setStyleSheet("font-size: 12px; color: #cbd5e1; border: none; background: transparent;")
            row.addWidget(lbl, 1)
            feats_box.addLayout(row)
        layout.addLayout(feats_box)

        self.cta_lbl = QLabel(f"{info['cta']}  →")
        self.cta_lbl.setAlignment(Qt.AlignCenter)
        self.cta_lbl.setFixedHeight(38)
        layout.addWidget(self.cta_lbl)

        self._apply_style(hover=False)

    def set_recommended(self, rec):
        self.is_recommended = rec
        self.rec_badge.setVisible(rec)
        self._apply_style(hover=False)

    def _apply_style(self, hover=False):
        if self.is_recommended:
            border_c = self.accent if not hover else "#ffffff"
            bg = "#131f33" if not hover else "#192842"
            bw = "2px"
        else:
            border_c = "#334155" if hover else "#1e293b"
            bg = "#141c2c" if hover else "#0d1424"
            bw = "1px"

        self.setStyleSheet(f"""
            ModeCard {{
                background-color: {bg};
                border: {bw} solid {border_c};
                border-radius: 14px;
                text-align: left;
            }}
        """)

        if hover or self.is_recommended:
            self.cta_lbl.setStyleSheet(f"""
                background-color: {self.accent};
                color: #090d16;
                font-size: 12px;
                font-weight: 800;
                border-radius: 8px;
                border: none;
            """)
        else:
            self.cta_lbl.setStyleSheet("""
                background-color: #1e293b;
                color: #e2e8f0;
                font-size: 12px;
                font-weight: 600;
                border-radius: 8px;
                border: none;
            """)

    def enterEvent(self, event):
        self._apply_style(hover=True)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._apply_style(hover=False)
        super().leaveEvent(event)

    def animate_click(self):
        self.setStyleSheet(f"""
            ModeCard {{
                background-color: #1e293b;
                border: 2px solid {self.accent};
                border-radius: 14px;
                text-align: left;
            }}
        """)
        QTimer.singleShot(120, lambda: self._apply_style(hover=False))


class ResponsiveGridContainer(QWidget):
    def __init__(self, cards, parent=None):
        super().__init__(parent)
        self.cards = cards
        self.grid_layout = QGridLayout(self)
        self.grid_layout.setSpacing(16)
        self.grid_layout.setContentsMargins(4, 4, 4, 4)
        self.setLayout(self.grid_layout)
        self._relayout()

    def resizeEvent(self, event):
        self._relayout()
        super().resizeEvent(event)

    def _relayout(self):
        for i in reversed(range(self.grid_layout.count())):
            w = self.grid_layout.itemAt(i).widget()
            if w:
                self.grid_layout.removeWidget(w)
        if not self.cards:
            return

        margins = self.grid_layout.contentsMargins()
        available_width = max(300, self.width() - margins.left() - margins.right())

        if available_width >= 860:
            cols = 3
        elif available_width >= 580:
            cols = 2
        else:
            cols = 1

        row = 0
        col = 0
        for card in self.cards:
            self.grid_layout.addWidget(card, row, col)
            card.show()
            col += 1
            if col >= cols:
                col = 0
                row += 1
