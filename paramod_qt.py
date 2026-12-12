#!/usr/bin/env python3
"""paramod GUI in Qt (PySide6) mit Glas-Optik und Vorschaubildern.

Der Glas-Look ist vom Stil „Liquid Glass“ inspiriert, nichts davon ist kopiert: ein farbiger,
weichgezeichneter Hintergrund, darüber milchige, abgerundete Flächen mit hellem Rand.
Die Milchglas-Unschärfe rechnet paramod selbst (der Hintergrund wird verkleinert und wieder
vergrößert), deshalb sieht es überall gleich aus, auch ohne Compositor.

Optional „Echter Durchblick“ (Einstellungen): Fenster wird halbtransparent, der Desktop scheint
durch. Unscharf wird es dahinter nur, wenn der Compositor mitspielt (KDE unter X11: ja, dafür
setzt paramod den Hinweis per xprop; GNOME: nein, dann eben klar durchsichtig).

Fehlt PySide6, startet paramod automatisch die alte Tkinter-Oberfläche (paramod_gui.py).
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import (QEvent, QObject, QPoint, QRectF, QRunnable, QSize, Qt, QThreadPool, QTimer,
                            Signal)
from PySide6.QtGui import (QBrush, QColor, QFont, QGuiApplication, QIcon, QImage,
                           QLinearGradient, QPainter, QPainterPath, QPen, QPixmap,
                           QRadialGradient)
from PySide6.QtNetwork import QLocalServer
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QComboBox, QFileDialog, QFrame,
                               QGraphicsDropShadowEffect, QGridLayout, QHBoxLayout, QInputDialog,
                               QLabel, QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMenu,
                               QMessageBox, QProgressBar, QPushButton, QScrollArea, QSizePolicy,
                               QStackedWidget, QStyle, QStyledItemDelegate, QVBoxLayout, QWidget,
                               QCheckBox)

sys.path.insert(0, str(Path(__file__).resolve().parent))
import paramod as pm  # noqa: E402
import paramod_browse as br  # noqa: E402
import paramod_curseforge as cf  # noqa: E402
import paramod_nexus as nx  # noqa: E402
import paramod_previews as pv  # noqa: E402

KIND_LABEL = {"mod": "Mod", "plugin": "Script (BepInEx)", "framework": "Framework",
              "workshop": "Workshop"}
TEXT = QColor(244, 246, 252)
MUTED = QColor(244, 246, 252, 150)
ACCENT = QColor(124, 156, 255)
OK, WARN, BAD = QColor(95, 211, 141), QColor(240, 179, 91), QColor(239, 111, 111)
RADIUS = 20

STYLE = """
* { color: rgba(244,246,252,235); font-size: 10pt; }
QMainWindow, QStackedWidget, QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; }
QLabel[muted="true"] { color: rgba(244,246,252,150); }
QLabel[h1="true"] { font-size: 19pt; font-weight: 700; }
QLabel[h2="true"] { font-size: 12pt; font-weight: 650; }
QPushButton {
  background: rgba(255,255,255,26); border: 1px solid rgba(255,255,255,46);
  border-top-color: rgba(255,255,255,80); border-radius: 14px; padding: 7px 16px;
}
QPushButton:hover { background: rgba(255,255,255,44); }
QPushButton:pressed { background: rgba(255,255,255,18); }
QPushButton:disabled { color: rgba(244,246,252,90); background: rgba(255,255,255,10);
  border-color: rgba(255,255,255,20); }
QPushButton[accent="true"] {
  background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 rgba(150,178,255,235), stop:1 rgba(108,140,250,225));
  border: 1px solid rgba(255,255,255,110); color: #0d1226; font-weight: 600;
}
QPushButton[accent="true"]:hover { background: rgba(165,190,255,245); }
QPushButton[accent="true"]:disabled { background: rgba(124,156,255,60); color: rgba(13,18,38,140); }
QPushButton[tab="true"] { background: transparent; border: 1px solid transparent; border-radius: 16px;
  padding: 7px 20px; color: rgba(244,246,252,165); }
QPushButton[tab="true"]:hover { color: white; background: rgba(255,255,255,20); }
QPushButton[tab="true"]:checked { color: white; background: rgba(255,255,255,52);
  border: 1px solid rgba(255,255,255,90); }
QLineEdit { background: rgba(0,0,0,55); border: 1px solid rgba(255,255,255,40); border-radius: 12px;
  padding: 7px 10px; selection-background-color: rgba(124,156,255,160); }
QLineEdit:focus { border-color: rgba(150,178,255,200); }
QListWidget { background: transparent; border: none; outline: 0; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 6px 2px; }
QScrollBar::handle:vertical { background: rgba(255,255,255,60); border-radius: 3px; min-height: 30px; }
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page { background: none; height: 0; }
QProgressBar { background: rgba(255,255,255,25); border: none; border-radius: 3px; max-height: 6px; }
QProgressBar::chunk { background: rgba(150,178,255,230); border-radius: 3px; }
QMessageBox, QInputDialog, QFileDialog { background: #1d2033; }
QMenu { background: transparent; border: none; padding: 8px; }
QMenu::item { padding: 7px 22px 7px 14px; border-radius: 9px; background: transparent; }
QMenu::item:selected { background: rgba(255,255,255,46); }
QMenu::item:disabled { color: rgba(244,246,252,90); }
QMenu::separator { height: 1px; background: rgba(255,255,255,34); margin: 5px 10px; }
QCheckBox::indicator { width: 18px; height: 18px; border-radius: 6px;
  border: 1px solid rgba(255,255,255,90); background: rgba(255,255,255,20); }
QCheckBox::indicator:checked { background: rgba(124,156,255,220); }
QComboBox { background: rgba(0,0,0,55); border: 1px solid rgba(255,255,255,40); border-radius: 12px;
  padding: 6px 30px 6px 12px; min-width: 110px; combobox-popup: 0; }
QComboBox:hover { border-color: rgba(150,178,255,160); }
QComboBox:on { border-color: rgba(150,178,255,200); background: rgba(255,255,255,22); }
QComboBox::drop-down { border: none; width: 26px; }
QComboBox::down-arrow { image: none; width: 0; height: 0; }
QComboBoxPrivateContainer { background: transparent; border: none; }
QComboBox QAbstractItemView { background: transparent; border: none; outline: 0; padding: 6px;
  selection-background-color: transparent; }
QComboBox QAbstractItemView::item { padding: 6px 12px; border-radius: 9px; min-height: 20px; }
QComboBox QAbstractItemView::item:hover { background: rgba(255,255,255,34); }
QComboBox QAbstractItemView::item:selected { background: rgba(124,156,255,120); color: white; }
"""


def open_path(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)
    subprocess.Popen(["xdg-open", str(path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def prop(w: QWidget, **kv) -> QWidget:
    for k, v in kv.items():
        w.setProperty(k, v)
    return w


def label(text: str = "", wrap: bool = False, **kv) -> QLabel:
    lbl = prop(QLabel(text), **kv)
    lbl.setWordWrap(wrap)
    return lbl


def button(text: str, slot=None, accent: bool = False) -> QPushButton:
    b = QPushButton(text)
    if accent:
        b.setProperty("accent", True)
    if slot:
        b.clicked.connect(slot)
    b.setCursor(Qt.PointingHandCursor)
    b.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)  # Text nie abschneiden
    return b


# =========================================================================== Glas

class Backdrop(QWidget):
    """Farbiger Hintergrund mit weichen Lichtflecken. Liefert auch die weichgezeichnete Fassung,
    aus der die Glasflächen ihr „Milchglas“ ausschneiden."""

    BLOBS = ((0.12, 0.10, 0.55, (79, 124, 255)), (0.88, 0.18, 0.50, (162, 91, 255)),
             (0.70, 0.92, 0.60, (46, 197, 182)), (0.10, 0.85, 0.45, (255, 111, 174)),
             (0.48, 0.45, 0.35, (255, 186, 92)))

    def __init__(self, see_through: bool = False) -> None:
        super().__init__()
        self.see_through = see_through
        self._sharp: QPixmap | None = None
        self._blur: QPixmap | None = None

    def _render(self) -> None:
        w, h = max(self.width(), 1), max(self.height(), 1)
        img = QImage(w, h, QImage.Format_ARGB32_Premultiplied)
        img.fill(Qt.transparent)
        p = QPainter(img)
        p.setRenderHint(QPainter.Antialiasing)
        base = QLinearGradient(0, 0, w, h)
        a = 150 if self.see_through else 255
        base.setColorAt(0, QColor(14, 17, 34, a))
        base.setColorAt(1, QColor(26, 16, 44, a))
        p.fillRect(0, 0, w, h, base)
        for x, y, r, (cr, cg, cb) in self.BLOBS:
            rad = r * max(w, h)
            g = QRadialGradient(x * w, y * h, rad)
            g.setColorAt(0, QColor(cr, cg, cb, 150 if self.see_through else 170))
            g.setColorAt(1, QColor(cr, cg, cb, 0))
            p.fillRect(0, 0, w, h, g)
        p.end()
        self._sharp = QPixmap.fromImage(img)
        # Billige, aber hübsche Unschärfe: stark verkleinern, glatt wieder hochskalieren (zweimal).
        small = img.scaled(max(w // 28, 1), max(h // 28, 1), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        mid = small.scaled(max(w // 6, 1), max(h // 6, 1), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        self._blur = QPixmap.fromImage(mid.scaled(w, h, Qt.IgnoreAspectRatio, Qt.SmoothTransformation))

    def blurred(self) -> QPixmap:
        if self._blur is None or self._blur.size() != self.size():
            self._render()
        return self._blur

    def resizeEvent(self, e) -> None:  # noqa: N802
        self._sharp = self._blur = None
        super().resizeEvent(e)

    def paintEvent(self, e) -> None:  # noqa: N802
        if self._sharp is None or self._sharp.size() != self.size():
            self._render()
        p = QPainter(self)
        p.setCompositionMode(QPainter.CompositionMode_Source)
        p.drawPixmap(0, 0, self._sharp)


class Glass(QFrame):
    """Milchglas-Fläche: weichgezeichneter Hintergrund, heller Schimmer oben, feiner Lichtrand."""

    def __init__(self, radius: int = RADIUS, tint: int = 22, shadow: bool = True) -> None:
        super().__init__()
        self.radius, self.tint = radius, tint
        self.setAttribute(Qt.WA_TranslucentBackground)
        if shadow:
            fx = QGraphicsDropShadowEffect(self)
            fx.setBlurRadius(36)
            fx.setOffset(0, 10)
            fx.setColor(QColor(0, 0, 0, 90))
            self.setGraphicsEffect(fx)

    def _backdrop(self) -> Backdrop | None:
        w = self.parentWidget()
        while w is not None and not isinstance(w, Backdrop):
            w = w.parentWidget()
        return w

    def paintEvent(self, e) -> None:  # noqa: N802
        p = QPainter(self)
        bd = self._backdrop()
        paint_glass(p, self, self.radius, self.tint, bd, self.mapTo(bd, QPoint(0, 0)) if bd else None)


def paint_glass(p: QPainter, w: QWidget, radius: float, tint: int, bd: "Backdrop | None",
                off: QPoint | None, base: QColor | None = None) -> None:
    """Milchglas malen: Ausschnitt des weichgezeichneten Hintergrunds, Tönung, Schimmer, Lichtrand.
    base: deckende Grundfarbe darunter (für Popups, die über den Fensterrand ragen können)."""
    p.setRenderHint(QPainter.Antialiasing)
    r = QRectF(w.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
    path = QPainterPath()
    path.addRoundedRect(r, radius, radius)
    p.save()
    p.setClipPath(path)
    if base is not None:
        p.fillPath(path, base)
    if bd is not None and off is not None:
        p.drawPixmap(0, 0, bd.blurred(), off.x(), off.y(), w.width(), w.height())
    p.fillPath(path, QColor(255, 255, 255, tint))
    sheen = QLinearGradient(0, 0, 0, min(w.height(), 140))
    sheen.setColorAt(0, QColor(255, 255, 255, 38))
    sheen.setColorAt(1, QColor(255, 255, 255, 0))
    p.fillPath(path, sheen)
    p.restore()
    edge = QLinearGradient(0, 0, 0, w.height())
    edge.setColorAt(0, QColor(255, 255, 255, 120))
    edge.setColorAt(0.5, QColor(255, 255, 255, 35))
    edge.setColorAt(1, QColor(255, 255, 255, 70))
    p.setPen(QPen(QBrush(edge), 1))
    p.drawPath(path)


POPUP_RADIUS = 14
POPUP_BASE = QColor(24, 26, 46, 228)  # dunkler Grund, damit Text auch über dem Fensterrand lesbar bleibt


def _popup_backdrop(anchor: QWidget | None) -> "Backdrop | None":
    win = anchor.window() if anchor is not None else None
    if win is None:
        return None
    return win if isinstance(win, Backdrop) else win.findChild(Backdrop)


def _paint_popup_glass(popup: QWidget, anchor: QWidget | None) -> None:
    """Popups sind eigene Fenster: den Glas-Ausschnitt über globale Koordinaten aus dem Hauptfenster holen."""
    p = QPainter(popup)
    p.setCompositionMode(QPainter.CompositionMode_Source)
    p.fillRect(popup.rect(), Qt.transparent)
    p.setCompositionMode(QPainter.CompositionMode_SourceOver)
    bd = _popup_backdrop(anchor)
    off = bd.mapFromGlobal(popup.mapToGlobal(QPoint(0, 0))) if bd is not None else None
    paint_glass(p, popup, POPUP_RADIUS, 18, bd, off, POPUP_BASE)
    p.end()


def _make_translucent_popup(w: QWidget) -> None:
    w.setWindowFlags(w.windowFlags() | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
    w.setAttribute(Qt.WA_TranslucentBackground)
    w.setAutoFillBackground(False)


class GlassMenu(QMenu):
    """Kontextmenü im Glas-Look statt grauem Rechteck."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        _make_translucent_popup(self)

    def paintEvent(self, e) -> None:  # noqa: N802
        _paint_popup_glass(self, self.parentWidget())
        super().paintEvent(e)


class _PopupPainter(QObject):
    """Malt den Glas-Hintergrund in Qts internen Dropdown-Container (eigene Klasse gibt's dafür nicht)."""

    def __init__(self, combo: QComboBox) -> None:
        super().__init__(combo)
        self.combo = combo

    def eventFilter(self, obj, e) -> bool:  # noqa: N802
        if e.type() == QEvent.Paint:
            _paint_popup_glass(obj, self.combo)
            return True  # Qts eigener (eckiger) Rahmen bleibt weg
        return False


class GlassCombo(QComboBox):
    """Dropdown, dessen Liste aussieht wie der Rest: abgerundet, milchig, mit eigenem Pfeil."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setCursor(Qt.PointingHandCursor)
        self.setItemDelegate(QStyledItemDelegate(self))  # sonst ignoriert Fusion das ::item-Styling
        self.setMaxVisibleItems(16)  # alle Paralives-Kategorien ohne Scrollen
        view = self.view()
        view.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        view.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        view.viewport().setAutoFillBackground(False)
        container = view.window()
        _make_translucent_popup(container)
        container.setContentsMargins(0, 0, 0, 0)
        container.installEventFilter(_PopupPainter(self))

    def showPopup(self) -> None:  # noqa: N802
        # Liste darf breiter sein als das Feld, damit lange Kategorienamen nicht abgeschnitten werden.
        fm = self.fontMetrics()
        widest = max((fm.horizontalAdvance(self.itemText(i)) for i in range(self.count())), default=0)
        self.view().setMinimumWidth(max(self.width(), widest + 60))
        super().showPopup()

    def paintEvent(self, e) -> None:  # noqa: N802
        super().paintEvent(e)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor(244, 246, 252, 200 if self.isEnabled() else 90), 1.6,
                      Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        cx, cy = self.width() - 17, self.height() / 2
        path = QPainterPath()
        path.moveTo(cx - 4.5, cy - 2)
        path.lineTo(cx, cy + 2.5)
        path.lineTo(cx + 4.5, cy - 2)
        p.drawPath(path)


def glass_box(layout_cls=QVBoxLayout, margins=(18, 16, 18, 16), **kw) -> tuple[Glass, QVBoxLayout]:
    g = Glass(**kw)
    lay = layout_cls(g)
    lay.setContentsMargins(*margins)
    lay.setSpacing(8)
    return g, lay


def rounded_pixmap(src: QPixmap, size: QSize, radius: int) -> QPixmap:
    """Bild zuschneiden (füllend, mittig) und Ecken abrunden."""
    scaled = src.scaled(size, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
    out = QPixmap(size)
    out.fill(Qt.transparent)
    p = QPainter(out)
    p.setRenderHint(QPainter.Antialiasing)
    path = QPainterPath()
    path.addRoundedRect(QRectF(0, 0, size.width(), size.height()), radius, radius)
    p.setClipPath(path)
    p.drawPixmap((size.width() - scaled.width()) // 2, (size.height() - scaled.height()) // 2, scaled)
    p.end()
    return out


def placeholder(name: str, size: QSize, radius: int) -> QPixmap:
    """Kein Bild da? Dann ein Farbverlauf mit Anfangsbuchstaben. Farbe aus dem Namen, damit sie bleibt."""
    h = sum(name.encode()) % 360
    out = QPixmap(size)
    out.fill(Qt.transparent)
    p = QPainter(out)
    p.setRenderHint(QPainter.Antialiasing)
    g = QLinearGradient(0, 0, size.width(), size.height())
    g.setColorAt(0, QColor.fromHsv(h, 150, 210, 200))
    g.setColorAt(1, QColor.fromHsv((h + 50) % 360, 170, 120, 200))
    path = QPainterPath()
    path.addRoundedRect(QRectF(0, 0, size.width(), size.height()), radius, radius)
    p.fillPath(path, g)
    f = QFont()
    f.setPixelSize(int(size.height() * 0.45))
    f.setBold(True)
    p.setFont(f)
    p.setPen(QColor(255, 255, 255, 220))
    letter = next((c for c in name.removeprefix("workshop:") if c.isalnum()), "?").upper()
    p.drawText(QRectF(0, 0, size.width(), size.height()), Qt.AlignCenter, letter)
    p.end()
    return out


# =========================================================================== Hintergrund-Arbeit

class Bridge(QObject):
    progress = Signal(int, int)
    finished = Signal(object, object, object)  # ergebnis, fehler, callback-paar
    preview = Signal(str, str)                   # mod-name, bildpfad ("" = keins)
    image = Signal(str, str)                     # bild-url, lokaler pfad ("" = keins)
    bg = Signal(object, object, object)          # callback, ergebnis, fehler (leise Hintergrundarbeit)


class BgJob(QRunnable):
    """Wie Job, aber ohne Fortschrittsbalken und ohne die Oberfläche zu sperren (Suche, Kategorien)."""
    def __init__(self, fn, bridge: Bridge, callback) -> None:
        super().__init__()
        self.fn, self.bridge, self.callback = fn, bridge, callback

    def run(self) -> None:
        try:
            self.bridge.bg.emit(self.callback, self.fn(), None)
        except Exception as e:  # noqa: BLE001
            self.bridge.bg.emit(self.callback, None, e)


class ImageJob(QRunnable):
    def __init__(self, url: str, bridge: Bridge) -> None:
        super().__init__()
        self.url, self.bridge = url, bridge

    def run(self) -> None:
        try:
            path = pv._cached_download(self.url)
        except Exception:  # noqa: BLE001
            path = None
        self.bridge.image.emit(self.url, str(path or ""))


class Job(QRunnable):
    def __init__(self, fn, bridge: Bridge, callbacks) -> None:
        super().__init__()
        self.fn, self.bridge, self.callbacks = fn, bridge, callbacks

    def run(self) -> None:
        try:
            self.bridge.finished.emit(self.fn(), None, self.callbacks)
        except Exception as e:  # noqa: BLE001
            self.bridge.finished.emit(None, e, self.callbacks)


class PreviewJob(QRunnable):
    def __init__(self, mods: list[dict], bridge: Bridge) -> None:
        super().__init__()
        self.mods, self.bridge = mods, bridge

    def run(self) -> None:
        ws = [m["workshop_id"] for m in self.mods if m.get("workshop_id")]
        if ws:
            try:  # Titel + Vorschau-URLs aller Workshop-Items in EINER Anfrage
                pm.workshop_titles(ws)
            except Exception:  # noqa: BLE001
                pass
        for m in self.mods:
            try:
                with nx._Lock():  # schreibt evtl. picture_url in state.json
                    path = pv.find_preview(m)
            except Exception:  # noqa: BLE001
                path = None
            self.bridge.preview.emit(m["name"], str(path or ""))


# =========================================================================== Mod-Liste

THUMB = QSize(128, 72)


class ModDelegate(QStyledItemDelegate):
    def __init__(self, app: "MainWindow") -> None:
        super().__init__()
        self.app = app

    def sizeHint(self, option, index) -> QSize:  # noqa: N802
        return QSize(200, THUMB.height() + 20)

    def paint(self, p: QPainter, option, index) -> None:
        m = index.data(Qt.UserRole)
        if not m:
            return
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(option.rect).adjusted(4, 4, -8, -4)
        sel = bool(option.state & QStyle.State_Selected)
        hover = bool(option.state & QStyle.State_MouseOver)
        path = QPainterPath()
        path.addRoundedRect(r, 16, 16)
        p.fillPath(path, QColor(255, 255, 255, 46 if sel else 22 if hover else 12))
        p.setPen(QPen(QColor(150, 178, 255, 200) if sel else QColor(255, 255, 255, 30), 1))
        p.drawPath(path)

        thumb = self.app.thumb(m)
        tx, ty = int(r.left()) + 6, int(r.top()) + 6
        if not m["enabled"]:
            p.setOpacity(0.45)
        p.drawPixmap(tx, ty, thumb)
        p.setOpacity(1)

        x = tx + THUMB.width() + 16
        right = r.right() - 16
        f = QFont(option.font)
        f.setPointSizeF(f.pointSizeF() * 1.15)
        f.setWeight(QFont.DemiBold)
        p.setFont(f)
        p.setPen(TEXT if m["enabled"] else MUTED)
        title = (m["title"] or "Workshop-Item") if m["workshop"] else m["name"]
        p.drawText(QRectF(x, r.top() + 12, right - x - 150, 24), Qt.AlignLeft | Qt.AlignVCenter,
                   p.fontMetrics().elidedText(title, Qt.ElideRight, int(right - x - 150)))
        p.setFont(option.font)
        p.setPen(MUTED)
        bits = [KIND_LABEL.get(m["kind"], m["kind"])]
        if m["version"]:
            bits.append(f"v{m['version']}")
        if m["workshop"]:
            bits.append(f"ID {m['workshop_id']}")
        if not m["enabled"]:
            bits.append("aus")
        p.drawText(QRectF(x, r.top() + 38, right - x, 20), Qt.AlignLeft | Qt.AlignVCenter, "  ·  ".join(bits))

        text, color = self.app.source_badge(m)
        fm = p.fontMetrics()
        bw = fm.horizontalAdvance(text) + 22
        badge = QRectF(right - bw, r.top() + 12, bw, 24)
        bp = QPainterPath()
        bp.addRoundedRect(badge, 12, 12)
        c = QColor(color)
        c.setAlpha(45)
        p.fillPath(bp, c)
        c.setAlpha(150)
        p.setPen(QPen(c, 1))
        p.drawPath(bp)
        p.setPen(color)
        p.drawText(badge, Qt.AlignCenter, text)
        p.restore()


# =========================================================================== Stöbern (Karten)

CARD = QSize(212, 206)
CARD_IMG = QSize(196, 110)


def short_num(n) -> str:
    n = int(n or 0)
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f} Mio".replace(".", ",")
    if n >= 10_000:
        return f"{n // 1000} Tsd"
    return f"{n:,}".replace(",", ".")


class BrowseDelegate(QStyledItemDelegate):
    def __init__(self, app: "MainWindow") -> None:
        super().__init__()
        self.app = app

    def sizeHint(self, option, index) -> QSize:  # noqa: N802
        return CARD

    def paint(self, p: QPainter, option, index) -> None:
        it = index.data(Qt.UserRole)
        if not it:
            return
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(option.rect).adjusted(4, 4, -4, -4)
        sel = bool(option.state & QStyle.State_Selected)
        hover = bool(option.state & QStyle.State_MouseOver)
        path = QPainterPath()
        path.addRoundedRect(r, 18, 18)
        p.fillPath(path, QColor(255, 255, 255, 46 if sel else 26 if hover else 14))
        p.setPen(QPen(QColor(150, 178, 255, 200) if sel else QColor(255, 255, 255, 34), 1))
        p.drawPath(path)

        ix, iy = int(r.left()) + 4, int(r.top()) + 4
        p.drawPixmap(ix, iy, self.app.net_thumb(it["thumb_url"], it["name"], CARD_IMG, 14))
        if it.get("installed"):
            txt = "installiert"
            fm = p.fontMetrics()
            badge = QRectF(ix + 8, iy + 8, fm.horizontalAdvance(txt) + 18, 22)
            bp = QPainterPath()
            bp.addRoundedRect(badge, 11, 11)
            p.fillPath(bp, QColor(20, 40, 30, 200))
            p.setPen(QPen(QColor(OK.red(), OK.green(), OK.blue(), 200), 1))
            p.drawPath(bp)
            p.setPen(OK)
            p.drawText(badge, Qt.AlignCenter, txt)

        x, w = r.left() + 12, r.width() - 24
        y = iy + CARD_IMG.height() + 8
        f = QFont(option.font)
        f.setWeight(QFont.DemiBold)
        f.setPointSizeF(f.pointSizeF() * 1.05)
        p.setFont(f)
        p.setPen(TEXT)
        p.drawText(QRectF(x, y, w, 22), Qt.AlignLeft | Qt.AlignVCenter,
                   p.fontMetrics().elidedText(it["name"], Qt.ElideRight, int(w)))
        p.setFont(option.font)
        p.setPen(MUTED)
        p.drawText(QRectF(x, y + 22, w, 20), Qt.AlignLeft | Qt.AlignVCenter,
                   p.fontMetrics().elidedText(f"von {it['author'] or '?'}", Qt.ElideRight, int(w)))
        stats = f"⬇ {short_num(it['downloads'])}   ♥ {short_num(it['likes'])}"
        p.drawText(QRectF(x, y + 42, w, 20), Qt.AlignLeft | Qt.AlignVCenter,
                   p.fontMetrics().elidedText(stats, Qt.ElideRight, int(w)))
        p.restore()


# =========================================================================== Hauptfenster

class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("paramod – Paralives Mod Manager")
        self.resize(1180, 800)
        self.setMinimumSize(860, 600)
        settings = pm.load_state()["settings"]
        self.see_through = bool(settings.get("see_through"))
        if self.see_through:
            self.setAttribute(Qt.WA_TranslucentBackground)
        self.bridge = Bridge()
        self.bridge.progress.connect(self._on_progress)
        self.bridge.finished.connect(self._on_finished)
        self.bridge.preview.connect(self._on_preview)
        self.bridge.image.connect(self._on_image)
        self.bridge.bg.connect(lambda cb, res, err: cb(res, err))
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(2)
        self.preview_pool = QThreadPool(self)
        self.preview_pool.setMaxThreadCount(1)  # nacheinander, schont Nexus-Kontingent und state.json
        self._busy = False
        self._mods: dict[str, dict] = {}
        self._images: dict[str, QPixmap | None] = {}  # name -> Originalbild (None = keins)
        self._thumbs: dict[tuple, QPixmap] = {}
        self._asked: set[str] = set()
        # Stöbern
        self.image_pool = QThreadPool(self)
        self.image_pool.setMaxThreadCount(3)
        self._net_images: dict[str, QPixmap | None] = {}   # url -> Bild (None = keins)
        self._net_thumbs: dict[tuple, QPixmap] = {}
        self._img_pending: set[str] = set()
        self._b_items: list[dict] = []
        self._b_total = 0
        self._b_token = 0
        self._b_source = "nexus"
        self._b_loading = False
        self._build()
        self._state_mtime = self._mtime()
        self._watch = QTimer(self, interval=2000, timeout=self._watch_state)
        self._watch.start()
        self._nxm_queue: list[str] = []
        self._ipc: QLocalServer | None = None
        self._start_ipc()
        self.refresh()

    # ------------------------------------------------------------------ Aufbau
    def _build(self) -> None:
        self.backdrop = Backdrop(self.see_through)
        self.setCentralWidget(self.backdrop)
        root = QVBoxLayout(self.backdrop)
        root.setContentsMargins(22, 18, 22, 16)
        root.setSpacing(14)

        head = QHBoxLayout()
        head.addWidget(label("paramod", h1=True))
        sub = label(f"Paralives Mod Manager · v{pm.__version__}", muted=True)
        head.addWidget(sub, 0, Qt.AlignBottom)
        head.addStretch(1)
        tabs, tl = glass_box(QHBoxLayout, margins=(4, 4, 4, 4), radius=22, tint=14, shadow=False)
        tl.setSpacing(2)
        self.tab_btns: dict[str, QPushButton] = {}
        for key, text in (("mods", "Mods"), ("browse", "Stöbern"), ("loader", "Loader"),
                          ("settings", "Einstellungen")):
            b = prop(QPushButton(text), tab=True)
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, k=key: self.show_page(k))
            tl.addWidget(b)
            self.tab_btns[key] = b
        head.addWidget(tabs)
        head.addStretch(1)
        self.btn_install = button("＋  Mod installieren", self.install_mod, accent=True)
        head.addWidget(self.btn_install)
        root.addLayout(head)

        self.stack = QStackedWidget()
        self.pages = {"mods": self._build_mods(), "browse": self._build_browse(),
                      "loader": self._build_loader(), "settings": self._build_settings()}
        for w in self.pages.values():
            self.stack.addWidget(w)
        root.addWidget(self.stack, 1)

        foot = QHBoxLayout()
        self.status = label("Bereit. Leider.", muted=True)
        foot.addWidget(self.status, 1)
        self.progress = QProgressBar()
        self.progress.setFixedWidth(200)
        self.progress.setTextVisible(False)
        self.progress.hide()
        foot.addWidget(self.progress)
        root.addLayout(foot)
        self.show_page("mods")

    def show_page(self, key: str) -> None:
        for k, b in self.tab_btns.items():
            b.setChecked(k == key)
        self.stack.setCurrentWidget(self.pages[key])
        if key == "browse" and not self._b_items and not self._b_loading:
            self.browse_search()  # beim ersten Öffnen gleich die beliebtesten zeigen

    def say(self, text: str) -> None:
        self.status.setText(text)

    # ------------------------------------------------------------------ Mods
    def _build_mods(self) -> QWidget:
        page = QWidget()
        lay = QHBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(16)

        left, ll = glass_box(margins=(10, 10, 10, 12))
        self.list = QListWidget()
        self.list.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.list.setItemDelegate(ModDelegate(self))
        self.list.setMouseTracking(True)
        self.list.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.list.viewport().setAutoFillBackground(False)
        self.list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self._context_menu)
        self.list.itemSelectionChanged.connect(self._selection_changed)
        self.list.itemDoubleClicked.connect(lambda _: self.toggle_selected())
        ll.addWidget(self.list, 1)
        self.empty_hint = label("Noch keine Mods. Oben rechts auf „Mod installieren“.\n"
                                "Zip, Ordner, .paralives oder .dll gehen.", muted=True)
        self.empty_hint.setAlignment(Qt.AlignCenter)
        ll.addWidget(self.empty_hint, 1)

        bar = QHBoxLayout()
        bar.setContentsMargins(6, 4, 6, 0)
        self.btn_toggle = button("An / Aus", self.toggle_selected)
        self.btn_remove = button("Entfernen", self.remove_selected)
        self.btn_web = button("Seite öffnen", self.open_selected_page)
        for b in (self.btn_toggle, self.btn_remove, self.btn_web, button("Ordner", self.open_mods_dir)):
            bar.addWidget(b)
        bar.addStretch(1)
        self.btn_get_update = button("Update holen", lambda: self.get_updates(), accent=True)
        self.btn_updates = button("Updates prüfen", self.check_updates)
        bar.addWidget(self.btn_get_update)
        bar.addWidget(self.btn_updates)
        ll.addLayout(bar)
        lay.addWidget(left, 1)

        # Detailbereich rechts mit großem Vorschaubild
        self.detail, dl = glass_box(margins=(14, 14, 14, 16))
        self.detail.setFixedWidth(320)
        self.big = QLabel()
        self.big.setFixedSize(292, 164)
        self.big.setAlignment(Qt.AlignCenter)
        dl.addWidget(self.big)
        dl.addSpacing(6)
        self.d_title = label("", h2=True, wrap=True)
        self.d_meta = label("", muted=True, wrap=True)
        self.d_source = label("", wrap=True)
        self.d_hint = label("", muted=True, wrap=True)
        for w in (self.d_title, self.d_meta, self.d_source, self.d_hint):
            w.setWordWrap(True)
            w.setTextInteractionFlags(Qt.TextSelectableByMouse)
            dl.addWidget(w)
        dl.addStretch(1)
        lay.addWidget(self.detail)
        return page

    def source_badge(self, m: dict) -> tuple[str, QColor]:
        if m["workshop"]:
            return "Workshop", QColor(170, 200, 255)
        if m["nexus"]:
            if m["nexus"].get("latest"):
                return f"Update: {m['nexus']['latest'].get('version') or 'neu'}", WARN
            return ("Nexus · aktuell" if m["nexus"].get("checked_at") else "Nexus"), OK
        if m.get("curseforge"):
            if m["curseforge"].get("latest"):
                return f"Update: {m['curseforge']['latest'].get('version') or 'neu'}", WARN
            return ("CurseForge · aktuell" if m["curseforge"].get("checked_at") else "CurseForge"), \
                QColor(241, 100, 54)
        if m["update_url"]:
            return "Link", QColor(200, 200, 220)
        return "lokal", QColor(200, 200, 220)

    def refresh(self) -> None:
        try:
            mods = pm.list_mods()
        except Exception as e:  # noqa: BLE001
            mods = []
            self.say(f"Konnte Mods nicht lesen: {e}")
        keep = {i.data(Qt.UserRole)["name"] for i in self.list.selectedItems()}
        self._mods = {m["name"]: m for m in mods}
        self.list.blockSignals(True)
        self.list.clear()
        for m in mods:
            it = QListWidgetItem()
            it.setData(Qt.UserRole, m)
            self.list.addItem(it)
            if m["name"] in keep:
                it.setSelected(True)
        self.list.blockSignals(False)
        self.list.setVisible(bool(mods))
        self.empty_hint.setVisible(not mods)
        self._selection_changed()
        self._refresh_loaders()
        self._load_previews()

    # ------------------------------------------------------------------ Vorschaubilder
    def _load_previews(self) -> None:
        todo = [m for n, m in self._mods.items() if n not in self._asked]
        if todo:
            self._asked.update(m["name"] for m in todo)
            self.preview_pool.start(PreviewJob(todo, self.bridge))

    def _on_preview(self, name: str, path: str) -> None:
        pix = QPixmap(path) if path else None
        self._images[name] = pix if pix and not pix.isNull() else None
        self._thumbs = {k: v for k, v in self._thumbs.items() if k[0] != name}
        self.list.viewport().update()
        sel = self._selected()
        if len(sel) == 1 and sel[0]["name"] == name:
            self._show_detail(sel[0])

    def thumb(self, m: dict, size: QSize = THUMB, radius: int = 12) -> QPixmap:
        key = (m["name"], size.width(), size.height(), self._images.get(m["name"]) is not None)
        if key not in self._thumbs:
            img = self._images.get(m["name"])
            label_name = (m["title"] or m["name"]) if m["workshop"] else m["name"]
            self._thumbs[key] = (rounded_pixmap(img, size, radius) if img is not None
                                 else placeholder(label_name, size, radius))
        return self._thumbs[key]

    def _show_detail(self, m: dict | None, count: int = 0) -> None:
        if not m:
            self.big.setPixmap(placeholder("paramod", self.big.size(), 16))
            self.d_title.setText(f"{count} Mods markiert" if count else "Nichts ausgewählt")
            self.d_meta.setText("Mod anklicken für Details und Vorschaubild." if not count else "")
            self.d_source.setText("")
            self.d_hint.setText("")
            return
        self.big.setPixmap(self.thumb(m, self.big.size(), 16))
        self.d_title.setText((m["title"] or "Workshop-Item") if m["workshop"] else m["name"])
        bits = [KIND_LABEL.get(m["kind"], m["kind"]), "an" if m["enabled"] else "aus"]
        if m["version"]:
            bits.insert(1, f"Version {m['version']}")
        self.d_meta.setText(" · ".join(bits))
        if m["workshop"]:
            src = f"Steam Workshop, ID {m['workshop_id']}. Steam hält sie aktuell."
        elif m["nexus"]:
            nxm = m["nexus"]
            src = f"Nexus: {nxm.get('title') or 'Mod ' + str(nxm.get('mod_id'))}"
            if nxm.get("latest"):
                src += f"\nUpdate verfügbar: {nxm['latest'].get('version') or nxm['latest'].get('name')}"
        elif m.get("curseforge"):
            c = m["curseforge"]
            src = f"CurseForge: {c.get('title') or 'Mod ' + str(c.get('mod_id'))}"
            src += f"\nvon {c.get('authors') or '? (Updates prüfen holt den Autor nach)'}"
            if c.get("url"):
                src += f"\n{c['url']}"
            if c.get("latest"):
                src += f"\nUpdate verfügbar: {c['latest'].get('version')}"
        else:
            src = m["update_url"] or "Lokal installiert, keine Quelle verknüpft."
        self.d_source.setText(src)
        state = self._images.get(m["name"], "?")
        if state == "?":
            hint = "Suche Vorschaubild …"
        elif state is None:
            hint = ("Kein Vorschaubild gefunden. Leg ein preview.png in den Mod-Ordner"
                    + (" oder verknüpfe die Mod mit Nexus." if not (m["nexus"] or m["workshop"]) else ".")
                    + ("" if nx.get_key() or not m["nexus"] else " (Für Nexus-Bilder braucht es den API-Key.)"))
        else:
            hint = ""
        self.d_hint.setText(hint)

    # ------------------------------------------------------------------ Auswahl & Aktionen
    def _selected(self) -> list[dict]:
        return [self._mods[i.data(Qt.UserRole)["name"]] for i in self.list.selectedItems()
                if i.data(Qt.UserRole)["name"] in self._mods]

    def _selection_changed(self) -> None:
        sel = self._selected()
        self._show_detail(sel[0] if len(sel) == 1 else None, len(sel))
        self._update_buttons()

    def _update_buttons(self) -> None:
        allsel = self._selected()
        own = [m for m in allsel if not m["workshop"]]
        ws = [m for m in allsel if m["workshop"]]
        toggable = own
        idle = not self._busy
        self.btn_toggle.setEnabled(bool(toggable or ws) and idle)
        self.btn_remove.setText("Abo kündigen…" if ws and not own else "Entfernen")
        self.btn_remove.setEnabled(bool(allsel) and idle)
        self.btn_web.setEnabled(len(allsel) == 1 and bool(allsel[0]["workshop"] or allsel[0]["nexus"]
                                                          or allsel[0]["update_url"]))
        has_upd = any((m["nexus"] or {}).get("latest") or (m.get("curseforge") or {}).get("latest")
                      for m in self._mods.values())
        self.btn_get_update.setVisible(has_upd)
        self.btn_get_update.setEnabled(has_upd and idle)
        self.btn_updates.setEnabled(idle)
        self.btn_install.setEnabled(idle)
        if hasattr(self, "b_install"):
            self.b_install.setEnabled(idle and self._browse_item() is not None)

    def ask(self, title: str, text: str, warn: bool = False) -> bool:
        icon = QMessageBox.Warning if warn else QMessageBox.Question
        box = QMessageBox(icon, title, text, QMessageBox.Yes | QMessageBox.No, self)
        return box.exec() == QMessageBox.Yes

    def install_mod(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Mod auswählen", str(Path.home() / "Downloads"),
                                              "Mods (*.zip *.paralives *.dll);;Alle Dateien (*)")
        if path:
            self._run(f"Installiere {Path(path).name} …", lambda: self._install_and_identify(path),
                      done=lambda name: f"Installiert: {name}",
                      on_error=lambda e: self._maybe_force(path, e))

    def _install_and_identify(self, path: str, force: bool = False) -> str:
        name = pm.install_mod(path, force=force, progress=self._progress)
        if nx.get_key():
            try:  # Zip von Nexus? Dann gleich verknüpfen, damit Updates (und Bilder) gefunden werden.
                hit = nx.identify(name)
                if hit:
                    return f"{name} (bei Nexus erkannt: {hit['mod'].get('name')})"
            except pm.ParamodError:
                pass
        return name

    def _maybe_force(self, path: str, err: Exception) -> bool:
        if "gibt's schon" in str(err) and self.ask("Schon da", f"{err}\n\nÜberschreiben?"):
            self._run("Überschreibe …", lambda: self._install_and_identify(path, force=True),
                      done=lambda name: f"Aktualisiert: {name}")
            return True
        return False

    def toggle_selected(self) -> None:
        if any(m["workshop"] for m in self._selected()):
            QMessageBox.information(
                self, "Workshop-Mods an/aus",
                "Workshop-Mods schaltest du im Spiel um: Hauptmenü → Mods → Schalter neben der Mod.\n\n"
                "paramod kann das (noch) nicht selbst: Wo das Spiel speichert, welche Mods aus sind, "
                "ist nicht dokumentiert, und Ordner verschieben bringt nichts, weil Steam abonnierte "
                "Mods einfach wieder herunterlädt.\n\nNicht-Workshop-Mods in der Auswahl schalte ich trotzdem um.")
        sel = [m for m in self._selected() if not m["workshop"]]
        if not sel:
            return
        errors = []
        for m in sel:
            try:
                pm.set_enabled(m["name"], not m["enabled"], kind=m["kind"])
            except pm.ParamodError as e:
                errors.append(str(e))
        self.refresh()
        self.say("; ".join(errors) if errors else f"{len(sel)} Mod(s) umgeschaltet.")

    def remove_selected(self) -> None:
        ws = [m for m in self._selected() if m["workshop"]]
        if ws:
            self.unsubscribe(ws)
        sel = [m for m in self._selected() if not m["workshop"]]
        if not sel:
            return
        names = "\n".join(f"• {m['name']}" for m in sel[:12])
        if not self.ask("Wirklich löschen?", f"Diese Mods werden gelöscht, nicht nur deaktiviert:\n\n{names}",
                        warn=True):
            return
        errors = []
        for m in sel:
            try:
                pm.remove_mod(m["name"], kind=m["kind"])
            except (pm.ParamodError, OSError) as e:
                errors.append(f"{m['name']}: {e}")
        self.refresh()
        self.say("; ".join(errors) if errors else f"{len(sel)} Mod(s) entfernt. Weg ist weg.")

    def unsubscribe(self, items: list[dict]) -> None:
        names = "\n".join(f"• {m['title'] or m['workshop_id']}" for m in items[:8])
        if not self.ask("Workshop-Abo kündigen",
                        f"{names}\n\nLöschen geht bei Workshop-Mods nur über das Abo: Ich öffne die "
                        "Workshop-Seite im Steam-Client, dort auf „Abonniert“ klicken. Steam löscht die "
                        "Dateien dann selbst.\n(Oder im Spiel: Hauptmenü → Mods → Mülleimer.)"):
            return
        for m in items[:8]:
            pm.open_url(pm.workshop_page(m["workshop_id"]))
        self.say("Steam öffnet die Workshop-Seite(n). Kündigen musst du dort selbst klicken.")

    def open_selected_page(self) -> None:
        sel = self._selected()
        if len(sel) != 1:
            return
        m = sel[0]
        if m["workshop"]:
            pm.open_url(pm.workshop_page(m["workshop_id"]))
        elif m["nexus"]:
            pm.open_url(nx.mod_page(m["nexus"]["mod_id"]))
        elif (m.get("curseforge") or {}).get("url"):
            pm.open_url(m["curseforge"]["url"])
        elif m["update_url"]:
            pm.open_url(m["update_url"])

    def _context_menu(self, pos) -> None:
        it = self.list.itemAt(pos)
        if not it:
            return
        if not it.isSelected():
            self.list.clearSelection()
            it.setSelected(True)
        m = self._mods.get(it.data(Qt.UserRole)["name"])
        if not m:
            return
        menu = GlassMenu(self)
        add = lambda text, fn: menu.addAction(text).triggered.connect(fn)  # noqa: E731
        if m["workshop"]:
            add("Workshop-Seite öffnen", self.open_selected_page)
            add("Ordner öffnen", lambda: open_path(Path(m["path"])))
            add("An / Aus …", self.toggle_selected)
            add("Abo kündigen …", lambda: self.unsubscribe([m]))
        else:
            add("An / Aus", self.toggle_selected)
            p = pv.mod_path(m)
            if p and p.is_dir():
                add("Ordner öffnen", lambda: open_path(p))
            if m.get("curseforge"):
                add("CurseForge-Seite öffnen", self.open_selected_page)
                if m["curseforge"].get("latest"):
                    add("Update holen", lambda: self.get_updates([m]))
            elif m["nexus"]:
                add("Nexus-Seite öffnen", self.open_selected_page)
                if m["nexus"].get("latest"):
                    add("Update holen", lambda: self.get_updates([m]))
                add("Nexus-Verknüpfung ändern …", lambda: self.link_nexus(m))
            else:
                add("Mit Nexus verknüpfen …", lambda: self.link_nexus(m))
            menu.addSeparator()
            add("Entfernen …", self.remove_selected)
        menu.addSeparator()
        add("Vorschaubild neu suchen", lambda: self._reload_preview(m))
        menu.exec(self.list.viewport().mapToGlobal(pos))

    def _reload_preview(self, m: dict) -> None:
        self._asked.discard(m["name"])
        self._images.pop(m["name"], None)
        if m["nexus"] and "picture_url" in m["nexus"]:
            st = pm.load_state()
            st["mods"].get(m["name"], {}).get("nexus", {}).pop("picture_url", None)
            pm.save_state(st)
        self._load_previews()

    # ------------------------------------------------------------------ Nexus
    def _need_key(self) -> bool:
        if nx.get_key():
            return False
        if self.ask("Nexus-API-Key fehlt", "Für Nexus braucht paramod deinen persönlichen API-Key "
                                           "(kostenlos, kein Premium nötig). Zu den Einstellungen?"):
            self.show_page("settings")
        return True

    def link_nexus(self, m: dict) -> None:
        if self._need_key():
            return
        ref, ok = QInputDialog.getText(self, "Mit Nexus verknüpfen",
                                       f"Nexus-Link oder Mod-ID für „{m['name']}“:\n"
                                       "z. B. https://www.nexusmods.com/paralives/mods/123")
        if ok and ref.strip():
            self._asked.discard(m["name"])  # neues Vorschaubild von Nexus holen
            self._run("Frage Nexus …", lambda: nx.link_mod(m["name"], ref.strip()),
                      done=lambda info: f"Verknüpft mit „{info.get('name')}“. Jetzt „Updates prüfen“.")

    def check_updates(self) -> None:
        use_cf = cf.available() and bool(cf.installed())
        if not use_cf and self._need_key():
            return
        use_nx = bool(nx.get_key())

        def job():
            res = []
            if use_nx:
                for n, meta in pm.load_state()["mods"].items():
                    if not meta.get("nexus") and not meta.get("curseforge") and meta.get("source"):
                        try:
                            nx.identify(n)
                        except pm.ParamodError:
                            pass
                res += nx.check_updates(progress=self._progress)
            if use_cf:
                with nx._Lock():
                    res += cf.check_updates()
            return res

        def done(res):
            if not res:
                return ("Keine Mod mit Nexus oder CurseForge verknüpft. Über „Stöbern“ oder „Vortex“ "
                        "Download“ installieren, oder Rechtsklick → Mit Nexus verknüpfen.")
            n = sum(r["update"] for r in res)
            left = nx.rate_limits.get("X-RL-Daily-Remaining")
            return (f"{n} Update(s) gefunden." if n else f"Alle {len(res)} Mods aktuell. Langweilig.") + \
                (f"  (Nexus-Kontingent heute: {left})" if left is not None else "")
        self._run("Suche Updates …", job, done=done)

    def get_updates(self, items: list[dict] | None = None) -> None:
        todo = items or [m for m in self._mods.values()
                         if (m["nexus"] or {}).get("latest") or (m.get("curseforge") or {}).get("latest")]
        cf_todo = [m for m in todo if (m.get("curseforge") or {}).get("latest")]
        nx_todo = [m for m in todo if (m["nexus"] or {}).get("latest")]
        direct = nx_todo if nx.is_premium() else []
        if cf_todo or direct:
            def job():
                n = 0
                for m in cf_todo:
                    try:
                        with nx._Lock():
                            cf.install(m["curseforge"]["mod_id"], progress=self._progress)
                        n += 1
                    except cf.NotDistributable as e:
                        pm.open_url(e.url)
                for m in direct:
                    nx.update_mod(m["name"], self._progress)  # sperrt selbst
                    n += 1
                return n
            self._run("Lade Updates …", job, done=lambda n: f"{n} Mod(s) aktualisiert.")
        todo = [m for m in nx_todo if m not in direct]
        if not todo:
            return
        if nx.nxm_handler() != nx.NXM_DESKTOP and self.ask(
                "nxm-Links", "paramod ist noch nicht als Öffner für „Vortex“-Links "
                "eingetragen. Jetzt eintragen?"):
            self._register_nxm()
        for m in todo[:8]:
            pm.open_url(nx.update_mod(m["name"]))
        self.say("Ohne Premium lädt nur Nexus selbst: im Browser „Vortex“ klicken, "
                 "paramod installiert dann automatisch.")

    def _register_nxm(self) -> None:
        try:
            old = nx.nxm_handler()
            nx.register_nxm_handler()
            msg = "paramod öffnet jetzt nxm://-Links."
            if old and old != nx.NXM_DESKTOP:
                msg += f" Vorher war {old} zuständig."
            self.say(msg)
        except pm.ParamodError as e:
            QMessageBox.critical(self, "Hat nicht geklappt", str(e))
        self._update_nexus_card()

    def open_mods_dir(self) -> None:
        d = pm.find_mods_dir()
        if d is None:
            QMessageBox.information(self, "Nicht gefunden", "Mods-Ordner nicht gefunden. Unter "
                                    "„Einstellungen“ kannst du ihn selbst setzen.")
            return
        open_path(d)

    # ------------------------------------------------------------------ Stöbern
    def _build_browse(self) -> QWidget:
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(14)

        bar, bl = glass_box(QHBoxLayout, margins=(10, 8, 10, 8), radius=22, tint=16, shadow=False)
        seg, sl = glass_box(QHBoxLayout, margins=(3, 3, 3, 3), radius=18, tint=10, shadow=False)
        sl.setSpacing(2)
        self.src_btns: dict[str, QPushButton] = {}
        for key, text in br.SOURCES.items():
            b = prop(QPushButton(text), tab=True)
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, k=key: self._set_source(k))
            sl.addWidget(b)
            self.src_btns[key] = b
        bl.addWidget(seg)
        self.b_query = QLineEdit()
        self.b_query.setPlaceholderText("Mods suchen … (Enter)")
        self.b_query.setClearButtonEnabled(True)
        self.b_query.returnPressed.connect(self.browse_search)
        bl.addWidget(self.b_query, 1)
        self.b_sort = GlassCombo()
        self.b_sort.addItems(list(br.SORTS))
        self.b_sort.currentIndexChanged.connect(lambda _: self.browse_search())
        bl.addWidget(self.b_sort)
        self.b_cat = GlassCombo()
        self.b_cat.addItem("Alle Kategorien", None)
        self.b_cat.currentIndexChanged.connect(lambda _: self.browse_search())
        bl.addWidget(self.b_cat)
        bl.addWidget(button("Suchen", self.browse_search, accent=True))
        outer.addWidget(bar)

        row = QHBoxLayout()
        row.setSpacing(16)
        left, ll = glass_box(margins=(10, 10, 10, 12))
        self.b_list = QListWidget()
        self.b_list.setViewMode(QListWidget.IconMode)
        self.b_list.setResizeMode(QListWidget.Adjust)
        self.b_list.setMovement(QListWidget.Static)
        self.b_list.setUniformItemSizes(True)
        self.b_list.setGridSize(CARD + QSize(4, 4))
        self.b_list.setSpacing(0)
        self.b_list.setItemDelegate(BrowseDelegate(self))
        self.b_list.setMouseTracking(True)
        self.b_list.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.b_list.verticalScrollBar().setSingleStep(24)
        self.b_list.viewport().setAutoFillBackground(False)
        self.b_list.itemSelectionChanged.connect(self._browse_selected)
        self.b_list.itemDoubleClicked.connect(lambda _: self.browse_install())
        self.b_list.verticalScrollBar().valueChanged.connect(self._browse_scrolled)
        ll.addWidget(self.b_list, 1)
        self.b_empty_box = QWidget()
        eb = QVBoxLayout(self.b_empty_box)
        eb.addStretch(1)
        self.b_empty = label("", muted=True, wrap=True)
        self.b_empty.setAlignment(Qt.AlignCenter)
        eb.addWidget(self.b_empty)
        eb.addSpacing(10)
        self.b_keybtn = button("CurseForge-Key eintragen", lambda: self.show_page("settings"), accent=True)
        eb.addWidget(self.b_keybtn, 0, Qt.AlignHCenter)
        eb.addStretch(1)
        ll.addWidget(self.b_empty_box, 1)
        foot = QHBoxLayout()
        foot.setContentsMargins(6, 4, 6, 0)
        self.b_count = label("", muted=True)
        foot.addWidget(self.b_count, 1)
        self.b_more = button("Mehr laden", self.browse_more)
        foot.addWidget(self.b_more)
        ll.addLayout(foot)
        row.addWidget(left, 1)

        self.b_detail, dl = glass_box(margins=(14, 14, 14, 16))
        self.b_detail.setFixedWidth(320)
        self.b_big = QLabel()
        self.b_big.setFixedSize(292, 164)
        self.b_big.setAlignment(Qt.AlignCenter)
        dl.addWidget(self.b_big)
        dl.addSpacing(6)
        self.b_title = label("", h2=True, wrap=True)
        self.b_meta = label("", muted=True, wrap=True)
        self.b_summary = label("", wrap=True)
        self.b_hint = label("", muted=True, wrap=True)
        for w in (self.b_title, self.b_meta, self.b_summary, self.b_hint):
            w.setWordWrap(True)
            w.setTextInteractionFlags(Qt.TextSelectableByMouse)
            dl.addWidget(w)
        dl.addStretch(1)
        self.b_install = button("Installieren", self.browse_install, accent=True)
        self.b_open = button("Seite öffnen", self.browse_open)
        r = QHBoxLayout()
        r.addWidget(self.b_install, 1)
        r.addWidget(self.b_open)
        dl.addLayout(r)
        row.addWidget(self.b_detail)
        outer.addLayout(row, 1)

        self._set_source("nexus", search=False)
        return page

    def _set_source(self, source: str, search: bool = True) -> None:
        self._b_source = source
        for k, b in self.src_btns.items():
            b.setChecked(k == source)
        self.b_cat.blockSignals(True)
        self.b_cat.clear()
        self.b_cat.addItem("Alle Kategorien", None)
        self.b_cat.blockSignals(False)
        self._b_items, self._b_total = [], 0
        self.b_list.clear()
        if source == "curseforge" and not cf.available():
            self._browse_state("CurseForge braucht einen API-Key, und den gibt's nur per Antrag. "
                               "Sobald er da ist, in den Einstellungen eintragen, dann geht hier "
                               "alles von allein.", key_button=True)
            return
        self._browse_state("")

        def got(cats, err):
            if err or self._b_source != source:
                return
            cur = self.b_cat.currentData()
            self.b_cat.blockSignals(True)
            self.b_cat.clear()
            self.b_cat.addItem("Alle Kategorien", None)
            for name, val in cats or []:
                self.b_cat.addItem(name, val)
            i = self.b_cat.findData(cur)
            self.b_cat.setCurrentIndex(max(i, 0))
            self.b_cat.blockSignals(False)
        self.pool.start(BgJob(lambda: br.categories(source), self.bridge, got))
        if search:
            self.browse_search()

    def _browse_state(self, text: str, key_button: bool = False) -> None:
        """Hinweistext statt Liste (leer, Fehler, Key fehlt) oder zurück zur Liste (text = "")."""
        self.b_empty.setText(text)
        self.b_empty_box.setVisible(bool(text))
        self.b_keybtn.setVisible(key_button)
        self.b_list.setVisible(not text)
        self.b_more.setVisible(False if text else self._b_total > len(self._b_items))
        if text:
            self.b_count.setText("")
        self._browse_selected()

    def browse_search(self, more: bool = False) -> None:
        source = self._b_source
        if source == "curseforge" and not cf.available():
            self._set_source(source, search=False)
            return
        if not more:
            self._b_token += 1
            self._b_items, self._b_total = [], 0
            self.b_list.clear()
        token = self._b_token
        term, sort, cat = self.b_query.text(), self.b_sort.currentText(), self.b_cat.currentData()
        adult = bool(pm.load_state()["settings"].get("browse_adult"))
        offset = len(self._b_items)
        self._b_loading = True
        self.b_more.setEnabled(False)
        self.b_count.setText("Frage " + br.SOURCES[source] + " …")
        if not more:
            self._browse_state("")
            self.b_count.setText("Frage " + br.SOURCES[source] + " …")

        def got(res, err):
            if token != self._b_token or source != self._b_source:
                return  # veraltete Antwort, inzwischen wurde neu gesucht
            self._b_loading = False
            self.b_more.setEnabled(True)
            if err:
                if not self._b_items:
                    self._browse_state(f"Hat nicht geklappt:\n{err}")
                else:
                    self.say(f"Fehler: {err}")
                return
            items, total = res
            self._b_total = total
            self._b_items.extend(items)
            for it in items:
                w = QListWidgetItem()
                w.setData(Qt.UserRole, it)
                w.setSizeHint(CARD)
                self.b_list.addItem(w)
                self._want_image(it.get("thumb_url"))
            if not self._b_items:
                self._browse_state("Nichts gefunden. Entweder gibt's die Mod nicht, oder du hast dich "
                                   "vertippt. Statistisch eher Letzteres.")
                return
            self._browse_state("")
            self.b_count.setText(f"{len(self._b_items)} von {total} · {br.SOURCES[source]}")
        self.pool.start(BgJob(lambda: br.search(source, term, sort, cat, offset, br.PAGE_SIZE, adult),
                              self.bridge, got))

    def browse_more(self) -> None:
        if not self._b_loading and self._b_total > len(self._b_items):
            self.browse_search(more=True)

    def _browse_scrolled(self, value: int) -> None:
        sb = self.b_list.verticalScrollBar()
        if sb.maximum() and value >= sb.maximum() - 40:
            self.browse_more()  # unten angekommen: nachladen

    def _browse_item(self) -> dict | None:
        sel = self.b_list.selectedItems()
        return sel[0].data(Qt.UserRole) if sel else None

    def _browse_selected(self) -> None:
        it = self._browse_item()
        if not it:
            self.b_big.setPixmap(placeholder(br.SOURCES[self._b_source], self.b_big.size(), 16))
            self.b_title.setText(br.SOURCES[self._b_source])
            self.b_meta.setText("Mod anklicken für Details. Doppelklick installiert.")
            self.b_summary.setText("")
            self.b_hint.setText("")
            self.b_install.setText("Installieren")
            self.b_install.setEnabled(False)
            self.b_open.setEnabled(False)
            return
        self._want_image(it.get("image_url"))
        img_url = it.get("image_url") if self._net_images.get(it.get("image_url") or "") else it.get("thumb_url")
        self.b_big.setPixmap(self.net_thumb(img_url, it["name"], self.b_big.size(), 16))
        self.b_title.setText(it["name"])
        bits = [f"von {it['author'] or '?'}"]
        if it.get("version"):
            bits.append(f"Version {it['version']}")
        if it.get("category"):
            bits.append(it["category"])
        bits.append(f"{short_num(it['downloads'])} Downloads · {short_num(it['likes'])} {it['likes_label']}")
        if it.get("updated"):
            bits.append(f"aktualisiert {it['updated']}")
        self.b_meta.setText("\n".join(bits))
        self.b_summary.setText(it.get("summary") or "")
        text, hint = self._install_label(it)
        self.b_install.setText(text)
        self.b_install.setEnabled(not self._busy)
        self.b_open.setEnabled(True)
        self.b_hint.setText(hint)

    def _install_label(self, it: dict) -> tuple[str, str]:
        again = bool(it.get("installed"))
        inst = f"Installiert als {it['installed']}. " if again else ""
        if it["source"] == "curseforge":
            if not it.get("distributable", True):
                return "Auf CurseForge laden", inst + ("Der Autor erlaubt Downloads nur über CurseForge "
                                                       "selbst. Zip dort laden, dann „Mod installieren“.")
            return ("Neu installieren" if again else "Installieren"), inst + "Lädt direkt über die CurseForge-API."
        if nx.is_premium():
            return ("Neu installieren" if again else "Installieren"), inst + "Premium: lädt direkt."
        return "Über Nexus laden", inst + ("Ohne Premium lädt nur Nexus selbst: Seite öffnet sich, dort "
                                           "beim Download auf „Vortex“ klicken (in der Dateiliste heißt "
                                           "der Knopf „Mod Manager Download“). Keine Sorge, Vortex "
                                           "brauchst du nicht, paramod fängt den Link ab und "
                                           "installiert den Rest.")

    def browse_install(self) -> None:
        it = self._browse_item()
        if not it or self._busy:
            return
        if it["source"] == "curseforge" and not it.get("distributable", True):
            pm.open_url(it["page_url"])
            self.say("Geöffnet. Der Autor will, dass du über CurseForge lädst. Respektieren wir mal.")
            return
        if it["source"] == "nexus" and not nx.is_premium():
            if nx.nxm_handler() != nx.NXM_DESKTOP and self.ask(
                    "nxm-Links", "paramod ist noch nicht als Öffner für „Vortex“-Links "
                    "eingetragen. Jetzt eintragen?"):
                self._register_nxm()
            pm.open_url(nx.mod_page(it["id"]))
            self.say(f"„{it['name']}“: im Browser „Vortex“ klicken, paramod übernimmt.")
            return

        def done(res):
            name, url = res
            if url:
                pm.open_url(url)
                return "Download hier nicht erlaubt, Seite geöffnet."
            self._mark_installed(it, name)
            return f"Installiert: {name}"
        self._run(f"Lade „{it['name']}“ …", lambda: br.install(it, self._progress), done=done)

    def _mark_installed(self, it: dict, name: str) -> None:
        """Qt gibt Kopien der Item-Daten raus, deshalb Karte und Liste ausdrücklich nachziehen."""
        for i in range(self.b_list.count()):
            w = self.b_list.item(i)
            d = w.data(Qt.UserRole)
            if d and d["source"] == it["source"] and d["id"] == it["id"]:
                d["installed"] = name
                w.setData(Qt.UserRole, d)
        for d in self._b_items:
            if d["source"] == it["source"] and d["id"] == it["id"]:
                d["installed"] = name
        self._browse_selected()

    def browse_open(self) -> None:
        it = self._browse_item()
        if it:
            pm.open_url(it["page_url"])

    # Netzbilder (Stöbern)
    def _want_image(self, url: str | None) -> None:
        if url and url not in self._net_images and url not in self._img_pending:
            self._img_pending.add(url)
            self.image_pool.start(ImageJob(url, self.bridge))

    def _on_image(self, url: str, path: str) -> None:
        self._img_pending.discard(url)
        pix = QPixmap(path) if path else None
        self._net_images[url] = pix if pix and not pix.isNull() else None
        self._net_thumbs = {k: v for k, v in self._net_thumbs.items() if k[0] != url}
        self.b_list.viewport().update()
        it = self._browse_item()
        if it and url in (it.get("image_url"), it.get("thumb_url")):
            self._browse_selected()

    def net_thumb(self, url: str | None, name: str, size: QSize, radius: int) -> QPixmap:
        img = self._net_images.get(url or "")
        key = (url or name, size.width(), size.height(), img is not None)
        if key not in self._net_thumbs:
            if len(self._net_thumbs) > 600:
                self._net_thumbs.clear()
            self._net_thumbs[key] = (rounded_pixmap(img, size, radius) if img is not None
                                     else placeholder(name, size, radius))
        return self._net_thumbs[key]

    # ------------------------------------------------------------------ Loader
    def _scroll_page(self) -> tuple[QScrollArea, QVBoxLayout]:
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.NoFrame)
        inner = QWidget()
        inner.setAttribute(Qt.WA_TranslucentBackground)
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(0, 0, 6, 10)
        lay.setSpacing(14)
        area.setWidget(inner)
        area.viewport().setAutoFillBackground(False)
        return area, lay

    def _build_loader(self) -> QWidget:
        area, lay = self._scroll_page()
        top = QHBoxLayout()
        intro = label("Script-Mods brauchen BepInEx im Spielordner. paramod lädt alles direkt von den "
                      "offiziellen GitHub-Releases und installiert BepInEx automatisch mit, sobald du "
                      "einen Script-Mod installierst. Entfernen löscht nur die Loader-Dateien, "
                      "Plugins und Configs bleiben liegen.", muted=True)
        intro.setWordWrap(True)
        top.addWidget(intro, 1)
        self.btn_all = button("Alles Empfohlene installieren", self.install_all, accent=True)
        top.addWidget(self.btn_all, 0, Qt.AlignTop)
        lay.addLayout(top)
        self.loader_box = QVBoxLayout()
        self.loader_box.setSpacing(14)
        lay.addLayout(self.loader_box)

        lc, ll = glass_box()
        row = QHBoxLayout()
        row.addWidget(label("Steam-Startoption (Proton)", h2=True))
        row.addStretch(1)
        self.launch_lbl = label("")
        row.addWidget(self.launch_lbl)
        ll.addLayout(row)
        t = label("Ohne diese Zeile lädt Proton BepInEx einfach nicht. Steam → Paralives → Eigenschaften → "
                  "Allgemein → Startoptionen. paramod ändert Steams Config absichtlich nicht selbst, das "
                  "geht schief, während Steam läuft.", muted=True)
        t.setWordWrap(True)
        ll.addWidget(t)
        row = QHBoxLayout()
        e = QLineEdit(pm.PROTON_LAUNCH_OPTION)
        e.setReadOnly(True)
        row.addWidget(e, 1)
        row.addWidget(button("Kopieren", self._copy_launch))
        ll.addLayout(row)
        lay.addWidget(lc)
        lay.addStretch(1)
        return area

    def _refresh_loaders(self) -> None:
        while self.loader_box.count():
            w = self.loader_box.takeAt(0).widget()
            if w:
                w.deleteLater()
        gd = pm.find_game_dir()
        status = pm.loader_status(gd)
        for l in status:
            c, cl = glass_box()
            g = QGridLayout()
            g.setColumnStretch(1, 1)
            g.addWidget(label(l["title"], h2=True), 0, 0)
            if l["installed"]:
                st = label(f"installiert{' · v' + l['version'] if l['version'] else ''}")
                st.setStyleSheet(f"color: {OK.name()};")
            else:
                st = label("nicht installiert")
                st.setStyleSheet(f"color: {WARN.name()};")
            g.addWidget(st, 0, 1)
            b1 = button("Aktualisieren" if l["installed"] else "Installieren",
                        lambda _=False, k=l["key"]: self.install_loader(k), accent=not l["installed"])
            b1.setEnabled(not self._busy and gd is not None)
            b2 = button("Entfernen", lambda _=False, k=l["key"]: self.uninstall_loader(k))
            b2.setEnabled(l["managed"] and not self._busy)
            bb = QHBoxLayout()
            bb.addWidget(b1)
            bb.addWidget(b2)
            g.addLayout(bb, 0, 2, 2, 1, Qt.AlignRight | Qt.AlignTop)
            note = l["about"]
            if l["installed"] and not l["managed"]:
                note += "\nVon Hand installiert: paramod kann aktualisieren, entfernt aber nur Eigenes."
            n = label(note, muted=True)
            n.setWordWrap(True)
            g.addWidget(n, 1, 0, 1, 2)
            g.addWidget(label(f"{l['license']} · {l['url'].replace('https://', '')}", muted=True), 2, 0, 1, 3)
            cl.addLayout(g)
            self.loader_box.addWidget(c)
        self.btn_all.setEnabled(any(not l["installed"] for l in status) and gd is not None and not self._busy)
        lo = pm.launch_option_set()
        self.launch_lbl.setText({True: "✓ gesetzt", False: "✗ fehlt", None: "Status unbekannt"}[lo])
        self.launch_lbl.setStyleSheet(f"color: {({True: OK, False: BAD, None: MUTED}[lo]).name()};")

    def install_loader(self, key: str) -> None:
        title = pm.LOADERS[key]["title"]
        self._run(f"Lade {title} …", lambda: pm.install_loader(key, progress=self._progress),
                  done=lambda v: f"{title} {v} installiert. Startoption nicht vergessen.")

    def install_all(self) -> None:
        self._run("Lade alles Empfohlene …", lambda: pm.install_recommended(progress=self._progress),
                  done=lambda done: "Installiert: " + (", ".join(done) or "nichts, war schon alles da."))

    def uninstall_loader(self, key: str) -> None:
        if self.ask("Loader entfernen?", f"{pm.LOADERS[key]['title']} entfernen? "
                                         "Plugins und Configs bleiben liegen."):
            self._run("Entferne …", lambda: pm.uninstall_loader(key),
                      done=lambda _: f"{pm.LOADERS[key]['title']} entfernt.")

    def _copy_launch(self) -> None:
        QGuiApplication.clipboard().setText(pm.PROTON_LAUNCH_OPTION)
        self.say("Startoption kopiert. Jetzt in Steam einfügen, das kann ich dir nicht abnehmen.")

    # ------------------------------------------------------------------ Einstellungen
    def _build_settings(self) -> QWidget:
        area, lay = self._scroll_page()
        settings = pm.load_state()["settings"]

        c, cl = glass_box()
        cl.addWidget(label("Pfade", h2=True))
        cl.addWidget(label("Leer lassen = automatisch erkennen.", muted=True))
        g = QGridLayout()
        g.setColumnStretch(1, 1)
        self.path_edits: dict[str, QLineEdit] = {}
        for row, (key, text) in enumerate((("mods_dir", "Mods-Ordner"), ("game_dir", "Spielordner"))):
            g.addWidget(label(text), row, 0)
            e = QLineEdit(settings.get(key, ""))
            self.path_edits[key] = e
            g.addWidget(e, row, 1)
            g.addWidget(button("…", lambda _=False, e=e: self._pick_dir(e)), row, 2)
        cl.addLayout(g)
        r = QHBoxLayout()
        r.addStretch(1)
        r.addWidget(button("Speichern", self._save_settings, accent=True))
        cl.addLayout(r)
        lay.addWidget(c)

        n, nl = glass_box()
        nl.addWidget(label("Nexus Mods", h2=True))
        t = label("Persönlicher API-Key (kostenlos, ohne Premium) für Update-Prüfung und Vorschaubilder. "
                  f"Liegt nur lokal in {nx.KEY_FILE} (nur für dich lesbar), nie im Repo. Downloads ohne "
                  "Premium: auf Nexus „Vortex“ bzw. „Mod Manager Download“ klicken, paramod übernimmt den "
                  "nxm://-Link (Vortex selbst brauchst du nicht).",
                  muted=True)
        t.setWordWrap(True)
        nl.addWidget(t)
        r = QHBoxLayout()
        r.addWidget(label("API-Key"))
        self.key_edit = QLineEdit(nx.get_key() or "")
        self.key_edit.setEchoMode(QLineEdit.Password)
        r.addWidget(self.key_edit, 1)
        r.addWidget(button("Key holen", lambda: pm.open_url(nx.KEY_PAGE)))
        r.addWidget(button("Prüfen && speichern", self._save_key, accent=True))
        nl.addLayout(r)
        r = QHBoxLayout()
        self.nexus_lbl = label("", muted=True)
        r.addWidget(self.nexus_lbl, 1)
        self.btn_nxm = button("Als nxm://-Handler eintragen", self._register_nxm)
        r.addWidget(self.btn_nxm)
        nl.addLayout(r)
        self._update_nexus_card()
        self.chk_adult = QCheckBox("Beim Stöbern auch Mods ab 18 zeigen")
        self.chk_adult.setChecked(bool(settings.get("browse_adult")))
        self.chk_adult.toggled.connect(self._set_adult)
        nl.addWidget(self.chk_adult)
        lay.addWidget(n)

        c2, cl2 = glass_box()
        cl2.addWidget(label("CurseForge", h2=True))
        t = label("Für Stöbern, Downloads und Updates von CurseForge. Den Key gibt's nur per Antrag "
                  f"(CurseForge for Studios). Liegt nur lokal in {cf.KEY_FILE} (nur für dich lesbar). "
                  "Ohne Key bleibt CurseForge einfach aus.", muted=True)
        t.setWordWrap(True)
        cl2.addWidget(t)
        r = QHBoxLayout()
        r.addWidget(label("API-Key"))
        self.cf_edit = QLineEdit(cf.get_key() or "")
        self.cf_edit.setEchoMode(QLineEdit.Password)
        r.addWidget(self.cf_edit, 1)
        r.addWidget(button("Konsole", lambda: pm.open_url(cf.KEY_PAGE)))
        r.addWidget(button("Prüfen && speichern", self._save_cf_key, accent=True))
        cl2.addLayout(r)
        self.cf_lbl = label("", muted=True)
        cl2.addWidget(self.cf_lbl)
        self._update_cf_card()
        lay.addWidget(c2)

        a, al = glass_box()
        al.addWidget(label("Aussehen", h2=True))
        self.chk_see = QCheckBox("Echter Durchblick: Desktop scheint durchs Fenster (braucht Neustart)")
        self.chk_see.setChecked(self.see_through)
        self.chk_see.toggled.connect(self._set_see_through)
        al.addWidget(self.chk_see)
        t = label("Braucht einen Compositor. Unscharf wird der Desktop dahinter nur unter KDE (X11). "
                  "Unter GNOME ist er dann klar zu sehen, was je nach Hintergrundbild eher Mut erfordert.",
                  muted=True)
        t.setWordWrap(True)
        al.addWidget(t)
        lay.addWidget(a)

        i, il = glass_box()
        self.detect_lbl = label("", muted=True)
        self.detect_lbl.setWordWrap(True)
        self.detect_lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
        il.addWidget(self.detect_lbl)
        r = QHBoxLayout()
        r.addStretch(1)
        r.addWidget(button("Mods-Ordner öffnen", self.open_mods_dir))
        r.addWidget(button("Spielordner öffnen", self._open_game))
        il.addLayout(r)
        self._update_detect()
        lay.addWidget(i)
        lay.addStretch(1)
        return area

    def _set_see_through(self, on: bool) -> None:
        state = pm.load_state()
        if on:
            state["settings"]["see_through"] = True
        else:
            state["settings"].pop("see_through", None)
        pm.save_state(state)
        self.say("Gemerkt. Wirkt nach einem Neustart von paramod.")

    def _save_key(self) -> None:
        key = self.key_edit.text().strip()
        if not key:
            nx.set_key(None)
            self._update_nexus_card()
            self.say("Nexus-Key gelöscht.")
            return

        def job():
            user = nx.validate_key(key)
            nx.set_key(key, user)
            return user

        def done(u):
            self._asked -= {n for n, m in self._mods.items() if m["nexus"]}  # jetzt gibt's Nexus-Bilder
            return f"Key passt: {u.get('name')}, Premium: {'ja' if u.get('is_premium') else 'nein'}."
        self._run("Prüfe Key bei Nexus …", job, done=done)

    def _set_adult(self, on: bool) -> None:
        state = pm.load_state()
        if on:
            state["settings"]["browse_adult"] = True
        else:
            state["settings"].pop("browse_adult", None)
        pm.save_state(state)
        br.clear_cache()
        if self._b_source == "nexus" and self._b_items:
            self.browse_search()

    def _save_cf_key(self) -> None:
        key = self.cf_edit.text().strip()
        if not key:
            cf.set_key(None)
            br.clear_cache()
            self._update_cf_card()
            self.say("CurseForge-Key gelöscht.")
            return

        def job():
            gid = cf.validate_key(key)
            cf.set_key(key, gid)
            return gid

        def done(gid):
            br.clear_cache()
            self._update_cf_card()
            if self._b_source == "curseforge":
                self._set_source("curseforge")
            return f"CurseForge-Key passt. Paralives hat dort die ID {gid}. Ab zum Stöbern."
        self._run("Prüfe Key bei CurseForge …", job, done=done)

    def _update_cf_card(self) -> None:
        meta = cf._meta()
        if not cf.get_key():
            self.cf_lbl.setText("Kein Key gesetzt. CurseForge ist aus.")
        elif meta.get("game_id"):
            self.cf_lbl.setText(f"Key gesetzt und geprüft · Paralives-ID {meta['game_id']}")
        else:
            self.cf_lbl.setText("Key gesetzt (noch nicht geprüft)")

    def _update_nexus_card(self) -> None:
        meta = nx._key_meta()
        if nx.get_key():
            who = f"Angemeldet als {meta.get('user')}" if meta.get("user") else "Key gesetzt (noch nicht geprüft)"
            prem = " · Premium" if meta.get("is_premium") else " · ohne Premium"
            line1 = who + (prem if meta.get("user") else "")
        else:
            line1 = "Kein Key gesetzt."
        h = nx.nxm_handler()
        ok = h == nx.NXM_DESKTOP
        line2 = "nxm://-Links: " + ("paramod ✓" if ok else (f"gehen an {h}" if h else "kein Programm eingetragen"))
        self.nexus_lbl.setText(f"{line1}\n{line2}")
        self.btn_nxm.setText("Neu eintragen" if ok else "Als nxm://-Handler eintragen")

    def _pick_dir(self, edit: QLineEdit) -> None:
        d = QFileDialog.getExistingDirectory(self, "Ordner wählen", edit.text() or str(Path.home()))
        if d:
            edit.setText(d)

    def _save_settings(self) -> None:
        state = pm.load_state()
        for key, e in self.path_edits.items():
            val = e.text().strip()
            if val:
                state["settings"][key] = val
            else:
                state["settings"].pop(key, None)
        pm.save_state(state)
        self._update_detect()
        self._asked.clear()
        self.refresh()
        self.say("Gespeichert.")

    def _update_detect(self) -> None:
        libs = "\n".join(f"    {p}" for p in pm.steam_libraries()) or "    (keine gefunden)"
        self.detect_lbl.setText(f"Erkannt:\n  Mods-Ordner: {pm.find_mods_dir() or '—'}\n"
                                f"  Spielordner: {pm.find_game_dir() or '—'}\n"
                                f"  Steam-Bibliotheken:\n{libs}\n"
                                f"  paramod-Daten: {pm.STATE_DIR}\n"
                                f"  Bilder-Cache: {pv.CACHE_DIR}")

    def _open_game(self) -> None:
        gd = pm.find_game_dir()
        if gd:
            open_path(gd)

    # ------------------------------------------------------------------ Hintergrund-Jobs
    def _progress(self, d: int, t: int) -> None:
        self.bridge.progress.emit(d, t)  # aus dem Worker-Thread, Qt reicht es sicher weiter

    def _on_progress(self, d: int, t: int) -> None:
        if t:
            self.progress.setRange(0, t)
            self.progress.setValue(d)

    def _run(self, msg: str, fn, done=None, on_error=None) -> None:
        if self._busy:
            return
        self._busy = True
        self.say(msg)
        self.progress.setRange(0, 0)  # unbestimmt, bis echte Zahlen kommen
        self.progress.show()
        self._update_buttons()
        self._refresh_loaders()
        self.pool.start(Job(fn, self.bridge, (done, on_error)))

    def _on_finished(self, result, error, callbacks) -> None:
        done, on_error = callbacks
        self._busy = False
        self.progress.hide()
        self._state_mtime = self._mtime()
        # Nächsten nxm-Link erst nach dem Event-Loop-Durchlauf, damit die Meldung/Box hier zuerst kommt.
        QTimer.singleShot(0, self._pump_nxm)
        if error is None:
            self.say(done(result) if done else "Fertig.")
            self.refresh()
            self._update_nexus_card()
        else:
            self.refresh()
            if not (on_error and on_error(error)):
                self.say(f"Fehler: {error}")
                QMessageBox.critical(self, "Hat nicht geklappt", str(error))

    def _mtime(self) -> float:
        try:
            return pm.STATE_FILE.stat().st_mtime
        except OSError:
            return 0.0

    def _watch_state(self) -> None:
        """nxm-Downloads laufen in einem eigenen Prozess (vom Browser gestartet). Liste nachziehen."""
        if self._busy:
            return  # nicht „verbrauchen“, sonst fehlt die Änderung, bis man neu startet
        m = self._mtime()
        if m != self._state_mtime:
            self._state_mtime = m
            self.refresh()

    # ------------------------------------------------------------------ Eine Instanz, viele nxm-Links
    def _start_ipc(self) -> None:
        """Lauscht auf dem paramod-Socket. Der Browser startet bei jedem Klick auf „Vortex“
        `paramod nxm <link>`; der reicht den Link hierher weiter statt parallel loszulegen."""
        path = str(pm.gui_socket())
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        server = QLocalServer(self)
        server.setSocketOptions(QLocalServer.UserAccessOption)
        if not server.listen(path):
            if pm.send_to_gui("ping", timeout=1):
                return  # eine andere GUI ist schon zuständig
            QLocalServer.removeServer(path)  # Leiche von einem Absturz
            if not server.listen(path):
                self.say(f"nxm-Weiterleitung aus: {server.errorString()}")
                return
        server.newConnection.connect(self._ipc_accept)
        self._ipc = server

    def _ipc_accept(self) -> None:
        while self._ipc and self._ipc.hasPendingConnections():
            sock = self._ipc.nextPendingConnection()
            sock.readyRead.connect(lambda s=sock: self._ipc_read(s))
            sock.disconnected.connect(sock.deleteLater)
            self._ipc_read(sock)  # falls die Zeile schon vor dem connect() ankam

    def _ipc_read(self, sock) -> None:
        if not sock.canReadLine():
            return
        line = bytes(sock.readLine()).decode("utf-8", "replace").strip()
        cmd, _, arg = line.partition(" ")
        ok = True
        if cmd == "nxm" and arg:
            self._nxm_queue.append(arg.strip())
            self._bring_to_front()
            self._pump_nxm()
        elif cmd == "show":
            self._bring_to_front()
        elif cmd != "ping":
            ok = False
        sock.write(b"ok\n" if ok else b"no\n")
        sock.flush()
        sock.disconnectFromServer()

    def _bring_to_front(self) -> None:
        if self.isMinimized():
            self.showNormal()
        self.show()
        self.raise_()
        self.activateWindow()

    def _pump_nxm(self) -> None:
        """Einen nxm-Link nach dem anderen. Kommen mehrere, warten sie brav in der Schlange."""
        if self._busy or not self._nxm_queue:
            return
        url = self._nxm_queue.pop(0)
        rest = len(self._nxm_queue)
        try:
            link = nx.parse_nxm(url)
        except pm.ParamodError as e:
            nx.log("Nexus-Link unbrauchbar", str(e), error=True)
            self.say(f"Fehler: {e}")
            QMessageBox.critical(self, "Nexus-Link unbrauchbar", str(e))
            QTimer.singleShot(0, self._pump_nxm)
            return
        msg = f"Lade Nexus-Mod {link['mod_id']} …" + (f"  ({rest} weitere warten)" if rest else "")
        def job():
            nx.log("Link erhalten", url.split("?")[0])
            try:
                name = nx.handle_nxm(url, self._progress)
            except Exception as e:  # noqa: BLE001
                nx.log("Nexus-Download fehlgeschlagen", f"{type(e).__name__}: {e}", error=True)
                raise
            nx.log("Mod installiert", name)
            return name
        self._run(msg, job,
                  done=lambda name: f"„{name}“ von Nexus installiert. Nächste?")

    def closeEvent(self, event) -> None:  # noqa: N802
        if self._ipc:
            self._ipc.close()  # Socket weg, damit der nächste Klick ohne GUI installiert
            self._ipc = None
        super().closeEvent(event)


def _kde_blur(win: QMainWindow) -> None:
    """Bittet KWin (nur X11) um Unschärfe hinter dem Fenster. Wayland: kein Weg ohne KDE-Bibliotheken."""
    if QGuiApplication.platformName() != "xcb" or not shutil.which("xprop"):
        return
    try:
        subprocess.run(["xprop", "-id", str(int(win.winId())), "-f", "_KDE_NET_WM_BLUR_BEHIND_REGION",
                        "32c", "-set", "_KDE_NET_WM_BLUR_BEHIND_REGION", "0"],
                       timeout=3, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:  # noqa: BLE001
        pass


def main() -> None:
    if pm.send_to_gui("show", timeout=2):
        return  # läuft schon: das vorhandene Fenster nach vorn, keine zweite Instanz
    os.environ.setdefault("QT_ENABLE_HIGHDPI_SCALING", "1")
    app = QApplication.instance() or QApplication(sys.argv[:1])
    app.setApplicationName("paramod")
    app.setDesktopFileName("paramod")
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    app.setWindowIcon(QIcon.fromTheme("applications-games"))
    win = MainWindow()
    win.show()
    if win.see_through:
        _kde_blur(win)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
