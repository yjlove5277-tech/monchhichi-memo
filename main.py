# -*- coding: utf-8 -*-
"""
🐻 몬치치 올인원 메모지 (MONCHHICHI ALL-IN-ONE MEMO)  v1.0.0
------------------------------------------------------------------
베비치치(몬치치) + 흰 헬로키티 후드 테마의 윈도우 데스크톱 메모 위젯.

· 프레임리스 · 둥근 모서리 · 반투명 · 투명도 60~100% 조절 · 항상 위 고정
· 메모 / 할 일(체크리스트) / 디데이·시간 알림
· %APPDATA%/MonchhichiMemo/data.json 자동 저장 (750ms 디바운스 + 구조 변경 시 즉시 저장)
· 시스템 트레이(더블클릭 복원 · 새 메모 · 종료)

빌드:
  pyinstaller --onefile --windowed --icon=assets/app_icon.ico ^
              --add-data "assets;assets" --name "몬치치_올인원_메모지" main.py
"""

from __future__ import annotations

import json
import os
import sys
import uuid
from datetime import date, datetime
from pathlib import Path

from PySide6.QtCore import QPoint, QPointF, QRectF, QSize, Qt, QTime, QTimer, Signal
from PySide6.QtGui import (
    QAction,
    QBrush,
    QColor,
    QFont,
    QFontDatabase,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QCheckBox,
    QDateEdit,
    QDialog,
    QDialogButtonBox,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QScrollArea,
    QSizeGrip,
    QStackedWidget,
    QSystemTrayIcon,
    QTextEdit,
    QTimeEdit,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

APP_NAME = "몬치치 올인원 메모지"
APP_SLUG = "MonchhichiMemo"
VERSION = "1.0.0"

# --- 팔레트: 누런 버터/아이보리 금지 · 맑은 베이비핑크 · 순백 · 포인트 레드 ---
TEXT_DARK = "#3A2424"
TEXT_SOFT = "#8E6F76"
TEXT_MUTED = "#B49AA0"
RED = "#C82333"
RED_SOFT = "#D63447"
RED_TINT = "#FBDFE4"

THEMES = {
    "pink": {
        "name": "베이비핑크",
        "dot": "#F9D5DC",
        "bg1": "#FFFDFE",
        "bg2": "#FBE2E8",
        "card": "#FFFFFF",
        "card_border": "#F6DCE3",
        "border": "#EFC4CF",
        "accent": RED,
        "pattern_alpha": 0.11,
        "tab_bg": "#FBE7EC",
        "text": TEXT_DARK,
    },
    "white": {
        "name": "스노우화이트",
        "dot": "#FFFFFF",
        "bg1": "#FFFFFF",
        "bg2": "#FBF4F5",
        "card": "#FFFFFF",
        "card_border": "#F1E2E5",
        "border": "#E8D3D9",
        "accent": RED,
        "pattern_alpha": 0.07,
        "tab_bg": "#F7EEF0",
        "text": TEXT_DARK,
    },
    "cherry": {
        "name": "체리레드",
        "dot": "#C82333",
        "bg1": "#FFF8F9",
        "bg2": "#FBDCE1",
        "card": "#FFFFFF",
        "card_border": "#F2C8D0",
        "border": "#E5A9B4",
        "accent": RED,
        "pattern_alpha": 0.16,
        "tab_bg": "#FBDCE1",
        "text": TEXT_DARK,
    },
}
THEME_ORDER = ["pink", "white", "cherry"]


# ---------------------------------------------------------------------------
# 경로 · 저장소
# ---------------------------------------------------------------------------
def resource_path(rel: str) -> str:
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, rel)


def data_dir() -> Path:
    appdata = os.environ.get("APPDATA")
    d = Path(appdata) / APP_SLUG if appdata else Path.home() / ".monchhichi-memo"
    d.mkdir(parents=True, exist_ok=True)
    return d


DATA_FILE = data_dir() / "data.json"


class Store:
    """data.json 저장소 — 입력은 750ms 디바운스, 구조 변경은 즉시"""

    def __init__(self, path: Path):
        self.path = path
        self._data: dict = {"version": 1, "notes": []}
        self._collector = None
        self._timer = QTimer()
        self._timer.setSingleShot(True)
        self._timer.setInterval(750)
        self._timer.timeout.connect(self.flush)
        self.load()

    def load(self):
        try:
            if self.path.exists():
                with open(self.path, "r", encoding="utf-8") as f:
                    d = json.load(f)
                if isinstance(d, dict) and isinstance(d.get("notes"), list):
                    self._data = d
        except Exception as exc:  # noqa: BLE001
            print("[store] load failed:", exc)

    def data(self) -> dict:
        return self._data

    def set_collector(self, fn):
        self._collector = fn

    def request_save(self):
        self._timer.start()

    def save_now(self):
        self._timer.stop()
        self.flush()

    def flush(self):
        try:
            if self._collector is not None:
                notes = self._collector()
                if notes:
                    self._data["notes"] = notes
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".json.tmp")
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self._data, f, ensure_ascii=False, indent=2)
            os.replace(tmp, self.path)
        except Exception as exc:  # noqa: BLE001
            print("[store] save failed:", exc)


# ---------------------------------------------------------------------------
# 아이콘 (QPainter 로 그려 DPI 어디서나 선명)
# ---------------------------------------------------------------------------
def _canvas(size: int = 64):
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing, True)
    return pm, p


def icon_pin(color: str, filled: bool = True) -> QIcon:
    """항상 위 고정 — 지도핀 아이콘"""
    pm, p = _canvas()
    path = QPainterPath()
    path.moveTo(32, 55)
    path.cubicTo(24, 43, 19, 37, 19, 27)
    path.arcTo(QRectF(19, 14, 26, 26), 180, -180)
    path.cubicTo(45, 37, 40, 43, 32, 55)
    if filled:
        hole = QPainterPath()
        hole.addEllipse(QPointF(32, 27), 5, 5)
        p.fillPath(path.subtracted(hole), QColor(color))
    else:
        pen = QPen(QColor(color), 3.6)
        pen.setJoinStyle(Qt.RoundJoin)
        pen.setCapStyle(Qt.RoundCap)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)
        p.drawEllipse(QRectF(26.5, 21.5, 11, 11))
    p.end()
    return QIcon(pm)


def icon_plus(color: str, thick: float = 4.2) -> QIcon:
    pm, p = _canvas()
    pen = QPen(QColor(color), thick)
    pen.setCapStyle(Qt.RoundCap)
    p.setPen(pen)
    p.drawLine(QPoint(32, 19), QPoint(32, 45))
    p.drawLine(QPoint(19, 32), QPoint(45, 32))
    p.end()
    return QIcon(pm)


def icon_chevron(color: str, up: bool = False) -> QIcon:
    pm, p = _canvas()
    pen = QPen(QColor(color), 3.8)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    p.setPen(pen)
    path = QPainterPath(QPoint(21, 39) if up else QPoint(21, 26))
    path.lineTo(32, 27 if up else 38)
    path.lineTo(43, 39 if up else 26)
    p.drawPath(path)
    p.end()
    return QIcon(pm)


def icon_close(color: str, thick: float = 3.6) -> QIcon:
    pm, p = _canvas()
    pen = QPen(QColor(color), thick)
    pen.setCapStyle(Qt.RoundCap)
    p.setPen(pen)
    p.drawLine(QPoint(23, 23), QPoint(41, 41))
    p.drawLine(QPoint(41, 23), QPoint(23, 41))
    p.end()
    return QIcon(pm)


def icon_letter(small: bool) -> QIcon:
    pm, p = _canvas()
    f = QFont()
    f.setPointSizeF(20 if small else 26)
    f.setBold(True)
    p.setFont(f)
    p.setPen(QColor(TEXT_SOFT))
    p.drawText(pm.rect().adjusted(0, 0, -14, 0), Qt.AlignCenter, "A")
    p.setPen(QPen(QColor(TEXT_SOFT), 3, Qt.SolidLine, Qt.RoundCap))
    if small:
        p.drawLine(QPoint(46, 38), QPoint(58, 38))
    else:
        p.drawLine(QPoint(46, 38), QPoint(58, 38))
        p.drawLine(QPoint(52, 32), QPoint(52, 44))
    p.end()
    return QIcon(pm)


# ---------------------------------------------------------------------------
# 기본 위젯
# ---------------------------------------------------------------------------
class IconButton(QToolButton):
    def __init__(self, icon: QIcon, tip: str = "", size: int = 26, icon_size: int = 15, parent=None):
        super().__init__(parent)
        self.setIcon(icon)
        self.setIconSize(QSize(icon_size, icon_size))
        self.setFixedSize(size, size)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(tip)
        self.setFocusPolicy(Qt.NoFocus)
        self.setObjectName("iconButton")


def _make_transparent(*widgets):
    for w in widgets:
        w.setAutoFillBackground(False)
        w.setAttribute(Qt.WA_NoSystemBackground, True)
        w.setStyleSheet("background: transparent;")
        if hasattr(w, "viewport"):
            w.viewport().setAutoFillBackground(False)
            w.viewport().setAttribute(Qt.WA_NoSystemBackground, True)
            w.viewport().setStyleSheet("background: transparent;")


class Container(QFrame):
    """둥근 모서리 · 그라데이션 · 패턴 타일을 직접 그리는 창 본체"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.theme = THEMES["pink"]
        self.tile: QPixmap | None = None
        self.setAttribute(Qt.WA_StyledBackground, False)

    def set_theme(self, theme: dict):
        self.theme = theme
        self.update()

    def paintEvent(self, e):
        t = self.theme
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = QPainterPath()
        path.addRoundedRect(r, 24, 24)
        grad = QLinearGradient(r.topLeft(), r.bottomLeft())
        grad.setColorAt(0.0, QColor(t["bg1"]))
        grad.setColorAt(1.0, QColor(t["bg2"]))
        p.fillPath(path, QBrush(grad))
        # 패턴
        if self.tile is not None and not self.tile.isNull():
            p.save()
            p.setClipPath(path)
            p.setOpacity(t.get("pattern_alpha", 0.16))
            p.drawTiledPixmap(self.rect(), self.tile)
            p.setOpacity(1.0)
            p.restore()
        # 테두리
        p.setPen(QPen(QColor(t["border"]), 1))
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)
        p.end()


class CircleCheck(QCheckBox):
    def __init__(self, accent: str = RED, parent=None):
        super().__init__(parent)
        self.setFixedSize(20, 20)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.NoFocus)
        self.accent = accent

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        rect = QRectF(2.5, 2.5, 15, 15)
        if self.isChecked():
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(QColor(self.accent)))
            p.drawEllipse(rect)
            pen = QPen(QColor("#FFFFFF"), 1.9)
            pen.setCapStyle(Qt.RoundCap)
            pen.setJoinStyle(Qt.RoundJoin)
            p.setPen(pen)
            path = QPainterPath(QPoint(6.4, 10.4))
            path.lineTo(9, 13)
            path.lineTo(13.8, 7.4)
            p.drawPath(path)
        else:
            p.setPen(QPen(QColor("#E7C6CF"), 1.5))
            p.setBrush(QBrush(QColor("#FFFFFF")))
            p.drawEllipse(rect)
        p.end()


class MinuteBar(QWidget):
    """할 일 진행률 막대"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(5)
        self.setMinimumWidth(60)
        self._ratio = 0.0
        self._accent = RED

    def set_ratio(self, r: float, accent: str = RED):
        self._ratio = max(0.0, min(1.0, r))
        self._accent = accent
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        h = self.height()
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(QColor("#F7E4E8")))
        p.drawRoundedRect(QRectF(0, 0, self.width(), h), h / 2, h / 2)
        if self._ratio > 0:
            p.setBrush(QBrush(QColor(self._accent)))
            p.drawRoundedRect(QRectF(0, 0, max(h, self.width() * self._ratio), h), h / 2, h / 2)
        p.end()


class OpacitySlider(QWidget):
    """투명도 슬라이더 — 얇은 트랙 + 동그란 핸들 (직접 그리기)"""

    valueChanged = Signal(int)

    def __init__(self, value: int = 100, parent=None):
        super().__init__(parent)
        self.setFixedSize(62, 20)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self._value = value
        self.setToolTip("투명도")
        self._dragging = False

    def value(self) -> int:
        return self._value

    def setValue(self, v: int):
        v = max(60, min(100, int(v)))
        if v == self._value:
            return
        self._value = v
        self.setToolTip(f"투명도 {v}%")
        self.update()
        self.valueChanged.emit(v)

    def _pos_rect(self) -> QRectF:
        return QRectF(6, self.height() / 2 - 2, self.width() - 12, 4)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        track = self._pos_rect()
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(QColor("#F2D3DA")))
        p.drawRoundedRect(track, 2, 2)
        t = (self._value - 60) / 40.0
        fill_w = track.width() * t
        if fill_w > 0:
            p.setBrush(QBrush(QColor(RED)))
            p.drawRoundedRect(QRectF(track.left(), track.top(), max(4.0, fill_w), 4), 2, 2)
        cx = track.left() + fill_w
        cy = self.height() / 2
        p.setBrush(QBrush(QColor("#FFFFFF")))
        p.setPen(QPen(QColor(RED), 1.6))
        p.drawEllipse(QPointF(cx, cy), 5.0, 5.0)
        p.end()

    def _set_from_x(self, x: float):
        track = self._pos_rect()
        t = (x - track.left()) / max(1.0, track.width())
        self.setValue(round(60 + max(0.0, min(1.0, t)) * 40))

    def mousePressEvent(self, e):
        self._dragging = True
        self._set_from_x(e.position().x())

    def mouseMoveEvent(self, e):
        if self._dragging:
            self._set_from_x(e.position().x())

    def mouseReleaseEvent(self, e):
        self._dragging = False

    def wheelEvent(self, e):
        self.setValue(self._value + (2 if e.angleDelta().y() > 0 else -2))

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Left, Qt.Key_Down):
            self.setValue(self._value - 2)
        elif e.key() in (Qt.Key_Right, Qt.Key_Up):
            self.setValue(self._value + 2)
        else:
            super().keyPressEvent(e)


class Swatch(QToolButton):
    def __init__(self, key: str, color: str, parent=None):
        super().__init__(parent)
        self.key = key
        self.setFixedSize(20, 20)
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.NoFocus)
        self._color = QColor(color)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        if self.isChecked():
            p.setPen(QPen(QColor(RED), 1.6))
            p.setBrush(QBrush(self._color))
            p.drawEllipse(QRectF(1.2, 1.2, 15.6, 15.6))
            p.setPen(QPen(QColor("#FFFFFF"), 1.8))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(QRectF(4.6, 4.6, 8.8, 8.8))
        else:
            p.setPen(QPen(QColor(0, 0, 0, 30), 1))
            p.setBrush(QBrush(self._color))
            p.drawEllipse(QRectF(3.2, 3.2, 11.6, 11.6))
        p.end()


# ---------------------------------------------------------------------------
# 할 일 / 디데이 행
# ---------------------------------------------------------------------------
class TodoRow(QFrame):
    changed = Signal()
    removed = Signal(str)

    def __init__(self, item: dict, theme: dict, parent=None):
        super().__init__(parent)
        self.item = item
        self.theme = theme
        self.setObjectName("todoRow")
        self.setFixedHeight(30)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(4, 1, 2, 1)
        lay.setSpacing(8)

        self.check = CircleCheck(theme["accent"])
        self.check.setChecked(bool(item.get("done")))
        self.check.stateChanged.connect(self._toggle)

        self.edit = QLineEdit(item.get("text", ""))
        self.edit.setObjectName("todoEdit")
        self.edit.setPlaceholderText("할 일을 적어 주세요")
        self.edit.textEdited.connect(self._text_changed)
        self.edit.returnPressed.connect(self._focus_next)

        self.del_btn = IconButton(icon_close("#C9A9B0", 3.0), "삭제", 22, 10)
        self.del_btn.clicked.connect(lambda: self.removed.emit(self.item["id"]))
        self.del_btn.setVisible(False)

        lay.addWidget(self.check)
        lay.addWidget(self.edit, 1)
        lay.addWidget(self.del_btn)
        self._restyle()

    def _restyle(self):
        done = self.check.isChecked()
        f = self.edit.font()
        f.setStrikeOut(done)
        self.edit.setFont(f)
        self.edit.setStyleSheet(
            "QLineEdit#todoEdit { border: none; background: transparent;"
            " padding: 1px 0; font-size: 12px;"
            f" color: {TEXT_MUTED if done else self.theme['text']}; }}"
        )

    def _toggle(self, _state):
        self.item["done"] = self.check.isChecked()
        self._restyle()
        self.changed.emit()

    def _text_changed(self, text):
        self.item["text"] = text
        self.changed.emit()

    def _focus_next(self):
        self.changed.emit()

    def enterEvent(self, e):
        self.del_btn.setVisible(True)

    def leaveEvent(self, e):
        self.del_btn.setVisible(False)


class DDayRow(QFrame):
    removed = Signal(str)

    def __init__(self, item: dict, theme: dict, parent=None):
        super().__init__(parent)
        self.item = item
        self.setObjectName("ddayRow")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 8, 6, 8)
        lay.setSpacing(10)

        try:
            target = datetime.strptime(item.get("date", ""), "%Y-%m-%d").date()
        except ValueError:
            target = date.today()
        left = (target - date.today()).days
        if left == 0:
            label, color = "D-DAY", RED
        elif left > 0:
            label, color = f"D-{left}", RED
        else:
            label, color = f"D+{-left}", "#BB9AA2"

        chip = QLabel(label)
        chip.setAlignment(Qt.AlignCenter)
        chip.setFixedSize(56, 26)
        chip.setStyleSheet(
            f"color:#FFFFFF; background:{color}; border-radius:9px;"
            " font-size:11px; font-weight:800;"
        )

        col = QVBoxLayout()
        col.setSpacing(1)
        title = QLabel(item.get("label", "디데이"))
        title.setStyleSheet(f"color:{theme['text']}; font-size:12px; font-weight:700;")
        bits = [f"{target.year}.{target.month:02d}.{target.day:02d}"]
        if item.get("alarm"):
            bits.append(f"{item['alarm']} 알림")
        sub = QLabel("  ·  ".join(bits))
        sub.setStyleSheet("color:#AA8A92; font-size:10px;")
        col.addWidget(title)
        col.addWidget(sub)

        del_btn = IconButton(icon_close("#C9A9B0", 3.0), "삭제", 22, 10)
        del_btn.clicked.connect(lambda: self.removed.emit(self.item["id"]))

        lay.addWidget(chip)
        lay.addLayout(col, 1)
        lay.addWidget(del_btn)


# ---------------------------------------------------------------------------
# 알림 토스트
# ---------------------------------------------------------------------------
class Toast(QWidget):
    def __init__(self, title: str, body: str):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setFixedSize(310, 98)

        card = QFrame(self)
        card.setObjectName("toastCard")
        card.setGeometry(6, 6, 298, 86)
        lay = QHBoxLayout(card)
        lay.setContentsMargins(12, 10, 14, 10)
        lay.setSpacing(10)

        icon = QLabel()
        pm = QPixmap(resource_path("assets/monchhichi_icon_256.png"))
        if not pm.isNull():
            icon.setPixmap(pm.scaled(44, 44, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        icon.setFixedSize(44, 44)

        col = QVBoxLayout()
        col.setSpacing(2)
        t = QLabel(title)
        t.setStyleSheet(f"color:{TEXT_DARK}; font-size:12px; font-weight:800;")
        b = QLabel(body)
        b.setWordWrap(True)
        b.setStyleSheet("color:#7C5F66; font-size:11px;")
        col.addWidget(t)
        col.addWidget(b)

        lay.addWidget(icon)
        lay.addLayout(col, 1)
        card.setStyleSheet(
            "QFrame#toastCard { background:#FFFFFF; border:1px solid #F3CBD3; border-radius:18px; }"
        )
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(30)
        shadow.setOffset(0, 6)
        shadow.setColor(QColor(190, 90, 110, 80))
        card.setGraphicsEffect(shadow)

        scr = QApplication.primaryScreen().availableGeometry()
        self.move(scr.right() - self.width() - 16, scr.bottom() - self.height() - 16)
        QTimer.singleShot(7000, self.close)

    def mousePressEvent(self, e):
        self.close()


# ---------------------------------------------------------------------------
# 디데이 추가 다이얼로그
# ---------------------------------------------------------------------------
class DDayDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("디데이 추가")
        self.setModal(True)
        self.setFixedWidth(300)
        self.setWindowIcon(QIcon(resource_path("assets/app_icon.ico")))
        self.setStyleSheet(
            f"""
            QDialog {{ background:#FFFFFF; }}
            QLabel {{ color:{TEXT_DARK}; font-size:12px; }}
            QLineEdit, QDateEdit, QTimeEdit {{
                border:1px solid #F2D3DA; border-radius:8px; padding:6px 8px;
                font-size:12px; background:#FFFDFD; color:{TEXT_DARK};
            }}
            QCheckBox {{ color:{TEXT_SOFT}; font-size:11.5px; }}
            QPushButton {{
                border:1px solid #F2D3DA; border-radius:8px; padding:6px 16px;
                background:#FFFFFF; color:{RED}; font-weight:700; font-size:11.5px;
            }}
            QPushButton:hover {{ background:{RED_TINT}; }}
            """
        )
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 14)
        lay.setSpacing(8)

        lay.addWidget(QLabel("무엇을 기다리고 있나요?"))
        self.name = QLineEdit()
        self.name.setPlaceholderText("예) 겨울 여행 준비물 챙기기")
        lay.addWidget(self.name)

        self.when = QDateEdit()
        self.when.setCalendarPopup(True)
        self.when.setDate(datetime.now().date())
        self.when.setDisplayFormat("yyyy-MM-dd")
        lay.addWidget(self.when)

        arow = QHBoxLayout()
        self.alarm_on = QCheckBox("시간 알림")
        self.alarm_time = QTimeEdit()
        self.alarm_time.setDisplayFormat("HH:mm")
        self.alarm_time.setTime(QTime(9, 0))
        self.alarm_time.setEnabled(False)
        self.alarm_on.toggled.connect(self.alarm_time.setEnabled)
        arow.addWidget(self.alarm_on)
        arow.addWidget(self.alarm_time, 1)
        lay.addLayout(arow)

        btns = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btns.button(QDialogButtonBox.Ok).setText("추가")
        btns.button(QDialogButtonBox.Cancel).setText("취소")
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        lay.addWidget(btns)

    def result_values(self):
        label = self.name.text().strip() or "디데이"
        d = self.when.date().toString("yyyy-MM-dd")
        alarm = self.alarm_time.time().toString("HH:mm") if self.alarm_on.isChecked() else ""
        return label, d, alarm


# ---------------------------------------------------------------------------
# 메모 창
# ---------------------------------------------------------------------------
class NoteWidget(QWidget):
    state_changed = Signal()
    request_new = Signal()
    request_close = Signal(str)

    HEADER_H = 44

    def __init__(self, state: dict, store: Store, ctrl: "App"):
        super().__init__(None, Qt.FramelessWindowHint | Qt.Window)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_DeleteOnClose, False)
        self.setWindowTitle(APP_NAME)
        self.setMinimumSize(330, 320)

        self.store = store
        self.ctrl = ctrl
        self.state = state
        self._drag_pos: QPoint | None = None
        self._rolled = bool(state.get("rolled", False))
        _g = state.get("geometry")
        self._normal_h = int(_g[3]) if isinstance(_g, list) and len(_g) == 4 else 566

        self.pm_kitty = QPixmap(resource_path("assets/monchhichi_kitty.png"))
        self.pm_icon = QPixmap(resource_path("assets/monchhichi_icon_256.png"))
        self.pm_tile = QPixmap(resource_path("assets/pattern/tile.png"))
        ico = QIcon(resource_path("assets/app_icon.ico"))
        self.setWindowIcon(ico if not ico.isNull() else QIcon(self.pm_icon))

        self._build_ui()
        self._apply_theme(save=False)
        self._restore_geometry()
        self._apply_opacity(int(self.state.get("opacity", 100)))
        if self.state.get("always_on_top", True):
            self.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        if self._rolled:
            QTimer.singleShot(0, lambda: self._set_rolled(True, save=False))

    # ----------------------------- UI -----------------------------
    def _build_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 8, 12, 12)
        outer.setSpacing(0)

        self.container = Container(self)
        self.container.tile = self.pm_tile
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(36)
        shadow.setOffset(0, 8)
        shadow.setColor(QColor(176, 104, 122, 85))
        self.container.setGraphicsEffect(shadow)
        outer.addWidget(self.container)

        root = QVBoxLayout(self.container)
        root.setContentsMargins(14, 9, 14, 12)
        root.setSpacing(7)

        # ---- 헤더 ----
        self.header = QFrame()
        self.header.setObjectName("header")
        self.header.setFixedHeight(self.HEADER_H)
        hl = QHBoxLayout(self.header)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.setSpacing(5)

        self.badge = QLabel()
        self.badge.setFixedSize(30, 30)
        if not self.pm_icon.isNull():
            self.badge.setPixmap(self.pm_icon.scaled(30, 30, Qt.KeepAspectRatio, Qt.SmoothTransformation))

        tbox = QVBoxLayout()
        tbox.setSpacing(0)
        self.title = QLabel(self.state.get("title") or "몬치치 메모지")
        self.title.setObjectName("titleLabel")
        self.subtitle = QLabel("MONCHHICHI  ·  ALL IN ONE")
        self.subtitle.setObjectName("subtitleLabel")
        tbox.addWidget(self.title)
        tbox.addWidget(self.subtitle)

        self.btn_pin = IconButton(icon_pin(RED), "항상 위에 고정", 26, 16)
        self.btn_pin.setCheckable(True)
        self.btn_pin.setChecked(bool(self.state.get("always_on_top", True)))
        self.btn_pin.setIcon(icon_pin(RED, True) if self.btn_pin.isChecked() else icon_pin("#C0A2A9", False))
        self.btn_pin.toggled.connect(self._toggle_pin)

        self.opacity = OpacitySlider(int(self.state.get("opacity", 100)))
        self.opacity.valueChanged.connect(self._change_opacity)

        self.btn_new = IconButton(icon_plus(RED), "새 메모 창")
        self.btn_new.clicked.connect(lambda: self.request_new.emit())

        self.btn_roll = IconButton(icon_chevron(RED, False), "접기 / 펼치기")
        self.btn_roll.clicked.connect(self.toggle_roll)

        self.btn_close = IconButton(icon_close("#B0858E"), "트레이로 숨기기")
        self.btn_close.clicked.connect(lambda: self.request_close.emit(self.state["id"]))

        hl.addWidget(self.badge)
        hl.addLayout(tbox)
        hl.addStretch(1)
        hl.addWidget(self.btn_pin)
        hl.addWidget(self.opacity)
        hl.addWidget(self.btn_new)
        hl.addWidget(self.btn_roll)
        hl.addWidget(self.btn_close)
        root.addWidget(self.header)

        # ---- 본문 ----
        self.body = QWidget()
        bl = QVBoxLayout(self.body)
        bl.setContentsMargins(0, 1, 0, 0)
        bl.setSpacing(7)

        self.tabbar = QFrame()
        self.tabbar.setObjectName("tabBar")
        self.tabbar.setFixedHeight(32)
        tl = QHBoxLayout(self.tabbar)
        tl.setContentsMargins(3, 3, 3, 3)
        tl.setSpacing(3)
        self.tab_group = QButtonGroup(self)
        self.tab_group.setExclusive(True)
        self.tab_buttons = []
        for i, label in enumerate(("메모", "할 일", "디데이")):
            b = QToolButton()
            b.setText(label)
            b.setCheckable(True)
            b.setObjectName("tabButton")
            b.setCursor(Qt.PointingHandCursor)
            b.setFocusPolicy(Qt.NoFocus)
            self.tab_group.addButton(b, i)
            tl.addWidget(b, 1)
            self.tab_buttons.append(b)
        self.tab_group.idClicked.connect(self._switch_tab)
        bl.addWidget(self.tabbar)

        self.stack = QStackedWidget()
        self.stack.addWidget(self._build_memo_page())
        self.stack.addWidget(self._build_todo_page())
        self.stack.addWidget(self._build_dday_page())
        bl.addWidget(self.stack, 1)
        root.addWidget(self.body, 1)

        self.grip = QSizeGrip(self.container)
        self.grip.setFixedSize(16, 16)
        self.grip.setStyleSheet("background: transparent;")
        self.grip.raise_()

        idx = {"memo": 0, "todo": 1, "dday": 2}.get(self.state.get("tab", "memo"), 0)
        self.tab_buttons[idx].setChecked(True)
        self.stack.setCurrentIndex(idx)

    def _card(self):
        card = QFrame()
        card.setObjectName("card")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(13, 12, 13, 10)
        lay.setSpacing(8)
        return card, lay

    def _build_memo_page(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        card, cl = self._card()

        self.memo = QTextEdit()
        self.memo.setObjectName("memoEdit")
        self.memo.setAcceptRichText(False)
        self.memo.setPlaceholderText(
            "여기에 적어 두세요.\n\n· 창을 드래그해 원하는 곳에 두고\n· 핀으로 항상 위에 고정할 수 있어요"
        )
        self.memo.setPlainText(self.state.get("memo", {}).get("text", ""))
        self.memo.textChanged.connect(self._memo_changed)
        cl.addWidget(self.memo, 1)

        foot = QWidget()
        foot.setFixedHeight(64)
        fl = QHBoxLayout(foot)
        fl.setContentsMargins(0, 0, 0, 0)
        fl.setSpacing(3)

        self.btn_smaller = IconButton(icon_letter(True), "글자 작게", 24, 14)
        self.btn_smaller.clicked.connect(lambda: self._change_font(-1))
        self.btn_bigger = IconButton(icon_letter(False), "글자 크게", 24, 14)
        self.btn_bigger.clicked.connect(lambda: self._change_font(+1))

        self.swatches = []
        swbox = QHBoxLayout()
        swbox.setSpacing(1)
        for key in THEME_ORDER:
            sw = Swatch(key, THEMES[key]["dot"])
            sw.setChecked(key == self.state.get("theme", "pink"))
            sw.clicked.connect(lambda _=False, k=key: self._set_theme(k))
            swbox.addWidget(sw)
            self.swatches.append(sw)

        self.btn_copy = QToolButton()
        self.btn_copy.setText("복사")
        self.btn_copy.setObjectName("smallButton")
        self.btn_copy.setCursor(Qt.PointingHandCursor)
        self.btn_copy.setFocusPolicy(Qt.NoFocus)
        self.btn_copy.clicked.connect(self._copy_memo)

        self.btn_paste = QToolButton()
        self.btn_paste.setText("붙여넣기")
        self.btn_paste.setObjectName("smallButton")
        self.btn_paste.setCursor(Qt.PointingHandCursor)
        self.btn_paste.setFocusPolicy(Qt.NoFocus)
        self.btn_paste.clicked.connect(self._paste_memo)

        self.mascot = QLabel()
        self.mascot.setFixedSize(62, 62)
        self.mascot.setAlignment(Qt.AlignBottom | Qt.AlignRight)
        if not self.pm_kitty.isNull():
            self.mascot.setPixmap(
                self.pm_kitty.scaled(62, 62, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            )
        kitty_shadow = QGraphicsDropShadowEffect(self)
        kitty_shadow.setBlurRadius(14)
        kitty_shadow.setOffset(0, 3)
        kitty_shadow.setColor(QColor(196, 96, 118, 90))
        self.mascot.setGraphicsEffect(kitty_shadow)

        fl.addWidget(self.btn_smaller)
        fl.addWidget(self.btn_bigger)
        fl.addSpacing(4)
        fl.addLayout(swbox)
        fl.addStretch(1)
        fl.addWidget(self.btn_copy)
        fl.addWidget(self.btn_paste)
        fl.addSpacing(2)
        fl.addWidget(self.mascot)
        cl.addWidget(foot)

        lay.addWidget(card)
        self._apply_memo_font(save=False)
        return page

    def _build_todo_page(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        card, cl = self._card()

        head = QHBoxLayout()
        head.setSpacing(8)
        self.todo_label = QLabel("0 / 0 완료")
        self.todo_label.setObjectName("progressLabel")
        self.todo_bar = MinuteBar()
        head.addWidget(self.todo_label)
        head.addWidget(self.todo_bar, 1)
        cl.addLayout(head)

        self.todo_scroll = QScrollArea()
        self.todo_scroll.setWidgetResizable(True)
        self.todo_scroll.setFrameShape(QFrame.NoFrame)
        self.todo_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.todo_holder = QWidget()
        self.todo_layout = QVBoxLayout(self.todo_holder)
        self.todo_layout.setContentsMargins(0, 0, 2, 0)
        self.todo_layout.setSpacing(1)
        self.todo_layout.addStretch(1)
        self.todo_scroll.setWidget(self.todo_holder)
        _make_transparent(self.todo_scroll, self.todo_holder)
        cl.addWidget(self.todo_scroll, 1)

        self.todo_input = QLineEdit()
        self.todo_input.setObjectName("addInput")
        self.todo_input.setPlaceholderText("+  할 일 추가하고 Enter")
        self.todo_input.returnPressed.connect(self._add_todo_from_input)
        cl.addWidget(self.todo_input)

        lay.addWidget(card)
        self._rebuild_todos()
        return page

    def _build_dday_page(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        card, cl = self._card()

        self.dday_scroll = QScrollArea()
        self.dday_scroll.setWidgetResizable(True)
        self.dday_scroll.setFrameShape(QFrame.NoFrame)
        self.dday_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.dday_holder = QWidget()
        self.dday_layout = QVBoxLayout(self.dday_holder)
        self.dday_layout.setContentsMargins(0, 0, 2, 0)
        self.dday_layout.setSpacing(6)
        self.dday_layout.addStretch(1)
        self.dday_scroll.setWidget(self.dday_holder)
        _make_transparent(self.dday_scroll, self.dday_holder)
        cl.addWidget(self.dday_scroll, 1)

        self.btn_dday = QToolButton()
        self.btn_dday.setText("+  디데이 추가")
        self.btn_dday.setObjectName("primaryButton")
        self.btn_dday.setCursor(Qt.PointingHandCursor)
        self.btn_dday.setFocusPolicy(Qt.NoFocus)
        self.btn_dday.clicked.connect(self._open_dday_dialog)
        cl.addWidget(self.btn_dday)

        lay.addWidget(card)
        self._rebuild_ddays()
        return page

    # ----------------------------- 테마 -----------------------------
    def theme(self) -> dict:
        return THEMES.get(self.state.get("theme", "pink"), THEMES["pink"])

    def _apply_theme(self, save: bool = True):
        t = self.theme()
        self.container.set_theme(t)
        self.setStyleSheet(
            f"""
            QToolButton#tabButton {{
                border: none; border-radius: 8px; color: #A6888F;
                font-size: 11.5px; font-weight: 700; background: transparent;
            }}
            QToolButton#tabButton:hover {{ color: {RED}; }}
            QToolButton#tabButton:checked {{
                background: #FFFFFF; color: {RED}; border: 1px solid {t['card_border']};
            }}
            QFrame#tabBar {{ background: {t['tab_bg']}; border-radius: 11px; }}
            QFrame#card {{
                background: {t['card']}; border: 1px solid {t['card_border']}; border-radius: 18px;
            }}
            QLabel#titleLabel {{ color: {t['text']}; font-size: 13px; font-weight: 800; }}
            QLabel#subtitleLabel {{ color: #C18793; font-size: 8px; font-weight: 700; }}
            QTextEdit#memoEdit {{
                border: none; background: transparent; color: {t['text']};
                selection-background-color: {RED_TINT}; selection-color: {t['text']};
            }}
            QToolButton#iconButton {{ border: none; border-radius: 8px; background: transparent; }}
            QToolButton#iconButton:hover {{ background: rgba(200, 35, 51, 0.09); }}
            QToolButton#smallButton {{
                border: 1px solid {t['card_border']}; border-radius: 8px; background: #FFFFFF;
                color: {t['accent']}; font-size: 10.5px; font-weight: 700; padding: 4px 9px;
            }}
            QToolButton#smallButton:hover {{ background: {RED_TINT}; }}
            QToolButton#primaryButton {{
                border: none; border-radius: 11px; background: {RED}; color: #FFFFFF;
                font-size: 11.5px; font-weight: 800; padding: 9px 10px;
            }}
            QToolButton#primaryButton:hover {{ background: {RED_SOFT}; }}
            QLabel#progressLabel {{ color: {t['accent']}; font-size: 10.5px; font-weight: 800; }}
            QLineEdit#addInput {{
                border: 1px dashed {t['card_border']}; border-radius: 9px; background: #FFFDFD;
                color: {t['text']}; font-size: 11.5px; padding: 6px 9px;
            }}
            QLineEdit#addInput:focus {{ border: 1px solid {RED}; background: #FFFFFF; }}
            QFrame#todoRow {{ border-radius: 8px; }}
            QFrame#todoRow:hover {{ background: #FFF6F8; }}
            QFrame#ddayRow {{ background: #FFF7F9; border: 1px solid {t['card_border']}; border-radius: 12px; }}
            QScrollArea {{ background: transparent; }}
            QScrollBar:vertical {{ width: 6px; background: transparent; margin: 2px 0; }}
            QScrollBar::handle:vertical {{ background: #F0CBD4; border-radius: 3px; min-height: 24px; }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0px; }}
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
            """
        )
        for sw in getattr(self, "swatches", []):
            sw.setChecked(sw.key == self.state.get("theme", "pink"))
        for b in getattr(self, "tab_buttons", []):
            b.style().unpolish(b)
            b.style().polish(b)
            b.update()
        if save:
            self._touch(immediate=True)

    def _set_theme(self, key: str):
        self.state["theme"] = key
        self._apply_theme()
        if hasattr(self, "todo_layout"):
            self._rebuild_todos()
        if hasattr(self, "dday_layout"):
            self._rebuild_ddays()

    def _restore_geometry(self):
        g = self.state.get("geometry")
        scr = QApplication.primaryScreen().availableGeometry()
        if isinstance(g, list) and len(g) == 4:
            x, y, w, h = [int(v) for v in g]
            w = max(w, self.minimumWidth())
            h = max(h, self.minimumHeight())
            self.resize(w, h)
            x = min(max(x, scr.left() - 30), scr.right() - 160)
            y = min(max(y, scr.top() - 10), scr.bottom() - 100)
            self.move(x, y)
            self._normal_h = h
        else:
            self.resize(404, 566)
            self.move(scr.right() - 404 - 64, scr.top() + 92)

    # ----------------------------- 저장 -----------------------------
    def to_state(self) -> dict:
        if not self._rolled:
            self.state["geometry"] = [self.x(), self.y(), self.width(), self.height()]
        self.state["opacity"] = int(self.opacity.value())
        self.state["always_on_top"] = bool(self.btn_pin.isChecked())
        self.state["rolled"] = bool(self._rolled)
        self.state["tab"] = ["memo", "todo", "dday"][self.stack.currentIndex()]
        self.state.setdefault("memo", {})
        self.state["memo"]["text"] = self.memo.toPlainText()
        self.state["memo"]["font_size"] = int(self.state["memo"].get("font_size", 13))
        return self.state

    def _touch(self, immediate: bool = False):
        if immediate:
            self.store.save_now()
        else:
            self.store.request_save()
        self.state_changed.emit()

    # ----------------------------- 메모 -----------------------------
    def _memo_changed(self):
        self.state.setdefault("memo", {})["text"] = self.memo.toPlainText()
        self._touch()

    def _apply_memo_font(self, save: bool = True):
        size = int(self.state.get("memo", {}).get("font_size", 13))
        f = QFont(self.memo.font())
        f.setPointSizeF(size)
        self.memo.setFont(f)
        self.memo.document().setDefaultFont(f)
        self.memo.document().setDocumentMargin(2)
        if save:
            self._touch(immediate=True)

    def _change_font(self, delta: int):
        cur = int(self.state.get("memo", {}).get("font_size", 13))
        self.state.setdefault("memo", {})["font_size"] = max(9, min(22, cur + delta))
        self._apply_memo_font()

    def _copy_memo(self):
        cur = self.memo.textCursor()
        text = cur.selectedText().replace("\u2029", "\n") if cur.hasSelection() else self.memo.toPlainText()
        QApplication.clipboard().setText(text)

    def _paste_memo(self):
        self.memo.insertPlainText(QApplication.clipboard().text())

    # ----------------------------- 할 일 -----------------------------
    def _todo_items(self) -> list:
        return self.state.setdefault("todos", [])

    def _rebuild_todos(self):
        while self.todo_layout.count() > 1:
            it = self.todo_layout.takeAt(0)
            w = it.widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()
        items = self._todo_items()
        if not items:
            hint = QLabel("아직 할 일이 없어요.\n아래에 첫 할 일을 적어 보세요.")
            hint.setAlignment(Qt.AlignCenter)
            hint.setStyleSheet("color:#C3A7AE; font-size:11px;")
            self.todo_layout.insertWidget(0, hint)
        for item in items:
            row = TodoRow(item, self.theme())
            row.setFixedHeight(30)
            row.changed.connect(self._on_todo_changed)
            row.removed.connect(self._remove_todo)
            self.todo_layout.insertWidget(self.todo_layout.count() - 1, row)
        self._update_progress()

    def _on_todo_changed(self):
        self._update_progress()
        self._touch()

    def _update_progress(self):
        items = self._todo_items()
        done = sum(1 for i in items if i.get("done"))
        total = len(items)
        if hasattr(self, "todo_label"):
            self.todo_label.setText(f"{done} / {total} 완료")
            self.todo_bar.set_ratio(done / total if total else 0.0, self.theme()["accent"])

    def _add_todo_from_input(self):
        text = self.todo_input.text().strip()
        if not text:
            return
        self.todo_input.clear()
        self.add_todo(text)

    def add_todo(self, text: str):
        self._todo_items().append({"id": uuid.uuid4().hex[:8], "text": text, "done": False})
        self._rebuild_todos()
        self._touch(immediate=True)

    def _remove_todo(self, tid: str):
        self.state["todos"] = [t for t in self._todo_items() if t["id"] != tid]
        self._rebuild_todos()
        self._touch(immediate=True)

    # ----------------------------- 디데이 -----------------------------
    def _dday_items(self) -> list:
        return self.state.setdefault("ddays", [])

    def _rebuild_ddays(self):
        while self.dday_layout.count() > 1:
            it = self.dday_layout.takeAt(0)
            w = it.widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()
        items = sorted(self._dday_items(), key=lambda d: d.get("date", "9999-99-99"))
        if not items:
            hint = QLabel("디데이를 추가해 보세요.\n시험·생일·여행까지 한눈에 볼 수 있어요.")
            hint.setAlignment(Qt.AlignCenter)
            hint.setStyleSheet("color:#C3A7AE; font-size:11px;")
            self.dday_layout.insertWidget(0, hint)
        for item in items:
            row = DDayRow(item, self.theme())
            row.removed.connect(self._remove_dday)
            self.dday_layout.insertWidget(self.dday_layout.count() - 1, row)

    def _open_dday_dialog(self):
        dlg = DDayDialog(self)
        if dlg.exec():
            label, d, alarm = dlg.result_values()
            self._dday_items().append(
                {"id": uuid.uuid4().hex[:8], "label": label, "date": d,
                 "alarm": alarm, "notified": ""}
            )
            self._rebuild_ddays()
            self._touch(immediate=True)

    def _remove_dday(self, did: str):
        self.state["ddays"] = [d for d in self._dday_items() if d["id"] != did]
        self._rebuild_ddays()
        self._touch(immediate=True)

    def check_alarms(self) -> Toast | None:
        now = datetime.now()
        today = now.strftime("%Y-%m-%d")
        for d in self._dday_items():
            if not d.get("alarm") or d.get("notified") == today or d.get("date") != today:
                continue
            try:
                hh, mm = [int(v) for v in d["alarm"].split(":")]
            except ValueError:
                continue
            if (now.hour, now.minute) >= (hh, mm):
                d["notified"] = today
                self._touch(immediate=True)
                toast = Toast("몬치치 알림", f"{d.get('label', '디데이')} · 오늘 {d['alarm']}")
                toast.show()
                return toast
        return None

    # ----------------------------- 헤더 동작 -----------------------------
    def _toggle_pin(self, on: bool):
        self.btn_pin.setIcon(icon_pin(RED, True) if on else icon_pin("#C0A2A9", False))
        self.setWindowFlag(Qt.WindowStaysOnTopHint, bool(on))
        self.show()
        self._touch(immediate=True)

    def _change_opacity(self, value: int):
        self.state["opacity"] = int(value)
        self._apply_opacity(value)
        self._touch()

    def _apply_opacity(self, value: int):
        self.setWindowOpacity(max(0.6, min(1.0, value / 100.0)))

    def toggle_roll(self):
        self._set_rolled(not self._rolled)

    def _set_rolled(self, on: bool, save: bool = True):
        self._rolled = on
        if on:
            if self.height() > self.HEADER_H + 44:
                self._normal_h = self.height()
            self.setMinimumSize(300, self.HEADER_H + 44)
            self.body.setVisible(False)
            self.resize(self.width(), self.HEADER_H + 44)
        else:
            self.setMinimumSize(330, 320)
            self.body.setVisible(True)
            self.resize(self.width(), max(self._normal_h, 320))
        self.btn_roll.setIcon(icon_chevron(RED, up=on))
        if save:
            self._touch(immediate=True)

    def _switch_tab(self, idx: int):
        self.stack.setCurrentIndex(idx)
        self._touch(immediate=True)

    # ----------------------------- 창 이동 / 크기 -----------------------------
    def _in_header(self, pos: QPoint) -> bool:
        top = self.header.mapTo(self, QPoint(0, 0)).y()
        return top <= pos.y() <= top + self.HEADER_H + 4

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and self._in_header(e.position().toPoint()):
            self._drag_pos = e.globalPosition().toPoint() - self.frameGeometry().topLeft()
            e.accept()

    def mouseMoveEvent(self, e):
        if self._drag_pos is not None and e.buttons() & Qt.LeftButton:
            self.move(e.globalPosition().toPoint() - self._drag_pos)
            e.accept()

    def mouseReleaseEvent(self, e):
        if self._drag_pos is not None:
            self._drag_pos = None
            self._touch(immediate=True)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if hasattr(self, "grip"):
            self.grip.move(self.container.width() - 26, self.container.height() - 26)
            self.grip.raise_()
        self._update_progress()

    def closeEvent(self, e):
        e.ignore()
        self.request_close.emit(self.state["id"])


# ---------------------------------------------------------------------------
# 앱 컨트롤러
# ---------------------------------------------------------------------------
class App:
    def __init__(self, argv):
        self.qapp = QApplication(argv)
        self.qapp.setApplicationName(APP_NAME)
        self.qapp.setApplicationDisplayName(APP_NAME)
        self.qapp.setQuitOnLastWindowClosed(False)
        icon = QIcon(resource_path("assets/app_icon.ico"))
        self.qapp.setWindowIcon(icon)

        # 한글 폰트: 윈도우에서는 맑은 고딕, 없으면 Noto 계열로 폴백
        families = set(QFontDatabase.families())
        for fam in ("Malgun Gothic", "맑은 고딕", "Apple SD Gothic Neo", "Noto Sans CJK KR", "Noto Sans KR"):
            if fam in families:
                base = QFont(fam)
                base.setPointSizeF(9.5)
                self.qapp.setFont(base)
                break

        self.store = Store(DATA_FILE)
        self.store.set_collector(self._collect)
        self.notes: list[NoteWidget] = []
        self._toasts: list[Toast] = []

        self._build_tray()

        self._alarm_timer = QTimer()
        self._alarm_timer.setInterval(20000)
        self._alarm_timer.timeout.connect(self._check_alarms)
        self._alarm_timer.start()

        states = self.store.data().get("notes") or []
        if not states:
            states = [self._new_state()]
        for st in states:
            self._spawn(st)

        if os.environ.get("MONCHHICHI_SELFTEST"):
            QTimer.singleShot(1500, self.qapp.quit)

    # ---- 창 관리 ----
    @staticmethod
    def _new_state() -> dict:
        return {
            "id": uuid.uuid4().hex[:10],
            "title": "몬치치 메모지",
            "geometry": None,
            "opacity": 100,
            "always_on_top": True,
            "rolled": False,
            "theme": "pink",
            "tab": "memo",
            "memo": {
                "text": "몬치치 메모지에 오신 걸 환영해요!\n\n· 창을 드래그해 원하는 곳에 두세요\n· 헤더의 핀을 누르면 항상 위에 떠요\n· 투명도 슬라이더로 60~100% 조절",
                "font_size": 13,
            },
            "todos": [],
            "ddays": [],
        }

    def _spawn(self, state: dict) -> NoteWidget:
        w = NoteWidget(state, self.store, self)
        w.state_changed.connect(lambda: None)
        w.request_new.connect(self.create_note)
        w.request_close.connect(self.hide_note)
        self.notes.append(w)
        w.show()
        if len(self.notes) > 1 and not state.get("geometry"):
            prev = self.notes[-2]
            w.move(prev.x() + 34, prev.y() + 34)
        return w

    def create_note(self):
        st = self._new_state()
        st["memo"]["text"] = ""
        w = self._spawn(st)
        self.store.save_now()
        return w

    def hide_note(self, nid: str):
        for w in self.notes:
            if w.state["id"] == nid:
                w.hide()
        self.store.save_now()

    def show_all(self):
        for w in self.notes:
            w.show()
            w.raise_()

    def _collect(self) -> list:
        return [w.to_state() for w in self.notes if w is not None]

    # ---- 트레이 ----
    def _build_tray(self):
        if not QSystemTrayIcon.isSystemTrayAvailable():
            self.tray = None
            return
        icon = QIcon(resource_path("assets/app_icon.ico"))
        self.tray = QSystemTrayIcon(icon)
        self.tray.setToolTip(APP_NAME)
        menu = QMenu()
        a_open = QAction("열기", menu)
        a_open.triggered.connect(self.show_all)
        a_new = QAction("새 메모", menu)
        a_new.triggered.connect(self.create_note)
        a_quit = QAction("종료", menu)
        a_quit.triggered.connect(self.quit)
        menu.addAction(a_open)
        menu.addAction(a_new)
        menu.addSeparator()
        menu.addAction(a_quit)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._tray_activated)
        self.tray.show()

    def _tray_activated(self, reason):
        if reason == QSystemTrayIcon.DoubleClick:
            self.show_all()

    # ---- 알림 ----
    def _check_alarms(self):
        for w in self.notes:
            try:
                toast = w.check_alarms()
                if toast is not None:
                    self._toasts.append(toast)
            except Exception as exc:  # noqa: BLE001
                print("[alarm]", exc)

    # ---- 종료 ----
    def quit(self):
        self.store.save_now()
        self.qapp.quit()

    def run(self):
        try:
            return self.qapp.exec()
        finally:
            self.store.save_now()


def main():
    if sys.platform == "win32":
        try:
            import ctypes

            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Pickle.MonchhichiMemo")
        except Exception:  # noqa: BLE001
            pass
    app = App(sys.argv)
    sys.exit(app.run())


if __name__ == "__main__":
    main()
