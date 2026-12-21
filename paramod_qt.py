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

import base64
import html
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

from PySide6.QtCore import (QByteArray, QEvent, QObject, QPoint, QRectF, QRunnable, QSize, Qt, QThread, QThreadPool,
                            QTimer, QUrl, QtMsgType, Signal, qInstallMessageHandler)
from PySide6.QtGui import (QColor, QFont, QGuiApplication, QIcon, QImage, QKeySequence, QShortcut,
                           QLinearGradient, QPainter, QPainterPath, QPen, QPixmap,
                           QTextDocument)
from PySide6.QtNetwork import QLocalServer
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QComboBox, QFileDialog, QFrame,
                               QDialog, QGridLayout, QHBoxLayout, QInputDialog,
                               QLabel, QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMenu,
                               QMessageBox, QPlainTextEdit, QProgressBar, QPushButton, QScrollArea, QSizePolicy,
                               QStackedWidget, QStyle, QStyledItemDelegate, QTextBrowser, QVBoxLayout,
                               QWidget, QCheckBox, QRadioButton)

sys.path.insert(0, str(Path(__file__).resolve().parent))
import paramod as pm  # noqa: E402
import paramod_backup as bk  # noqa: E402
import paramod_browse as br  # noqa: E402
import paramod_check as chk  # noqa: E402
import paramod_curseforge as cf  # noqa: E402
import paramod_details as dt  # noqa: E402
import paramod_glass as glass  # noqa: E402
from paramod_glass import Backdrop, Glass, paint_card, paint_glass  # noqa: E402
import paramod_nexus as nx  # noqa: E402
import paramod_previews as pv  # noqa: E402
import paramod_profiles as prof  # noqa: E402
import paramod_reset as reset  # noqa: E402
import paramod_scan as scan  # noqa: E402
from paramod_i18n import t  # noqa: E402
import paramod_i18n as i18n  # noqa: E402
import paramod_log as plog  # noqa: E402

_log = plog.get("gui")

KIND_LABEL = {"mod": "Mod", "plugin": "Script (BepInEx)", "framework": "Framework",
              "workshop": "Workshop"}
TEXT = QColor(244, 246, 252)
MUTED = QColor(244, 246, 252, 150)
ACCENT = QColor(124, 156, 255)
OK, WARN, BAD = QColor(95, 211, 141), QColor(240, 179, 91), QColor(239, 111, 111)
RADIUS = 20
APP_NAME = "ParaMod"  # nur die Anzeige; Befehl, Paket und Ordner heißen weiter paramod

STYLE = """
* { color: rgba(244,246,252,235); font-size: 10pt; }
QMainWindow, QStackedWidget, QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; }
QLabel[muted="true"] { color: rgba(244,246,252,150); }
QLabel[h1="true"] { font-size: 19pt; font-weight: 700; }
QLabel[h2="true"] { font-size: 12pt; font-weight: 650; }
QLabel[h3="true"] { font-weight: 650; }
QPushButton {
  background: rgba(255,255,255,26); border: 1px solid rgba(255,255,255,46);
  border-top-color: rgba(255,255,255,80); border-radius: 14px; padding: 7px 16px;
}
QPushButton:hover { background: rgba(255,255,255,44); }
QPushButton:pressed { background: rgba(255,255,255,18); }
QPushButton:disabled { color: rgba(244,246,252,90); background: rgba(255,255,255,10);
  border-color: rgba(255,255,255,20); }
QPushButton[accent="true"] {
  background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 rgba(170,192,255,62), stop:1 rgba(124,156,255,38));
  border: 1px solid rgba(190,208,255,95); border-top-color: rgba(225,233,255,150);
  color: white; font-weight: 600;
}
QPushButton[accent="true"]:hover { background: qlineargradient(x1:0,y1:0,x2:0,y2:1,
  stop:0 rgba(180,200,255,90), stop:1 rgba(134,164,255,60)); }
QPushButton[accent="true"]:pressed { background: rgba(124,156,255,30); }
QPushButton[accent="true"]:disabled { background: rgba(255,255,255,10); color: rgba(244,246,252,90);
  border-color: rgba(255,255,255,20); }
QPushButton:checked { background: rgba(124,156,255,110); border-color: rgba(170,195,255,200); color: white; }
QPushButton[danger="true"] {
  background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 rgba(255,120,120,105), stop:1 rgba(222,84,84,80));
  border: 1px solid rgba(255,150,150,150); border-top-color: rgba(255,200,200,190);
  color: white; font-weight: 600; }
QPushButton[danger="true"]:hover { background: qlineargradient(x1:0,y1:0,x2:0,y2:1,
  stop:0 rgba(255,135,135,140), stop:1 rgba(232,96,96,110)); }
QPushButton[danger="true"]:disabled { background: rgba(222,92,92,18); color: rgba(255,255,255,90);
  border-color: rgba(255,160,160,35); }
QPushButton[tab="true"] { background: transparent; border: 1px solid transparent; border-radius: 16px;
  padding: 7px 20px; color: rgba(244,246,252,165); }
QPushButton[tab="true"]:hover { color: white; background: rgba(255,255,255,20); }
QPushButton[tab="true"]:checked { color: white; background: rgba(255,255,255,52);
  border: 1px solid rgba(255,255,255,90); }
QPushButton[icon="true"] { padding: 7px 13px; }
QPushButton[alert="true"] { color: rgb(240,179,91); }
QPushButton[alert="true"]:checked { color: rgb(255,205,130); }
QFrame#selbar { background: rgba(255,255,255,14); border: 1px solid rgba(255,255,255,40); border-radius: 16px; }
QFrame#problem { background: rgba(255,255,255,13); border: 1px solid rgba(255,255,255,34); border-radius: 14px; }
QFrame#problem[level="error"] { border-color: rgba(239,111,111,150); background: rgba(239,111,111,22); }
QFrame#problem[level="warn"] { border-color: rgba(240,179,91,130); }
QFrame#problem[ignored="true"] { background: rgba(255,255,255,6); border: 1px dashed rgba(255,255,255,40); }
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
QPlainTextEdit { background: rgba(0,0,0,55); border: 1px solid rgba(255,255,255,40); border-radius: 12px;
  padding: 6px 8px; }
QMenu { background: transparent; border: none; padding: 8px; }
QMenu::item { padding: 7px 22px 7px 14px; border-radius: 9px; background: transparent; }
QMenu::item:selected { background: rgba(255,255,255,46); }
QMenu::item:disabled { color: rgba(244,246,252,90); }
QMenu::separator { height: 1px; background: rgba(255,255,255,34); margin: 5px 10px; }
QCheckBox::indicator { width: 18px; height: 18px; border-radius: 6px;
  border: 1px solid rgba(255,255,255,90); background: rgba(255,255,255,20); }
QCheckBox::indicator:checked { background: rgba(124,156,255,220); }
QTextBrowser { background: rgba(0,0,0,40); border: 1px solid rgba(255,255,255,30); border-radius: 14px;
  padding: 10px 6px 10px 14px; selection-background-color: rgba(124,156,255,160); }
QListWidget[files="true"]::item { padding: 8px 10px; margin: 2px 0; border-radius: 11px;
  border: 1px solid rgba(255,255,255,22); background: rgba(255,255,255,10); }
QListWidget[files="true"]::item:hover { background: rgba(255,255,255,26); }
QListWidget[files="true"]::item:selected { background: rgba(124,156,255,95); border-color: rgba(170,195,255,170);
  color: white; }
QListWidget[files="true"]::item:disabled { color: rgba(244,246,252,90); }
QLabel#dropzone { background: rgba(18,22,40,170); border: 2px dashed rgba(170,195,255,210); border-radius: 26px;
  font-size: 17pt; font-weight: 650; color: white; }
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


# Zusätze für die Designs "dark" und "clear": Die Linse unter Knöpfen und Feldern malt ControlGlass
# (paramod_glass), das Stylesheet legt nur noch Schimmer, Lichtkante und Text darüber.
LENS_STYLE = """
QPushButton {
  background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 rgba(255,255,255,%(b0)d), stop:0.6 rgba(255,255,255,%(b1)d),
    stop:1 rgba(255,255,255,%(b2)d));
  border: 1px solid rgba(255,255,255,%(edge)d); border-top-color: rgba(255,255,255,%(top)d);
  border-bottom-color: rgba(255,255,255,%(bottom)d); border-radius: 16px; padding: 7px 17px;
}
QPushButton:hover { background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 rgba(255,255,255,%(h0)d),
  stop:0.6 rgba(255,255,255,%(h1)d), stop:1 rgba(255,255,255,%(h2)d)); border-top-color: rgba(255,255,255,%(htop)d); }
QPushButton:pressed { background: rgba(0,0,0,40); }
QPushButton:disabled { background: rgba(255,255,255,8); border-color: rgba(255,255,255,18); }
QPushButton:checked { background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 rgba(150,178,255,110),
  stop:1 rgba(124,156,255,70)); border-color: rgba(170,195,255,150); border-top-color: rgba(220,230,255,210); }
QPushButton[accent="true"] {
  background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 rgba(150,180,255,95), stop:0.6 rgba(110,145,255,55),
    stop:1 rgba(124,156,255,75));
  border: 1px solid rgba(170,195,255,110); border-top-color: rgba(220,230,255,190); }
QPushButton[accent="true"]:hover { background: qlineargradient(x1:0,y1:0,x2:0,y2:1,
  stop:0 rgba(165,192,255,130), stop:0.6 rgba(124,156,255,80), stop:1 rgba(134,164,255,100)); }
QPushButton[danger="true"] {
  background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 rgba(255,120,110,120), stop:0.6 rgba(222,84,84,80),
    stop:1 rgba(232,96,96,100));
  border: 1px solid rgba(255,150,140,140); border-top-color: rgba(255,205,200,200); }
QPushButton[danger="true"]:hover { background: qlineargradient(x1:0,y1:0,x2:0,y2:1,
  stop:0 rgba(255,135,125,150), stop:1 rgba(232,96,96,120)); }
QPushButton[tab="true"] { background: transparent; border: 1px solid transparent; border-radius: 16px;
  padding: 7px 20px; }
QPushButton[tab="true"]:hover { background: rgba(255,255,255,16); }
QPushButton[tab="true"]:checked { color: white; background: qlineargradient(x1:0,y1:0,x2:0,y2:1,
  stop:0 rgba(255,255,255,%(tab0)d), stop:1 rgba(255,255,255,%(tab1)d));
  border: 1px solid rgba(255,255,255,%(tabedge)d); border-top-color: rgba(255,255,255,%(tabtop)d); }
QLineEdit, QComboBox { background: transparent; border: 1px solid rgba(255,255,255,%(edge)d);
  border-top-color: rgba(255,255,255,%(ftop)d); border-radius: 16px; }
QLineEdit { padding: 7px 14px; }
QComboBox { padding: 6px 30px 6px 14px; }
QComboBox:on { background: rgba(255,255,255,14); }
QFrame#selbar { background: rgba(255,255,255,8); border: 1px solid rgba(255,255,255,%(edge)d);
  border-top-color: rgba(255,255,255,%(top)d); }
QFrame#problem { background: rgba(255,255,255,7); border: 1px solid rgba(255,255,255,%(edge)d);
  border-top-color: rgba(255,255,255,%(top)d); }
QPlainTextEdit, QTextBrowser { background: rgba(0,0,0,70); border: 1px solid rgba(255,255,255,%(edge)d);
  border-top-color: rgba(255,255,255,%(ftop)d); }
QListWidget[files="true"]::item { background: rgba(255,255,255,7); border: 1px solid rgba(255,255,255,%(edge)d); }
QCheckBox::indicator { background: rgba(0,0,0,60); border: 1px solid rgba(255,255,255,70); }
QCheckBox::indicator:checked { background: rgba(72,178,132,235); border-color: rgba(170,240,200,200); }
QMessageBox, QInputDialog, QFileDialog { background: #12141c; }
"""
_LENS_VALUES = {
    "dark": dict(b0=26, b1=5, b2=13, edge=34, top=72, bottom=22, h0=41, h1=13, h2=20, htop=95,
                 tab0=44, tab1=20, tabedge=40, tabtop=110, ftop=50),
    "clear": dict(b0=41, b1=8, b2=20, edge=64, top=140, bottom=30, h0=66, h1=20, h2=31, htop=170,
                  tab0=58, tab1=26, tabedge=70, tabtop=150, ftop=90),
}


def style_for(name: str | None = None) -> str:
    """Stylesheet für ein Design: Grund-Stil plus die Glas-Zusätze für "dark"/"clear"."""
    name = name or glass.theme()
    return STYLE + (LENS_STYLE % _LENS_VALUES[name] if name in _LENS_VALUES else "")


def open_path(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)
    subprocess.Popen(["xdg-open", str(path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


# =========================================================================== Fehlersuche
def copy_report() -> None:
    """Bericht für Bug-Reports (Version, System, Log-Ende, Keys geschwärzt) in die Zwischenablage."""
    QGuiApplication.clipboard().setText(plog.report())


def report_bug() -> None:
    copy_report()
    pm.open_url(plog.ISSUES_URL)


def bug_box(parent, title: str, text: str) -> None:
    """Fehlermeldung für echte Bugs: mit Weg zum Log und Knöpfen für den Bug-Report."""
    box = QMessageBox(parent)
    box.setIcon(QMessageBox.Critical)
    box.setWindowTitle(title)
    box.setText(text)
    box.setInformativeText(t("Das sieht nach einem Bug in paramod aus, nicht nach deinem Fehler. "
                             "Details stehen im Log:\n{path}", path=plog.LOG_FILE))
    copy = box.addButton(t("Fehlerbericht kopieren"), QMessageBox.ActionRole)
    report = box.addButton(t("Fehler melden"), QMessageBox.ActionRole)
    box.addButton(QMessageBox.Close)
    box.exec()
    if box.clickedButton() is copy:
        copy_report()
    elif box.clickedButton() is report:
        report_bug()


def _job_name(fn) -> str:
    return getattr(fn, "__qualname__", None) or type(fn).__name__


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

# Backdrop, Glass, paint_glass, Linse: siehe paramod_glass.py


POPUP_RADIUS = 14
POPUP_BASE = QColor(24, 26, 46, 228)  # dunkler Grund, damit Text auch über dem Fensterrand lesbar bleibt
POPUP_BASE_DARK = QColor(10, 11, 17, 238)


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
    paint_glass(p, popup, POPUP_RADIUS, 18, bd, off, POPUP_BASE if not glass.lens_on() else POPUP_BASE_DARK)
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


class ThemeTile(QPushButton):
    """Auswahlkachel fürs Design: kleine Vorschau (Hintergrund + zwei Glasflächen), Name, Beschreibung."""

    PREVIEW_H = 78

    def __init__(self, key: str, title: str, desc: str) -> None:
        super().__init__()
        self.key, self.title, self.desc = key, title, desc
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setProperty("nolens", True)
        self.setMinimumSize(180, 172)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self._pv: QPixmap | None = None

    def _preview(self, w: int, h: int) -> QPixmap:
        dpr = max(1.0, self.devicePixelRatioF())
        if self._pv is not None and self._pv.width() == round(w * dpr):
            return self._pv
        pix = QPixmap(round(w * dpr), round(h * dpr))
        pix.setDevicePixelRatio(dpr)
        pix.fill(Qt.transparent)
        p = QPainter(pix)
        p.setRenderHint(QPainter.Antialiasing)
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(0, 0, w, h), 12, 12)
        p.setClipPath(clip)
        glass.paint_background(p, self.key, w, h)
        for rr in (QRectF(10, 10, w * 0.26, h - 20), QRectF(18 + w * 0.26, 10, w - 28 - w * 0.26, h - 20)):
            path = QPainterPath()
            path.addRoundedRect(rr, 8, 8)
            if self.key == "frost":
                p.fillPath(path, QColor(255, 255, 255, 46))
                p.setPen(QPen(QColor(255, 255, 255, 110), 1))
            elif self.key == "clear":
                p.fillPath(path, QColor(255, 255, 255, 12))
                p.setPen(QPen(QColor(255, 255, 255, 150), 1.2))
            else:
                p.fillPath(path, QColor(6, 7, 12, 140))
                p.setPen(QPen(QColor(255, 255, 255, 60), 1))
            p.drawPath(path)
        p.end()
        self._pv = pix
        return pix

    def paintEvent(self, e) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        on, hover = self.isChecked(), self.underMouse()
        path = QPainterPath()
        path.addRoundedRect(r, 16, 16)
        p.fillPath(path, QColor(124, 156, 255, 40) if on else QColor(255, 255, 255, 18 if hover else 8))
        p.setPen(QPen(QColor(150, 190, 255, 230), 1.6) if on else QPen(QColor(255, 255, 255, 40), 1))
        p.drawPath(path)
        p.drawPixmap(10, 10, self._preview(self.width() - 20, self.PREVIEW_H))
        f = QFont(self.font())
        f.setWeight(QFont.DemiBold)
        f.setPointSizeF(f.pointSizeF() * 1.1)
        p.setFont(f)
        p.setPen(TEXT)
        p.drawText(QRectF(14, self.PREVIEW_H + 18, self.width() - 28, 22), Qt.AlignLeft | Qt.AlignVCenter, self.title)
        p.setFont(self.font())
        p.setPen(MUTED)
        p.drawText(QRectF(14, self.PREVIEW_H + 42, self.width() - 28, self.height() - self.PREVIEW_H - 46),
                   Qt.AlignLeft | Qt.AlignTop | Qt.TextWordWrap, self.desc)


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
    ask = Signal(object)                         # Rückfrage aus einem Job: {"err": …, "answer": bool}


class BgJob(QRunnable):
    """Wie Job, aber ohne Fortschrittsbalken und ohne die Oberfläche zu sperren (Suche, Kategorien)."""
    def __init__(self, fn, bridge: Bridge, callback) -> None:
        super().__init__()
        self.fn, self.bridge, self.callback = fn, bridge, callback

    def run(self) -> None:
        try:
            self.bridge.bg.emit(self.callback, self.fn(), None)
        except Exception as e:  # noqa: BLE001
            plog.log_error(e, f"Hintergrund-Job {_job_name(self.fn)}", _log)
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
            plog.log_error(e, f"Job {_job_name(self.fn)}", _log)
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
            except Exception as e:  # noqa: BLE001
                _log.debug("Workshop-Titel: %s: %s", type(e).__name__, e)
        for m in self.mods:
            try:
                with nx._Lock():  # schreibt evtl. picture_url in state.json
                    path = pv.find_preview(m)
            except Exception as e:  # noqa: BLE001
                _log.debug("Vorschau für %s: %s: %s", m.get("name"), type(e).__name__, e)
                path = None
            self.bridge.preview.emit(m["name"], str(path or ""))


# =========================================================================== Mod-Liste & -Kacheln

THUMB = QSize(128, 72)
TILE = QSize(224, 216)
TILE_IMG = QSize(208, 117)
SWITCH = QSize(38, 22)
LEVEL_COLOR = {"error": BAD, "warn": WARN, "info": ACCENT}


def paint_switch(p: QPainter, rect: QRectF, on: bool, live: bool = True) -> None:
    """Kippschalter wie im Systemmenü: grün = an. live=False (Workshop): blass, weil nur im Spiel schaltbar."""
    p.setBrush(Qt.NoBrush)  # drawPath füllt sonst mit dem Pinsel vom letzten Aufruf
    path = QPainterPath()
    path.addRoundedRect(rect, rect.height() / 2, rect.height() / 2)
    col = QColor(72, 178, 132, 235) if on else QColor(255, 255, 255, 38)
    if not live:
        col.setAlpha(col.alpha() // 2)
    p.fillPath(path, col)
    p.setPen(QPen(QColor(255, 255, 255, 80 if live else 40), 1))
    p.drawPath(path)
    d = rect.height() - 6
    x = rect.right() - 3 - d if on else rect.left() + 3
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(255, 255, 255, 245 if live else 150))
    p.drawEllipse(QRectF(x, rect.top() + 3, d, d))
    p.setBrush(Qt.NoBrush)


def paint_check(p: QPainter, rect: QRectF, checked: bool) -> None:
    p.setBrush(Qt.NoBrush)
    path = QPainterPath()
    path.addRoundedRect(rect, 6, 6)
    p.fillPath(path, QColor(124, 156, 255, 235) if checked else QColor(10, 12, 24, 120))
    p.setPen(QPen(QColor(255, 255, 255, 200 if checked else 150), 1.2))
    p.drawPath(path)
    if checked:
        p.setPen(QPen(QColor(13, 18, 38), 2.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        c = rect.center()
        tick = QPainterPath()
        tick.moveTo(c.x() - rect.width() * 0.25, c.y())
        tick.lineTo(c.x() - rect.width() * 0.06, c.y() + rect.height() * 0.2)
        tick.lineTo(c.x() + rect.width() * 0.27, c.y() - rect.height() * 0.2)
        p.drawPath(tick)


def paint_pill(p: QPainter, rect: QRectF, text: str, color: QColor, solid: bool = False) -> None:
    """Kleines Etikett. solid: dunkler Grund, damit es auch über Bildern lesbar bleibt."""
    p.setBrush(Qt.NoBrush)
    bp = QPainterPath()
    bp.addRoundedRect(rect, rect.height() / 2, rect.height() / 2)
    c = QColor(color)
    if solid:
        p.fillPath(bp, QColor(12, 14, 28, 190))
    else:
        c.setAlpha(45)
        p.fillPath(bp, c)
    c.setAlpha(150)
    p.setPen(QPen(c, 1))
    p.drawPath(bp)
    p.setPen(color)
    p.drawText(rect, Qt.AlignCenter, text)


def paint_issue(p: QPainter, center_x: float, center_y: float, level: str) -> None:
    """Rundes „!“ für Mods, die im Konflikte-Reiter auftauchen."""
    col = LEVEL_COLOR.get(level, WARN)
    r = QRectF(center_x - 9, center_y - 9, 18, 18)
    p.setPen(QPen(QColor(255, 255, 255, 200), 1.2))
    p.setBrush(col)
    p.drawEllipse(r)
    f = QFont(p.font())
    f.setBold(True)
    f.setPixelSize(12)
    p.setFont(f)
    p.setPen(QColor(20, 16, 10))
    p.drawText(r, Qt.AlignCenter, "!")
    p.setBrush(Qt.NoBrush)


def folder_icon(size: int = 36) -> QIcon:
    """Schlichtes Ordner-Symbol im Stil der Oberfläche (Linien, hell), unabhängig vom Icon-Theme."""
    pix = QPixmap(size, size)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    s = size / 18
    path = QPainterPath()
    path.moveTo(2 * s, 4.5 * s)
    path.lineTo(7 * s, 4.5 * s)
    path.lineTo(8.6 * s, 6.2 * s)
    path.lineTo(16 * s, 6.2 * s)
    path.lineTo(16 * s, 14.5 * s)
    path.lineTo(2 * s, 14.5 * s)
    path.closeSubpath()
    p.fillPath(path, QColor(255, 255, 255, 40))
    p.setPen(QPen(QColor(244, 246, 252, 230), 1.5 * s / 2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.drawPath(path)
    p.drawLine(QPoint(int(2 * s), int(8 * s)), QPoint(int(16 * s), int(8 * s)))
    p.end()
    return QIcon(pix)


class _OnResize(QObject):
    def __init__(self, parent: QObject, fn) -> None:
        super().__init__(parent)
        self.fn = fn

    def eventFilter(self, obj, e) -> bool:  # noqa: N802
        if e.type() == QEvent.Resize:
            QTimer.singleShot(0, self.fn)
        return False


class _ModDelegate(QStyledItemDelegate):
    """Gemeinsames für Zeilen und Kacheln: Schalter anklickbar, ohne dabei die Auswahl zu ändern."""

    def __init__(self, app: "MainWindow") -> None:
        super().__init__()
        self.app = app

    def switch_rect(self, rect) -> QRectF:  # pragma: no cover - Unterklassen
        raise NotImplementedError

    def editorEvent(self, event, model, option, index) -> bool:  # noqa: N802
        if event.type() not in (QEvent.MouseButtonPress, QEvent.MouseButtonRelease, QEvent.MouseButtonDblClick):
            return False
        if event.button() != Qt.LeftButton:
            return False
        m = index.data(Qt.UserRole)
        if not m or not self.switch_rect(option.rect).adjusted(-5, -5, 5, 5).contains(event.position()):
            return False
        if event.type() == QEvent.MouseButtonRelease:
            # Nicht mitten im Maus-Event die Liste neu aufbauen (refresh löscht die Einträge).
            QTimer.singleShot(0, lambda n=m["name"]: self.app.switch_mod(n))
        return True

    def _frame(self, p: QPainter, option, radius: float, pad=(4, 4, -8, -4)) -> QRectF:
        r = QRectF(option.rect).adjusted(*pad)
        sel = bool(option.state & QStyle.State_Selected)
        hover = bool(option.state & QStyle.State_MouseOver)
        paint_card(p, r, radius, sel, hover)
        return r


class ModDelegate(_ModDelegate):
    """Listenansicht: Bild links, Name + Infos, rechts Quelle, Größe und Schalter."""

    def sizeHint(self, option, index) -> QSize:  # noqa: N802
        return QSize(200, THUMB.height() + 20)

    def switch_rect(self, rect) -> QRectF:
        r = QRectF(rect).adjusted(4, 4, -8, -4)
        return QRectF(r.right() - 16 - SWITCH.width(), r.bottom() - 12 - SWITCH.height(),
                      SWITCH.width(), SWITCH.height())

    def paint(self, p: QPainter, option, index) -> None:
        m = index.data(Qt.UserRole)
        if not m:
            return
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        r = self._frame(p, option, 16)
        sel = bool(option.state & QStyle.State_Selected)

        tx, ty = int(r.left()) + 6, int(r.top()) + 6
        if self.app._select_mode:
            paint_check(p, QRectF(r.left() + 12, r.center().y() - 10, 20, 20), sel)
            tx += 36
        if not m["enabled"]:
            p.setOpacity(0.45)
        p.drawPixmap(tx, ty, self.app.thumb(m))
        p.setOpacity(1)
        issue = self.app._issues.get(m["name"])
        if issue:
            paint_issue(p, tx + THUMB.width() - 4, ty + 4, issue)

        x = tx + THUMB.width() + 16
        right = r.right() - 16
        f = QFont(option.font)
        f.setPointSizeF(f.pointSizeF() * 1.15)
        f.setWeight(QFont.DemiBold)
        p.setFont(f)
        p.setPen(TEXT if m["enabled"] else MUTED)
        title = pm.shown_name(m) if (m.get("label") or not m["workshop"]) else (m["title"] or t("Workshop-Item"))
        p.drawText(QRectF(x, r.top() + 12, right - x - 150, 24), Qt.AlignLeft | Qt.AlignVCenter,
                   p.fontMetrics().elidedText(title, Qt.ElideRight, int(right - x - 150)))
        p.setFont(option.font)
        p.setPen(MUTED)
        bits = [t(KIND_LABEL.get(m["kind"], m["kind"]))]
        if m.get("label"):
            bits.insert(0, m["workshop_id"] and f"ID {m['workshop_id']}" or m["name"])
        if m["version"]:
            bits.append(f"v{m['version']}")
        if m["workshop"] and not m.get("label"):
            bits.append(f"ID {m['workshop_id']}")
        if not m["enabled"]:
            bits.append(t("aus"))
        sw = self.switch_rect(option.rect)
        p.drawText(QRectF(x, r.top() + 38, sw.left() - x - 90, 20), Qt.AlignLeft | Qt.AlignVCenter,
                   p.fontMetrics().elidedText("  ·  ".join(bits), Qt.ElideRight, int(sw.left() - x - 90)))

        text, color = self.app.source_badge(m)
        bw = p.fontMetrics().horizontalAdvance(text) + 22
        paint_pill(p, QRectF(right - bw, r.top() + 12, bw, 24), text, color)

        size = self.app._sizes.get(m["name"])
        if size is not None:
            p.setPen(MUTED)
            p.drawText(QRectF(sw.left() - 100, sw.top(), 88, sw.height()), Qt.AlignRight | Qt.AlignVCenter,
                       human_size(size))
        paint_switch(p, sw, m["enabled"], live=not m["workshop"])
        p.restore()


class TileDelegate(_ModDelegate):
    """Kachelansicht: großes Bild, Quelle als Etikett drauf, darunter Name, Schalter und Größe.
    Die Breite passt sich an, damit die Kacheln die Zeile füllen (siehe MainWindow._fit_tiles)."""

    def sizeHint(self, option, index) -> QSize:  # noqa: N802
        return QSize(self.app._tile_w, TILE.height())

    def switch_rect(self, rect) -> QRectF:
        r = QRectF(rect).adjusted(4, 4, -4, -4)
        return QRectF(r.left() + 12, r.bottom() - 12 - SWITCH.height(), SWITCH.width(), SWITCH.height())

    def paint(self, p: QPainter, option, index) -> None:
        m = index.data(Qt.UserRole)
        if not m:
            return
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        r = self._frame(p, option, 18, pad=(4, 4, -4, -4))
        sel = bool(option.state & QStyle.State_Selected)

        ix, iy = int(r.left()) + 4, int(r.top()) + 4
        img = QSize(int(r.width()) - 8, TILE_IMG.height())
        if not m["enabled"]:
            p.setOpacity(0.45)
        p.drawPixmap(ix, iy, self.app.thumb(m, img, 14))
        p.setOpacity(1)
        text, color = self.app.source_badge(m)
        fm = p.fontMetrics()
        bw = min(fm.horizontalAdvance(text) + 18, img.width() - 60)
        paint_pill(p, QRectF(ix + 8, iy + 8, bw, 22), fm.elidedText(text, Qt.ElideRight, int(bw - 14)),
                   color, solid=True)
        if self.app._select_mode:
            paint_check(p, QRectF(ix + img.width() - 30, iy + 8, 22, 22), sel)
        issue = self.app._issues.get(m["name"])
        if issue:
            cx = ix + img.width() - (48 if self.app._select_mode else 18)
            paint_issue(p, cx, iy + 19, issue)

        x, w = r.left() + 12, r.width() - 24
        y = iy + img.height() + 8
        f = QFont(option.font)
        f.setWeight(QFont.DemiBold)
        f.setPointSizeF(f.pointSizeF() * 1.05)
        p.setFont(f)
        p.setPen(TEXT if m["enabled"] else MUTED)
        p.drawText(QRectF(x, y, w, 22), Qt.AlignLeft | Qt.AlignVCenter,
                   p.fontMetrics().elidedText(pm.shown_name(m), Qt.ElideRight, int(w)))
        p.setFont(option.font)
        p.setPen(MUTED)
        sub = m["name"] if m.get("label") and not m["workshop"] else t(KIND_LABEL.get(m["kind"], m["kind"]))
        if m["version"]:
            sub += f" · v{m['version']}"
        p.drawText(QRectF(x, y + 22, w, 18), Qt.AlignLeft | Qt.AlignVCenter,
                   p.fontMetrics().elidedText(sub, Qt.ElideRight, int(w)))
        sw = self.switch_rect(option.rect)
        paint_switch(p, sw, m["enabled"], live=not m["workshop"])
        size = self.app._sizes.get(m["name"])
        if size is not None:
            p.setPen(MUTED)  # paint_switch hinterlässt keinen Stift
            p.drawText(QRectF(sw.right() + 8, sw.top(), r.right() - 12 - sw.right() - 8, sw.height()),
                       Qt.AlignRight | Qt.AlignVCenter, human_size(size))
        p.restore()


# =========================================================================== Stöbern (Karten)

CARD = QSize(212, 206)
CARD_IMG = QSize(196, 110)


def short_num(n) -> str:
    n = int(n or 0)
    en = i18n.lang() == "en"
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M" if en else f"{n / 1_000_000:.1f} Mio".replace(".", ",")
    if n >= 10_000:
        return f"{n // 1000}k" if en else f"{n // 1000} Tsd"
    return f"{n:,}" if en else f"{n:,}".replace(",", ".")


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
        paint_card(p, r, 18, sel, hover)

        ix, iy = int(r.left()) + 4, int(r.top()) + 4
        p.drawPixmap(ix, iy, self.app.net_thumb(it["thumb_url"], it["name"], CARD_IMG, 14))
        if it.get("installed"):
            txt = t("installiert")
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
                   p.fontMetrics().elidedText(t("von {who}", who=it["author"] or "?"), Qt.ElideRight, int(w)))
        stats = f"⬇ {short_num(it['downloads'])}   ♥ {short_num(it['likes'])}"
        p.drawText(QRectF(x, y + 42, w, 20), Qt.AlignLeft | Qt.AlignVCenter,
                   p.fontMetrics().elidedText(stats, Qt.ElideRight, int(w)))
        p.restore()


# =========================================================================== Downloads (Zeilen)

DL_ROW = 68
# Status → (Text, Farbe, Zeichen). Zeichen aus DejaVu Sans, die gibt's auf praktisch jedem Linux.
DL_STATES = {
    "queued": ("In Warteschlange", MUTED, "…"),
    "download": ("Lädt", ACCENT, "↓"),
    "install": ("Wird installiert", WARN, "⚙"),
    "done": ("Fertig", OK, "✓"),
    "error": ("Fehler", BAD, "✕"),
    "cancelled": ("Abgebrochen", MUTED, "–"),
}


def human_size(n: int) -> str:
    mb = n / 1_048_576
    s = f"{mb:.1f} MB" if mb >= 1 else f"{n / 1024:.0f} KB"
    return s if i18n.lang() == "en" else s.replace(".", ",")


class DownloadDelegate(QStyledItemDelegate):
    def __init__(self, app: "MainWindow") -> None:
        super().__init__()
        self.app = app

    def sizeHint(self, option, index) -> QSize:  # noqa: N802
        return QSize(200, DL_ROW)

    def _detail(self, e: dict) -> tuple[str, QColor]:
        st = e["state"]
        if st == "queued":
            return t("Platz {n} in der Warteschlange", n=self.app._queued_pos(e)), MUTED
        if st == "download":
            if e["t"]:
                pct = int(e["d"] * 100 / e["t"])
                return f"{human_size(e['d'])} / {human_size(e['t'])}  ·  {pct} %", MUTED
            return t("Verbinde …"), MUTED
        if st == "install":
            return t("Entpacken und einsortieren …"), MUTED
        when = time.strftime("%H:%M", time.localtime(e["finished"])) if e["finished"] else ""
        msg = (e["msg"] or "").replace("\n", " ")
        return (f"{when}  ·  {msg}" if when else msg), (BAD if st == "error" else MUTED)

    def paint(self, p: QPainter, option, index) -> None:
        e = self.app._dl_entry(index.data(Qt.UserRole))
        if not e:
            return
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(option.rect).adjusted(4, 3, -4, -3)
        sel = bool(option.state & QStyle.State_Selected)
        hover = bool(option.state & QStyle.State_MouseOver)
        if glass.lens_on():
            paint_card(p, r, 14, sel, hover)
        else:
            path = QPainterPath()
            path.addRoundedRect(r, 14, 14)
            p.fillPath(path, QColor(255, 255, 255, 46 if sel else 24 if hover else 12))
            if sel:
                p.setPen(QPen(QColor(150, 178, 255, 190), 1))
                p.drawPath(path)
        text, color, glyph = DL_STATES[e["state"]]

        # Runder Status-Knopf links
        c = QRectF(r.left() + 12, r.center().y() - 17, 34, 34)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(color.red(), color.green(), color.blue(), 60))
        p.drawEllipse(c)
        p.setPen(QPen(QColor(color.red(), color.green(), color.blue(), 200), 1))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(c)
        gf = QFont(option.font)
        gf.setPointSizeF(gf.pointSizeF() * 1.25)
        gf.setWeight(QFont.Bold)
        p.setFont(gf)
        p.setPen(color)
        p.drawText(c, Qt.AlignCenter, glyph)

        # Status-Chip rechts
        chip_txt = t(text)
        p.setFont(option.font)
        fm = p.fontMetrics()
        cw = fm.horizontalAdvance(chip_txt) + 22
        chip = QRectF(r.right() - cw - 12, r.top() + 12, cw, 22)
        cp = QPainterPath()
        cp.addRoundedRect(chip, 11, 11)
        p.fillPath(cp, QColor(color.red(), color.green(), color.blue(), 45))
        p.setPen(QPen(QColor(color.red(), color.green(), color.blue(), 170), 1))
        p.drawPath(cp)
        p.setPen(color)
        p.drawText(chip, Qt.AlignCenter, chip_txt)

        # Titel + Quelle, darunter Details
        x = c.right() + 14
        w = chip.left() - x - 12
        tf = QFont(option.font)
        tf.setWeight(QFont.DemiBold)
        p.setFont(tf)
        p.setPen(TEXT)
        title = f"{e['title']}  ·  {e['source']}"
        p.drawText(QRectF(x, r.top() + 10, w, 22), Qt.AlignLeft | Qt.AlignVCenter,
                   p.fontMetrics().elidedText(title, Qt.ElideRight, int(w)))
        p.setFont(option.font)
        detail, dcol = self._detail(e)
        p.setPen(dcol)
        full_w = r.right() - 14 - x
        p.drawText(QRectF(x, r.top() + 32, full_w, 20), Qt.AlignLeft | Qt.AlignVCenter,
                   p.fontMetrics().elidedText(detail, Qt.ElideRight, int(full_w)))

        # Fortschrittsbalken unten, solange geladen wird
        if e["state"] == "download" and e["t"]:
            bar = QRectF(x, r.bottom() - 9, full_w, 4)
            bp = QPainterPath()
            bp.addRoundedRect(bar, 2, 2)
            p.fillPath(bp, QColor(255, 255, 255, 30))
            done = QRectF(bar.left(), bar.top(), bar.width() * min(1.0, e["d"] / e["t"]), bar.height())
            dp = QPainterPath()
            dp.addRoundedRect(done, 2, 2)
            p.fillPath(dp, QColor(150, 178, 255, 230))
        p.restore()


# =========================================================================== Hauptfenster

class ResetDialog(QDialog):
    """„Alles zurücksetzen“: zeigt genau, was weg wäre, und lässt erst nach Tipp-Bestätigung löschen."""

    def __init__(self, parent: QWidget, see_through: bool = False) -> None:
        super().__init__(parent)
        self.setWindowTitle(t("Alles zurücksetzen"))
        self.resize(760, 640)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        bd = Backdrop(False)
        outer.addWidget(bd)
        root = QVBoxLayout(bd)
        root.setContentsMargins(18, 16, 18, 16)
        root.setSpacing(12)

        box, bl = glass_box()
        bl.addWidget(label(t("Alles zurücksetzen"), h2=True))
        bl.addWidget(label(t("Löscht Mods, Script-Mods, Loader und Caches, damit du bei null anfangen kannst. "
                             "Das ist endgültig, es gibt keinen Papierkorb."), muted=True, wrap=True))
        self.checks: dict[str, QCheckBox] = {}
        for key, text in (("mods", "Alle Mods (auch deaktivierte)"),
                          ("scripts", "Alle Script-Mods, Plugins und Loader (BepInEx, Configuration Manager)"),
                          ("cache", "Caches des Spiels und von paramod, falls vorhanden")):
            c = QCheckBox(t(text))
            c.setChecked(True)
            c.toggled.connect(lambda _=False: self._update())
            bl.addWidget(c)
            self.checks[key] = c
        root.addWidget(box)

        lst, ll = glass_box(margins=(14, 12, 14, 12))
        self.summary = label("", h3=True)
        ll.addWidget(self.summary)
        self.view = QPlainTextEdit()
        self.view.setReadOnly(True)
        self.view.setLineWrapMode(QPlainTextEdit.WidgetWidth)
        ll.addWidget(self.view, 1)
        ll.addWidget(label(t("Bleibt garantiert: Spielstände und Optionen (MySavedGames, Local, MyOptions, "
                             "MyPremade…), Workshop-Abos (gehören Steam), das Spiel selbst, deine API-Keys und "
                             "paramod-Einstellungen."), muted=True, wrap=True))
        root.addWidget(lst, 1)

        conf, cl = glass_box(margins=(14, 12, 14, 12))
        self.chk_backup = QCheckBox(t("Vorher ein Backup aller Mods speichern (empfohlen)"))
        self.chk_backup.setChecked(True)
        cl.addWidget(self.chk_backup)
        self.word = t("LÖSCHEN")
        r = QHBoxLayout()
        r.addWidget(label(t("Zum Bestätigen {word} eintippen:", word=self.word)))
        self.confirm = QLineEdit()
        self.confirm.setPlaceholderText(self.word)
        self.confirm.textChanged.connect(lambda _: self._update_ok())
        r.addWidget(self.confirm, 1)
        cl.addLayout(r)
        r = QHBoxLayout()
        r.addStretch(1)
        r.addWidget(button(t("Abbrechen"), self.reject))
        self.btn_ok = prop(button(t("Endgültig löschen"), self.accept), danger=True)
        r.addWidget(self.btn_ok)
        cl.addLayout(r)
        root.addWidget(conf)
        self.items: list[dict] = []
        self._update()

    def groups(self) -> list[str]:
        return [k for k, c in self.checks.items() if c.isChecked()]

    @staticmethod
    def _short(p: Path) -> str:
        """Pfade lesbar machen: ~ statt /home/…, Proton-Prefix statt des halben Laufwerks C:."""
        s = str(p)
        marker = "/pfx/drive_c/users/steamuser/AppData/"
        if marker in s:
            s = "[Proton] …/AppData/" + s.split(marker, 1)[1]
        home = str(Path.home())
        return "~" + s[len(home):] if s.startswith(home + "/") else s

    def _update(self) -> None:
        try:
            self.items = reset.plan(self.groups())
        except Exception as e:  # noqa: BLE001
            self.items = []
            self.view.setPlainText(t("Fehler: {e}", e=e))
        heads = {"mods": t("Mods"), "scripts": t("Script-Mods & Loader"), "cache": t("Caches")}
        lines = []
        for g in reset.GROUPS:
            its = [i for i in self.items if i["group"] == g]
            if its:
                lines.append(f"── {heads[g]} ({len(its)}, {human_size(sum(i['bytes'] for i in its))})")
                lines += [f"   {i['what']}: {self._short(i['path'])}" for i in its]
                lines.append("")
        self.view.setPlainText("\n".join(lines) or t("Nichts gefunden. Hier ist schon alles sauber."))
        total = sum(i["bytes"] for i in self.items)
        self.summary.setText(t("{n} Einträge, zusammen {size}", n=len(self.items), size=human_size(total)))
        self.chk_backup.setEnabled(any(g in self.groups() for g in ("mods", "scripts")))
        self._update_ok()

    def _update_ok(self) -> None:
        typed = self.confirm.text().strip().casefold()
        self.btn_ok.setEnabled(bool(self.items) and typed == self.word.casefold())

    def want_backup(self) -> bool:
        return self.chk_backup.isEnabled() and self.chk_backup.isChecked()


class ProfileDialog(QDialog):
    """Neues Profil: Name, leer oder mit den Mods des aktiven Profils, gleich wechseln ja/nein."""

    def __init__(self, parent: QWidget, active_name: str) -> None:
        super().__init__(parent)
        self.setWindowTitle(t("Neues Profil"))
        self.setMinimumWidth(480)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        bd = Backdrop(False)
        outer.addWidget(bd)
        root = QVBoxLayout(bd)
        root.setContentsMargins(18, 16, 18, 16)
        box, bl = glass_box()
        bl.setSpacing(10)
        bl.addWidget(label(t("Neues Profil"), h2=True))
        bl.addWidget(label(t("Ein Profil merkt sich, welche Mods an sind. Installiert ist jede Mod nur einmal, "
                             "Updates gelten für alle Profile."), muted=True, wrap=True))
        self.name = QLineEdit()
        self.name.setPlaceholderText(t("Name, z. B. „Test“ oder „Nur Möbel“"))
        self.name.setMaxLength(prof.MAX_NAME)
        bl.addWidget(self.name)
        self.rb_empty = QRadioButton(t("Leer starten (alle Mods aus), gut zum Testen neuer Mods"))
        self.rb_copy = QRadioButton(t("Mods von „{name}“ übernehmen", name=active_name))
        self.rb_empty.setChecked(True)
        for rb in (self.rb_empty, self.rb_copy):
            rb.setCursor(Qt.PointingHandCursor)
            bl.addWidget(rb)
        self.chk_switch = QCheckBox(t("Gleich zu diesem Profil wechseln"))
        self.chk_switch.setChecked(True)
        bl.addWidget(self.chk_switch)
        r = QHBoxLayout()
        r.addStretch(1)
        r.addWidget(button(t("Abbrechen"), self.reject))
        self.btn_ok = button(t("Anlegen"), self.accept, accent=True)
        self.btn_ok.setDefault(True)
        r.addWidget(self.btn_ok)
        bl.addLayout(r)
        root.addWidget(box)
        self.name.textChanged.connect(lambda x: self.btn_ok.setEnabled(bool(x.strip())))
        self.btn_ok.setEnabled(False)


DESC_CSS = """
a { color: #a9bdff; text-decoration: none; }
h1, h2 { font-size: 15pt; font-weight: 700; margin: 10px 0 4px 0; }
h3, h4 { font-size: 12pt; font-weight: 650; margin: 8px 0 2px 0; }
blockquote { margin: 6px 14px; color: rgba(244,246,252,170); }
pre, code { font-family: monospace; background: rgba(255,255,255,20); }
td, th { padding: 3px 8px; }
"""
DESC_MAX_IMAGES = 40  # mehr lädt keiner freiwillig herunter


class DescBrowser(QTextBrowser):
    """Mod-Beschreibung. Bilder kommen über den Bild-Cache der Oberfläche (ImageJob), Links öffnen
    im echten Browser. QTextBrowser selbst lädt nichts aus dem Netz und führt nichts aus."""

    def __init__(self, app: "MainWindow") -> None:
        super().__init__()
        self.app = app
        self.images: list[str] = []
        self._html = ""
        self.setOpenLinks(False)
        self.anchorClicked.connect(self._open)
        self.document().setDefaultStyleSheet(DESC_CSS)
        self._rerender = QTimer(self, singleShot=True, interval=250, timeout=self._apply)
        self.viewport().setAutoFillBackground(False)

    def show_html(self, body: str, images: list[str] | None = None) -> None:
        self.images = list(images or [])[:DESC_MAX_IMAGES]
        self._html = body
        for url in self.images:
            self.app._want_image(url)
        self._apply(keep_scroll=False)

    def refresh_soon(self) -> None:
        self._rerender.start()

    def _apply(self, keep_scroll: bool = True) -> None:
        pos = self.verticalScrollBar().value() if keep_scroll else 0
        doc = QTextDocument(self)
        doc.setDefaultStyleSheet(DESC_CSS)
        doc.setDefaultFont(self.font())
        self.setDocument(doc)
        self.setHtml(self._html)
        self.verticalScrollBar().setValue(pos)

    def resizeEvent(self, e) -> None:  # noqa: N802
        super().resizeEvent(e)
        if self.images:
            self._rerender.start()  # Bilder an die neue Breite anpassen

    def loadResource(self, kind: int, url: QUrl):  # noqa: N802
        if kind == QTextDocument.ImageResource:
            key = url.toString()
            pix = self.app._net_images.get(key) if key in self.images else None
            if pix is None:
                return QImage()  # noch nicht da (oder zu viele/ungültig): Platz bleibt leer
            width = max(80, self.viewport().width() - 40)
            img = pix.toImage()
            return img.scaledToWidth(width, Qt.SmoothTransformation) if img.width() > width else img
        return None

    def _open(self, url: QUrl) -> None:
        link = dt.safe_link(url.toString())
        if link:
            pm.open_url(link)


DROP_EXT = (".zip", ".paralives", ".dll")


WINDOW_FILE = pm.STATE_DIR / "window.json"  # Fensterlage/-größe, eigene Datei: kein Wettlauf mit state.json


def load_window_geometry(win: QMainWindow) -> bool:
    """Letzte Fenstergröße/-lage wiederherstellen. Qt rückt das Fenster selbst zurück auf einen
    vorhandenen Bildschirm, falls der alte Monitor fehlt. Unter Wayland entscheidet der Compositor
    über die Position, dort klappt nur die Größe (und maximiert)."""
    try:
        data = json.loads(WINDOW_FILE.read_text())
        raw = base64.b64decode(data["geometry"])
    except FileNotFoundError:
        return False
    except Exception as e:  # noqa: BLE001
        _log.warning("Fensterlage unlesbar, nehme Standard: %s", e)
        return False
    if not win.restoreGeometry(QByteArray(raw)):
        _log.warning("Fensterlage passt nicht, nehme Standard")
        return False
    return True


def save_window_geometry(win: QMainWindow) -> None:
    """Fenstergröße/-lage merken (beim Schließen und beim Beenden über den Socket)."""
    try:
        data = {"geometry": base64.b64encode(bytes(win.saveGeometry())).decode("ascii"),
                "maximized": win.isMaximized()}
        WINDOW_FILE.parent.mkdir(parents=True, exist_ok=True)
        tmp = WINDOW_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(data))
        tmp.replace(WINDOW_FILE)
    except Exception as e:  # noqa: BLE001
        _log.warning("Fensterlage nicht gespeichert: %s", e)


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} – Paralives Mod Manager")
        self.resize(1180, 800)
        self.setMinimumSize(860, 600)
        self._geometry_saved = False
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
        # Warnungen der Mod-Prüfung: Job-Thread wartet, bis im Hauptthread geantwortet wurde.
        self.bridge.ask.connect(self._ask_suspicious, Qt.BlockingQueuedConnection)
        pm.confirm_suspicious = self._confirm_suspicious
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(2)
        self.preview_pool = QThreadPool(self)
        self.preview_pool.setMaxThreadCount(1)  # nacheinander, schont Nexus-Kontingent und state.json
        self._busy = False
        self._mods: dict[str, dict] = {}
        self._images: dict[str, QPixmap | None] = {}  # name -> Originalbild (None = keins)
        self._thumbs: dict[tuple, QPixmap] = {}
        self._asked: set[str] = set()
        # Mods-Tab: Ansicht, Auswählen-Modus, Ergebnis der Problem-Prüfung
        self._view = settings.get("mods_view", "list")
        self._select_mode = False
        self._sizes: dict[str, int] = {}
        self._problems: list[dict] = []
        self._issues: dict[str, str] = {}   # mod-name -> schlimmstes Level (error/warn)
        self._show_ignored = False           # Konflikte-Reiter: ignorierte trotzdem zeigen
        self._check_token = 0
        self._tile_w = TILE.width()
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
        self._d_item: dict | None = None      # Mod in der Detailansicht
        self._d_files: list[dict] = []
        self._d_token = 0
        # Downloads: Warteschlange + Verlauf dieser Sitzung (siehe „Downloads“-Tab)
        self.downloads: list[dict] = []
        self._dl_seq = 0
        self._active_dl: dict | None = None
        self._dl_alert = False
        self._build()
        self._state_mtime = self._mtime()
        self._watch = QTimer(self, interval=2000, timeout=self._watch_state)
        self._watch.start()
        self._ipc: QLocalServer | None = None
        self._start_ipc()
        # Drag & Drop: Dateien/Ordner irgendwo aufs Fenster ziehen = installieren. Läuft über einen
        # Filter auf der ganzen App, damit Suchfelder und Listen die Dateien nicht selbst schlucken.
        self._drop_hide = QTimer(self, singleShot=True, interval=150, timeout=self._hide_dropzone)
        QApplication.instance().installEventFilter(self)
        self.refresh()

    # ------------------------------------------------------------------ Aufbau
    def _build(self) -> None:
        self.backdrop = Backdrop(self.see_through)
        self.setCentralWidget(self.backdrop)
        root = QVBoxLayout(self.backdrop)
        root.setContentsMargins(22, 18, 22, 16)
        root.setSpacing(14)

        # Kopf: Name links, Tabs exakt mittig. Die rechte Spalte ist so breit wie die linke,
        # sonst schiebt der Name die Tab-Leiste aus der Mitte.
        head = QGridLayout()
        head.setContentsMargins(0, 0, 0, 0)
        logo = label(APP_NAME, h1=True)
        head.addWidget(logo, 0, 0, Qt.AlignLeft | Qt.AlignVCenter)
        tabs, tl = glass_box(QHBoxLayout, margins=(4, 4, 4, 4), radius=22, tint=14, shadow=False)
        tl.setSpacing(2)
        self.tab_btns: dict[str, QPushButton] = {}
        for key, text in (("mods", "Mods"), ("browse", "Stöbern"), ("downloads", "Downloads"),
                          ("loader", "Loader"), ("settings", "Einstellungen")):
            b = prop(QPushButton(t(text)), tab=True)
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, k=key: self.show_page(k))
            tl.addWidget(b)
            self.tab_btns[key] = b
        head.addWidget(tabs, 0, 1, Qt.AlignCenter)
        # Rechts: Profil-Umschalter. Wer zwischen Mod-Sets wechselt, soll das von jedem Tab aus sehen.
        pbox, pl = glass_box(QHBoxLayout, margins=(12, 4, 4, 4), radius=22, tint=14, shadow=False)
        pl.setSpacing(6)
        pl.addWidget(label(t("Profil"), muted=True))
        self.profile_combo = GlassCombo()
        self.profile_combo.setMinimumWidth(170)
        self.profile_combo.setSizeAdjustPolicy(QComboBox.AdjustToContents)
        self.profile_combo.setToolTip(t("Mod-Set wechseln. Workshop-Mods und BepInEx gelten für alle Profile."))
        self.profile_combo.activated.connect(self._profile_chosen)
        pl.addWidget(self.profile_combo)
        self.btn_profiles = prop(button("⋯", self._profile_menu), icon=True)
        self.btn_profiles.setToolTip(t("Profile verwalten"))
        pl.addWidget(self.btn_profiles)
        head.addWidget(pbox, 0, 2, Qt.AlignRight | Qt.AlignVCenter)
        self._profiles: list[dict] = []
        side = max(logo.sizeHint().width(), pbox.sizeHint().width())
        for col in (0, 2):
            head.setColumnStretch(col, 1)
            head.setColumnMinimumWidth(col, side)
        root.addLayout(head)

        self.stack = QStackedWidget()
        self.pages = {"mods": self._build_mods(), "browse": self._build_browse(),
                      "downloads": self._build_downloads(), "loader": self._build_loader(), "settings": self._build_settings()}
        for w in self.pages.values():
            self.stack.addWidget(w)
        root.addWidget(self.stack, 1)

        foot = QHBoxLayout()
        self.status = label(t("Bereit. Leider."), muted=True)
        foot.addWidget(self.status, 1)
        self.progress = QProgressBar()
        self.progress.setFixedWidth(200)
        self.progress.setTextVisible(False)
        self.progress.hide()
        foot.addWidget(self.progress)
        foot.addSpacing(12)
        foot.addWidget(label(f"Paralives Mod Manager · v{pm.__version__}", muted=True))
        root.addLayout(foot)
        head_, sub_ = t("Loslassen zum Installieren\nZips, .paralives-Dateien und Mod-Ordner").split("\n", 1)
        self.dropzone = QLabel(f"{html.escape(head_)}<br><span style='font-size:11pt; font-weight:400; "
                               f"color:rgba(244,246,252,190)'>{html.escape(sub_)}</span>", self.backdrop)
        self.dropzone.setTextFormat(Qt.RichText)
        self.dropzone.setObjectName("dropzone")
        self.dropzone.setAlignment(Qt.AlignCenter)
        self.dropzone.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.dropzone.hide()
        self.show_page("mods")

    def show_page(self, key: str) -> None:
        for k, b in self.tab_btns.items():
            b.setChecked(k == key)
        self.stack.setCurrentWidget(self.pages[key])
        if key == "downloads" and self._dl_alert:
            self._dl_alert = False
            self._update_dl_tab()
        if key == "browse" and not self._b_items and not self._b_loading:
            self.browse_search()  # beim ersten Öffnen gleich die beliebtesten zeigen

    def say(self, text: str) -> None:
        self.status.setText(text)

    # ------------------------------------------------------------------ Mods
    def _build_mods(self) -> QWidget:
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(14)

        # Werkzeugleiste: Titel + Zähler, Suche, Liste/Kacheln, Ordner, Auswählen, Backup, Updates, Neu laden
        bar, bl = glass_box(QHBoxLayout, margins=(16, 8, 10, 8), radius=22, tint=16, shadow=False)
        heads = QVBoxLayout()
        heads.setSpacing(0)
        heads.addWidget(label(t("Mods"), h2=True))
        self.m_count = label("", muted=True)
        heads.addWidget(self.m_count)
        bl.addLayout(heads)
        bl.addSpacing(12)
        self.m_query = QLineEdit()
        self.m_query.setPlaceholderText(t("Suchen …"))
        self.m_query.setClearButtonEnabled(True)
        self.m_query.textChanged.connect(lambda _: self._apply_filter())
        bl.addWidget(self.m_query, 1)
        seg, sl = glass_box(QHBoxLayout, margins=(3, 3, 3, 3), radius=18, tint=10, shadow=False)
        sl.setSpacing(2)
        self.view_btns: dict[str, QPushButton] = {}
        for key, sym, tip in (("list", "☰", "Liste"), ("tiles", "▦", "Kacheln")):
            b = prop(QPushButton(sym), tab=True, icon=True)
            b.setCheckable(True)
            b.setToolTip(t(tip))
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, k=key: self.set_view(k))
            sl.addWidget(b)
            self.view_btns[key] = b
        bl.addWidget(seg)
        self.btn_folder = button("", self.open_mods_dir)
        self.btn_folder.setIcon(folder_icon())
        self.btn_folder.setIconSize(QSize(18, 18))
        prop(self.btn_folder, icon=True)
        self.btn_folder.setToolTip(t("Mods-Ordner öffnen"))
        self.btn_select = button(t("Auswählen"), lambda: self.set_select_mode(self.btn_select.isChecked()))
        self.btn_select.setCheckable(True)
        self.btn_select.setToolTip(t("Mehrere Mods anhaken, dann unten aktivieren, deaktivieren oder löschen"))
        self.btn_backup = button(t("Backup"), self._backup_menu)
        self.btn_updates = button(t("Updates prüfen"), self.check_updates)
        self.btn_reload = button("↻", self.rescan)
        self.btn_reload.setToolTip(t("Neu einlesen und prüfen"))
        # Früher allein oben rechts im Kopf, jetzt da, wo die anderen Mod-Aktionen auch wohnen.
        self.btn_install = button(t("＋  Mod installieren"), self.install_mod, accent=True)
        self.btn_install.setToolTip(t("Zip, .paralives oder .dll von der Platte installieren (Strg+O)"))
        for b in (self.btn_folder, self.btn_select, self.btn_backup, self.btn_updates, self.btn_reload,
                  self.btn_install):
            bl.addWidget(b)
        outer.addWidget(bar)

        row = QHBoxLayout()
        row.setSpacing(16)
        left, ll = glass_box(margins=(10, 10, 10, 10))
        subrow = QHBoxLayout()
        subrow.setContentsMargins(2, 0, 2, 2)
        seg2, s2 = glass_box(QHBoxLayout, margins=(3, 3, 3, 3), radius=18, tint=10, shadow=False)
        s2.setSpacing(2)
        self.sub_btns: dict[str, QPushButton] = {}
        for key, text in (("all", "Alle Mods"), ("problems", "Konflikte")):
            b = prop(QPushButton(t(text)), tab=True)
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, k=key: self.show_sub(k))
            s2.addWidget(b)
            self.sub_btns[key] = b
        subrow.addWidget(seg2)
        subrow.addStretch(1)
        ll.addLayout(subrow)

        self.m_stack = QStackedWidget()
        listpage = QWidget()
        lp = QVBoxLayout(listpage)
        lp.setContentsMargins(0, 0, 0, 0)
        self.list = QListWidget()
        self.row_delegate, self.tile_delegate = ModDelegate(self), TileDelegate(self)
        self.list.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.list.setItemDelegate(self.row_delegate)
        self.list.setMouseTracking(True)
        self.list.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.list.verticalScrollBar().setSingleStep(24)
        self.list.viewport().setAutoFillBackground(False)
        self.list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self._context_menu)
        self.list.itemSelectionChanged.connect(self._selection_changed)
        self.list.itemDoubleClicked.connect(lambda _: self.toggle_selected())
        for key, fn in ((Qt.Key_F2, self.rename_selected), (Qt.Key_Delete, self.remove_selected),
                        (Qt.Key_Escape, lambda: self.set_select_mode(False))):
            QShortcut(QKeySequence(key), self.list, fn, context=Qt.WidgetShortcut)
        QShortcut(QKeySequence.Find, self, lambda: (self.show_page("mods"), self.m_query.setFocus()))
        QShortcut(QKeySequence.Open, self, self.install_mod)
        self.list.installEventFilter(_OnResize(self.list, self._fit_tiles))
        lp.addWidget(self.list, 1)
        self.empty_hint = label("", muted=True, wrap=True)
        self.empty_hint.setAlignment(Qt.AlignCenter)
        lp.addWidget(self.empty_hint, 1)
        self.m_stack.addWidget(listpage)
        self.m_stack.addWidget(self._build_problems())
        ll.addWidget(self.m_stack, 1)

        # Aktionsleiste unten: wirkt auf alles Markierte (eine oder viele Mods)
        self.selbar = QFrame()
        self.selbar.setObjectName("selbar")
        sb = QHBoxLayout(self.selbar)
        sb.setContentsMargins(14, 7, 8, 7)
        sb.setSpacing(8)
        self.cb_all = QCheckBox(t("Alle"))
        self.cb_all.setCursor(Qt.PointingHandCursor)
        self.cb_all.clicked.connect(self._select_all)
        sb.addWidget(self.cb_all)
        self.sel_label = label("", muted=True)
        sb.addWidget(self.sel_label, 1)
        self.btn_get_update = button(t("Update holen"), lambda: self.get_updates(), accent=True)
        self.btn_enable = button(t("Aktivieren"), lambda: self.set_selected_enabled(True))
        self.btn_disable = button(t("Deaktivieren"), lambda: self.set_selected_enabled(False))
        self.btn_remove = prop(button(t("Löschen"), self.remove_selected), danger=True)
        for b in (self.btn_get_update, self.btn_enable, self.btn_disable, self.btn_remove):
            sb.addWidget(b)
        ll.addWidget(self.selbar)
        row.addWidget(left, 1)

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
        self.d_issues = label("", wrap=True)
        self.d_hint = label("", muted=True, wrap=True)
        for w in (self.d_title, self.d_meta, self.d_source, self.d_issues, self.d_hint):
            w.setWordWrap(True)
            w.setTextInteractionFlags(Qt.TextSelectableByMouse)
            dl.addWidget(w)
        dl.addStretch(1)
        self.d_actions = QWidget()
        ga = QVBoxLayout(self.d_actions)
        ga.setContentsMargins(0, 0, 0, 0)
        ga.setSpacing(8)
        self.btn_rename = button(t("Umbenennen …"), self.rename_selected)
        self.btn_web = button(t("Seite öffnen"), self.open_selected_page)
        self.btn_open_dir = button(t("Ordner öffnen"), self.open_selected_dir)
        self.btn_reveal = button(t("Im Ordner anzeigen"), self.reveal_selected)
        for pair in ((self.btn_rename, self.btn_web), (self.btn_open_dir, self.btn_reveal)):
            r = QHBoxLayout()
            r.setSpacing(8)
            for b in pair:
                b.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)  # nie schmaler als der Text
                r.addWidget(b, 1)
            ga.addLayout(r)
        dl.addWidget(self.d_actions)
        row.addWidget(self.detail)
        outer.addLayout(row, 1)

        self._check_timer = QTimer(self, singleShot=True, interval=400, timeout=self.run_check)
        self.set_view(self._view, save=False)
        self.show_sub("all")
        self.set_select_mode(False)
        return page

    def _build_problems(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(4, 6, 0, 0)
        v.setSpacing(10)
        head = QHBoxLayout()
        self.p_head = label("", h2=True)
        head.addWidget(self.p_head, 1)
        self.cb_ignored = QCheckBox(t("Ignorierte anzeigen"))
        self.cb_ignored.setCursor(Qt.PointingHandCursor)
        self.cb_ignored.setToolTip(t("Ausgeblendete Probleme wieder in der Liste zeigen, um das Ignorieren aufzuheben."))
        self.cb_ignored.toggled.connect(self._toggle_show_ignored)
        head.addWidget(self.cb_ignored)
        head.addSpacing(6)
        head.addWidget(button(t("Neu prüfen"), self.run_check))
        v.addLayout(head)
        self.p_area, self.p_lay = self._scroll_page()
        self.p_lay.setSpacing(10)
        v.addWidget(self.p_area, 1)
        return w

    def show_sub(self, key: str) -> None:
        for k, b in self.sub_btns.items():
            b.setChecked(k == key)
        self.m_stack.setCurrentIndex(0 if key == "all" else 1)
        self.selbar.setVisible(key == "all")
        if key == "problems":
            self._render_problems()

    def set_view(self, key: str, save: bool = True) -> None:
        """Liste oder Kacheln. Merkt sich die Wahl in den Einstellungen."""
        self._view = key if key in ("list", "tiles") else "list"
        for k, b in self.view_btns.items():
            b.setChecked(k == self._view)
        lw = self.list
        if self._view == "tiles":
            lw.setViewMode(QListWidget.IconMode)
            lw.setResizeMode(QListWidget.Adjust)
            lw.setMovement(QListWidget.Static)
            lw.setUniformItemSizes(False)  # Breite ändert sich mit dem Fenster
            lw.setItemDelegate(self.tile_delegate)
            self._tile_w = 0
            self._fit_tiles()
        else:
            lw.setViewMode(QListWidget.ListMode)
            lw.setGridSize(QSize())
            lw.setUniformItemSizes(False)
            lw.setItemDelegate(self.row_delegate)
        lw.setDragEnabled(False)
        lw.setSpacing(0)
        lw.doItemsLayout()
        if save:
            st = pm.load_state()
            st["settings"]["mods_view"] = self._view
            pm.save_state(st)
            self._state_mtime = self._mtime()

    def _fit_tiles(self) -> None:
        """So viele Kacheln pro Zeile wie passen, und die dann so breit, dass rechts nichts frei bleibt."""
        if self._view != "tiles":
            return
        avail = self.list.width() - 16  # Platz für die Scrollleiste immer abziehen, sonst schaukelt es
        cols = max(1, avail // TILE.width())
        w = max(TILE.width(), avail // cols)
        if w != self._tile_w:
            self._tile_w = w
            self.list.setGridSize(QSize(w, TILE.height() + 4))
            self.list.doItemsLayout()

    def set_select_mode(self, on: bool) -> None:
        """„Auswählen“: Klick hakt an/ab statt die Auswahl zu ersetzen, Häkchen sichtbar, „Alle“ da."""
        self._select_mode = bool(on)
        self.btn_select.setChecked(self._select_mode)
        self.list.setSelectionMode(QAbstractItemView.MultiSelection if on else QAbstractItemView.ExtendedSelection)
        if not on and len(self.list.selectedItems()) > 1:
            self.list.clearSelection()
        self.cb_all.setVisible(self._select_mode)
        self.list.viewport().update()
        self._update_buttons()

    def _visible_items(self) -> list[QListWidgetItem]:
        return [self.list.item(i) for i in range(self.list.count()) if not self.list.item(i).isHidden()]

    def _select_all(self, checked: bool) -> None:
        self.list.blockSignals(True)
        for it in self._visible_items():
            it.setSelected(checked)
        self.list.blockSignals(False)
        self._selection_changed()

    @staticmethod
    def _haystack(m: dict) -> str:
        bits = [pm.shown_name(m), m["name"], m.get("title") or "", m.get("label") or "",
                (m.get("nexus") or {}).get("title") or "", (m.get("curseforge") or {}).get("title") or "",
                (m.get("curseforge") or {}).get("authors") or "", t(KIND_LABEL.get(m["kind"], m["kind"])),
                str(m.get("workshop_id") or "")]
        return " ".join(bits).lower()

    def _apply_filter(self) -> None:
        words = self.m_query.text().lower().split()
        shown = 0
        self.list.blockSignals(True)
        for i in range(self.list.count()):
            it = self.list.item(i)
            hay = self._haystack(it.data(Qt.UserRole))
            hide = not all(w in hay for w in words)
            it.setHidden(hide)
            if hide:
                it.setSelected(False)
            shown += not hide
        self.list.blockSignals(False)
        total = len(self._mods)
        if not total:
            self.empty_hint.setText(t("Noch keine Mods. Oben in der Leiste auf „＋ Mod installieren“.\n"
                                      "Zip, Ordner, .paralives oder .dll gehen. Oder einfach aufs Fenster ziehen."))
        else:
            self.empty_hint.setText(t("Nichts gefunden für „{q}“. Tippfehler oder einfach nicht da.",
                                      q=self.m_query.text().strip()))
        self.list.setVisible(shown > 0)
        self.empty_hint.setVisible(shown == 0)
        on = sum(1 for m in self._mods.values() if m["enabled"])
        text = t("{n} installiert · {on} aktiv", n=total, on=on)
        if words:
            text += " · " + t("{n} angezeigt", n=shown)
        self.m_count.setText(text)
        self._selection_changed()

    def source_badge(self, m: dict) -> tuple[str, QColor]:
        if m["workshop"]:
            return "Workshop", QColor(170, 200, 255)
        if m["nexus"]:
            if m["nexus"].get("latest"):
                return "Update: " + (m["nexus"]["latest"].get("version") or t("neu")), WARN
            return (t("Nexus · aktuell") if m["nexus"].get("checked_at") else "Nexus"), OK
        if m.get("curseforge"):
            if m["curseforge"].get("latest"):
                return "Update: " + (m["curseforge"]["latest"].get("version") or t("neu")), WARN
            return (t("CurseForge · aktuell") if m["curseforge"].get("checked_at") else "CurseForge"), \
                QColor(241, 100, 54)
        if m["update_url"]:
            return "Link", QColor(200, 200, 220)
        return t("lokal"), QColor(200, 200, 220)

    def refresh(self) -> None:
        try:
            mods = pm.list_mods()
        except Exception as e:  # noqa: BLE001
            mods = []
            self.say(t("Konnte Mods nicht lesen: {e}", e=e))
        keep = {i.data(Qt.UserRole)["name"] for i in self.list.selectedItems()}
        scroll = self.list.verticalScrollBar().value()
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
        self._apply_filter()
        QTimer.singleShot(0, lambda: self.list.verticalScrollBar().setValue(scroll))
        self._refresh_profiles(mods)
        self._refresh_loaders()
        self._load_previews()
        self._check_timer.start()

    def rescan(self) -> None:
        self._asked.clear()  # Vorschaubilder auch neu suchen
        self.refresh()
        self.run_check()
        self.say(t("Neu eingelesen."))

    # ------------------------------------------------------------------ Konflikte & Probleme
    def run_check(self) -> None:
        self._check_timer.stop()
        self._check_token += 1
        tok, mods = self._check_token, list(self._mods.values())
        self.p_head.setText(t("Prüfe …"))
        self.pool.start(BgJob(lambda: chk.check(mods), self.bridge,
                              lambda res, err, tok=tok: self._on_check(tok, res, err)))

    def _on_check(self, tok: int, res, err) -> None:
        if tok != self._check_token:
            return  # inzwischen neu gestartet
        if err is not None:
            self._problems = [{"level": "warn", "kind": "internal", "title": t("Prüfung fehlgeschlagen"),
                               "detail": f"{type(err).__name__}: {err}", "mods": []}]
        else:
            self._problems = res["problems"]
            self._sizes = res["sizes"]
        self._apply_problems()

    def _apply_problems(self) -> None:
        """Zähler, „!“-Markierungen und Liste aus self._problems neu aufbauen (ignorierte zählen nicht)."""
        rank = {"error": 0, "warn": 1, "info": 2}
        self._issues = {}
        for pr in self._problems:
            if pr["level"] == "info" or pr.get("ignored"):
                continue
            for n in pr["mods"]:
                if rank[pr["level"]] < rank.get(self._issues.get(n, "info"), 9):
                    self._issues[n] = pr["level"]
        serious = sum(1 for pr in self._problems if pr["level"] != "info" and not pr.get("ignored"))
        self.sub_btns["problems"].setText(t("Konflikte") + (f"  {serious}" if serious else ""))
        self.sub_btns["problems"].setProperty("alert", bool(serious))
        self.sub_btns["problems"].style().polish(self.sub_btns["problems"])
        self.list.viewport().update()
        self._render_problems()
        sel = self._selected()
        if len(sel) == 1:
            self._show_detail(sel[0])

    def _render_problems(self) -> None:
        lay = self.p_lay
        while lay.count():
            it = lay.takeAt(0)
            w = it.widget()
            if w is not None:
                w.setParent(None)  # sofort weg, nicht erst beim nächsten Event-Loop-Durchlauf
                w.deleteLater()
        active = [pr for pr in self._problems if not pr.get("ignored")]
        n_ign = len(self._problems) - len(active)
        probs = self._problems if self._show_ignored else active
        serious = sum(1 for pr in active if pr["level"] != "info")
        if not active:
            head = t("Keine Probleme gefunden")
        else:
            head = t("{n} Problem(e), {i} Hinweis(e)", n=serious, i=len(active) - serious)
        if n_ign:
            head += "  ·  " + t("{n} ignoriert", n=n_ign)
        self.p_head.setText(head)
        self.cb_ignored.setVisible(bool(n_ign) or self._show_ignored)
        if not active and not n_ign:
            lay.addWidget(label(t("Alles, was paramod prüfen kann, sieht gut aus. Was nicht heißt, dass das Spiel "
                                  "das genauso sieht."), muted=True, wrap=True))
        elif not active and not self._show_ignored:
            lay.addWidget(label(t("Nichts mehr offen. Den Rest hast du ignoriert, und ich tu jetzt so, als "
                                  "wäre das eine gute Idee gewesen."), muted=True, wrap=True))
        for pr in probs:
            lay.addWidget(self._problem_card(pr))
        lay.addSpacing(6)
        lay.addWidget(label(t("Was paramod nicht erkennen kann"), h2=True))
        lay.addWidget(label("\n".join("• " + t(b) for b in chk.BLIND_SPOTS), muted=True, wrap=True))
        lay.addStretch(1)

    def _problem_card(self, pr: dict) -> QWidget:
        card = prop(QFrame(), level=pr["level"], ignored=bool(pr.get("ignored")))
        card.setObjectName("problem")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(14, 10, 12, 12)
        cl.setSpacing(4)
        top = QHBoxLayout()
        tag_text = {"error": "Kritisch", "warn": "Warnung", "info": "Hinweis"}[pr["level"]]
        if pr.get("ignored"):
            tag = label(t("Ignoriert"), muted=True)
            tag.setStyleSheet("font-weight: 700;")
        else:
            tag = label(t(tag_text))
            c = LEVEL_COLOR[pr["level"]]
            tag.setStyleSheet(f"color: rgb({c.red()},{c.green()},{c.blue()}); font-weight: 700;")
        top.addWidget(tag)
        top.addWidget(label(pr["title"], h3=True), 1)
        mods = [n for n in pr["mods"] if n in self._mods]
        if pr["kind"] == "bepinex":
            top.addWidget(button(t("Zum Loader-Tab"), lambda: self.show_page("loader")))
        if pr["kind"] == "update" and mods:
            top.addWidget(button(t("Update holen"), lambda _=False, ms=mods: self.get_updates(
                [self._mods[n] for n in ms if n in self._mods])))
        if pr["kind"] == "log":
            top.addWidget(button(t("Log öffnen"), self._open_bepinex_log))
        if mods:
            top.addWidget(button(t("Zeigen"), lambda _=False, ms=mods: self.show_mods(ms)))
        if pr.get("key"):
            if pr.get("ignored"):
                b = button(t("Nicht mehr ignorieren"), lambda _=False, p=pr: self._set_ignored(p, False))
            else:
                b = button(t("Ignorieren"), lambda _=False, p=pr: self._set_ignored(p, True))
                b.setToolTip(t("Aus der Liste nehmen. Ändert sich das Problem (andere Datei, Mod-Update …), "
                               "taucht es wieder auf."))
            top.addWidget(b)
        cl.addLayout(top)
        d = label(pr["detail"], wrap=True)
        d.setTextInteractionFlags(Qt.TextSelectableByMouse)
        cl.addWidget(d)
        return card

    def _set_ignored(self, pr: dict, on: bool) -> None:
        try:
            chk.ignore(pr) if on else chk.unignore(pr["key"])
        except OSError as e:
            self.say(t("Konnte nicht speichern: {e}", e=e))
            return
        pr["ignored"] = on
        self.say(t("Ignoriert: {x}", x=pr["title"]) if on else t("Wieder sichtbar: {x}", x=pr["title"]))
        self._apply_problems()

    def _toggle_show_ignored(self, on: bool) -> None:
        self._show_ignored = on
        self._render_problems()

    def show_mods(self, names: list[str]) -> None:
        """Aus dem Konflikte-Reiter: betroffene Mods in „Alle Mods“ markieren."""
        self.show_sub("all")
        if self.m_query.text():
            self.m_query.clear()
        if len(names) > 1 and not self._select_mode:
            self.set_select_mode(True)
        self.list.blockSignals(True)
        self.list.clearSelection()
        first = None
        for i in range(self.list.count()):
            it = self.list.item(i)
            if it.data(Qt.UserRole)["name"] in names:
                it.setSelected(True)
                first = first or it
        self.list.blockSignals(False)
        if first:
            self.list.scrollToItem(first, QAbstractItemView.PositionAtCenter)
        self._selection_changed()

    def _open_bepinex_log(self) -> None:
        gd = pm.find_game_dir()
        log = gd / "BepInEx" / "LogOutput.log" if gd else None
        if log and log.is_file():
            pm.open_url(str(log))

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
        self.d_actions.setVisible(bool(m))
        self.d_issues.setText("")
        if not m:
            self.big.setPixmap(placeholder(APP_NAME, self.big.size(), 16))
            self.d_title.setText(t("{n} Mods markiert", n=count) if count else t("Nichts ausgewählt"))
            self.d_meta.setText(t("Mod anklicken für Details und Vorschaubild.") if not count else "")
            self.d_source.setText("")
            self.d_hint.setText("")
            return
        self.big.setPixmap(self.thumb(m, self.big.size(), 16))
        self.d_title.setText(pm.shown_name(m) if (m.get("label") or not m["workshop"])
                             else (m["title"] or t("Workshop-Item")))
        bits = [t(KIND_LABEL.get(m["kind"], m["kind"])), t("an") if m["enabled"] else t("aus")]
        if m["version"]:
            bits.insert(1, f"Version {m['version']}")
        if m["name"] in self._sizes:
            bits.append(human_size(self._sizes[m["name"]]))
        meta = " · ".join(bits)
        if m.get("label"):
            meta += "\n" + (t("Workshop-Titel: {x}", x=m["title"] or m["workshop_id"]) if m["workshop"]
                            else t("Ordner/Datei: {x}", x=m["name"]))
        self.d_meta.setText(meta)
        if m["workshop"]:
            src = t("Steam Workshop, ID {id}. Steam hält sie aktuell.", id=m["workshop_id"])
        elif m["nexus"]:
            nxm = m["nexus"]
            src = f"Nexus: {nxm.get('title') or 'Mod ' + str(nxm.get('mod_id'))}"
            if nxm.get("latest"):
                src += "\n" + t("Update verfügbar: {v}", v=nxm["latest"].get("version") or nxm["latest"].get("name"))
        elif m.get("curseforge"):
            c = m["curseforge"]
            src = f"CurseForge: {c.get('title') or 'Mod ' + str(c.get('mod_id'))}"
            src += "\n" + t("von {who}", who=c.get("authors") or t("? (Updates prüfen holt den Autor nach)"))
            if c.get("url"):
                src += f"\n{c['url']}"
            if c.get("latest"):
                src += "\n" + t("Update verfügbar: {v}", v=c["latest"].get("version"))
        else:
            src = m["update_url"] or t("Lokal installiert, keine Quelle verknüpft.")
        self.d_source.setText(src)
        issues = [pr for pr in self._problems
                  if m["name"] in pr["mods"] and pr["kind"] != "update" and not pr.get("ignored")]
        if issues:
            worst = min(issues, key=lambda pr: ("error", "warn", "info").index(pr["level"]))["level"]
            c = LEVEL_COLOR[worst]
            self.d_issues.setStyleSheet(f"color: rgb({c.red()},{c.green()},{c.blue()});")
            self.d_issues.setText("⚠ " + ", ".join(pr["title"] for pr in issues) + "  " + t("(siehe Konflikte)"))
        state = self._images.get(m["name"], "?")
        if state == "?":
            hint = t("Suche Vorschaubild …")
        elif state is None:
            hint = (t("Kein Vorschaubild gefunden. Leg ein preview.png in den Mod-Ordner oder verknüpfe "
                      "die Mod mit Nexus.") if not (m["nexus"] or m["workshop"])
                    else t("Kein Vorschaubild gefunden. Leg ein preview.png in den Mod-Ordner."))
            if m["nexus"] and not nx.get_key():
                hint += " " + t("(Für Nexus-Bilder braucht es den API-Key.)")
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
        vis = self._visible_items()
        self.cb_all.blockSignals(True)
        self.cb_all.setChecked(bool(vis) and len(sel) == len(vis))
        self.cb_all.blockSignals(False)
        self._update_buttons()

    def _path_of(self, m: dict) -> Path | None:
        try:
            return pm.locate(m)
        except Exception:  # noqa: BLE001
            return None

    def _update_buttons(self) -> None:
        if not hasattr(self, "btn_enable"):
            return
        sel = self._selected()
        own = [m for m in sel if not m["workshop"]]
        ws = [m for m in sel if m["workshop"]]
        idle = not self._busy
        self.profile_combo.setEnabled(idle)
        self.btn_profiles.setEnabled(idle)
        self.btn_enable.setEnabled(idle and (any(not m["enabled"] for m in own) or bool(ws)))
        self.btn_disable.setEnabled(idle and (any(m["enabled"] for m in own) or bool(ws)))
        self.btn_remove.setText(t("Abo kündigen…") if ws and not own else t("Löschen"))
        self.btn_remove.setEnabled(bool(sel) and idle)
        if sel:
            self.sel_label.setText(t("{n} ausgewählt", n=len(sel)))
        else:
            self.sel_label.setText(t("Nichts ausgewählt") if self._select_mode
                                   else t("Doppelklick oder Schalter = an/aus · „Auswählen“ für mehrere"))
        one = sel[0] if len(sel) == 1 else None
        p = self._path_of(one) if one else None
        self.btn_rename.setEnabled(bool(one))
        self.btn_web.setEnabled(bool(one) and bool(one["workshop"] or one["nexus"] or one["update_url"]
                                                     or (one.get("curseforge") or {}).get("url")))
        self.btn_open_dir.setEnabled(bool(p and p.is_dir()))
        self.btn_reveal.setEnabled(bool(p and p.exists()))
        has_upd = any((m["nexus"] or {}).get("latest") or (m.get("curseforge") or {}).get("latest")
                      for m in self._mods.values())
        self.btn_get_update.setVisible(has_upd)
        self.btn_get_update.setEnabled(has_upd)  # Downloads landen in der Warteschlange
        self.btn_updates.setEnabled(idle)
        self.btn_backup.setEnabled(idle)
        if hasattr(self, "btn_reset"):
            self.btn_reset.setEnabled(idle)
        if hasattr(self, "b_install"):
            self.b_install.setEnabled(self._browse_item() is not None)

    def ask(self, title: str, text: str, warn: bool = False) -> bool:
        icon = QMessageBox.Warning if warn else QMessageBox.Question
        box = QMessageBox(icon, title, text, QMessageBox.Yes | QMessageBox.No, self)
        return box.exec() == QMessageBox.Yes

    def _confirm_suspicious(self, err) -> bool:
        """Von pm.install_mod aufgerufen, meist aus einem Job-Thread."""
        req = {"err": err, "answer": False}
        if QThread.currentThread() == self.thread():
            self._ask_suspicious(req)
        else:
            self.bridge.ask.emit(req)  # blockiert, bis der Dialog zu ist
        return req["answer"]

    def _ask_suspicious(self, req: dict) -> None:
        err = req["err"]
        box = QMessageBox(QMessageBox.Warning, t("Auffällige Dateien"),
                          t("„{name}“ enthält Dateien, die in einer Paralives-Mod ungewöhnlich sind:",
                            name=err.source.name) + "\n\n" + scan.summary(err.findings), parent=self)
        box.setInformativeText(scan.disclaimer() + "\n\n"
                               + t("Nur installieren, wenn du der Quelle wirklich vertraust."))
        go = box.addButton(t("Trotzdem installieren"), QMessageBox.AcceptRole)
        stop = box.addButton(t("Nicht installieren"), QMessageBox.RejectRole)
        box.setDefaultButton(stop)
        box.setEscapeButton(stop)
        box.exec()
        req["answer"] = box.clickedButton() is go

    def install_mod(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, t("Mod auswählen"), str(Path.home() / "Downloads"),
                                              t("Mods (*.zip *.paralives *.dll);;Alle Dateien (*)"))
        if path:
            self.install_paths([path])

    def install_paths(self, paths: list[str]) -> None:
        """Dateien/Ordner in die Warteschlange, genau wie „Mod installieren“ (auch für Drag & Drop)."""
        for path in paths:
            p = Path(path)
            what = t("Ordner") if p.is_dir() else t("Datei")
            self.enqueue(p.name, what, lambda path=path: self._install_and_identify(path),
                         done=lambda name: t("Installiert: {name}", name=name),
                         on_error=lambda e, path=path: self._maybe_force(path, e), local=True)

    # Drag & Drop
    @staticmethod
    def _dropped_paths(mime) -> list[str]:
        if not mime or not mime.hasUrls():
            return []
        return [u.toLocalFile() for u in mime.urls() if u.isLocalFile() and u.toLocalFile()]

    def _droppable(self, path: str) -> bool:
        p = Path(path)
        return p.is_dir() or p.suffix.lower() in DROP_EXT

    def eventFilter(self, obj, e) -> bool:  # noqa: N802
        kind = e.type()
        if kind not in (QEvent.DragEnter, QEvent.DragMove, QEvent.DragLeave, QEvent.Drop):
            return False
        if not isinstance(obj, QWidget) or obj.window() is not self:
            return False
        if kind == QEvent.DragLeave:
            self._drop_hide.start()  # beim Wechsel zwischen Kind-Widgets nicht flackern
            return False
        paths = self._dropped_paths(e.mimeData())
        if not paths:
            return False
        if kind in (QEvent.DragEnter, QEvent.DragMove):
            e.acceptProposedAction()
            self._drop_hide.stop()
            if not self.dropzone.isVisible():
                self.dropzone.setGeometry(self.backdrop.rect().adjusted(14, 14, -14, -14))
                self.dropzone.raise_()
                self.dropzone.show()
            return True
        e.acceptProposedAction()
        self._hide_dropzone()
        self._drop(paths)
        return True

    def _hide_dropzone(self) -> None:
        self.dropzone.hide()

    def _drop(self, paths: list[str]) -> None:
        ok = [p for p in paths if self._droppable(p)]
        bad = [Path(p).name for p in paths if p not in ok]
        if ok:
            self.install_paths(ok)
        if bad:
            msg = t("Kann ich nicht installieren: {names}. Nur Zips, .paralives, .dll und Ordner. "
                    "Rar und 7z bitte vorher auspacken.", names=", ".join(bad))
            for name in bad:  # steht dann auch unter „Downloads“, falls die Meldung untergeht
                e = self.enqueue(name, t("Datei"), None, local=True)
                e.update(state="error", msg=t("Nicht installierbar"), finished=time.time())
            self._refresh_downloads()
            if ok:
                self.say(msg)
            else:
                QMessageBox.information(self, t("Nicht installierbar"), msg)

    def _install_and_identify(self, path: str, force: bool = False) -> str:
        name = pm.install_mod(path, force=force, progress=self._progress)
        if nx.get_key():
            try:  # Zip von Nexus? Dann gleich verknüpfen, damit Updates (und Bilder) gefunden werden.
                hit = nx.identify(name)
                if hit:
                    return t("{name} (bei Nexus erkannt: {hit})", name=name, hit=hit["mod"].get("name"))
            except pm.ParamodError:
                pass
        return name

    def _maybe_force(self, path: str, err: Exception) -> bool:
        if isinstance(err, pm.AlreadyExists) and self.ask(t("Schon da"), f"{err}\n\n" + t("Überschreiben?")):
            self.enqueue(Path(path).name, t("Datei"), lambda: self._install_and_identify(path, force=True),
                         done=lambda name: t("Aktualisiert: {name}", name=name), local=True)
            return True
        return False

    WORKSHOP_TOGGLE = ("Workshop-Mods schaltest du im Spiel um: Hauptmenü → Mods → Schalter neben der Mod.\n\n"
                       "paramod kann das (noch) nicht selbst: Wo das Spiel speichert, welche Mods aus sind, "
                       "ist nicht dokumentiert, und Ordner verschieben bringt nichts, weil Steam abonnierte "
                       "Mods einfach wieder herunterlädt.")

    def _set_enabled(self, mods: list[dict], enabled: bool | None) -> None:
        """enabled=None: jede Mod umdrehen. Workshop-Mods kriegen einen Hinweis statt eines Fehlers."""
        if self._busy:
            self.say(t("Moment, ich installiere gerade. Danach."))
            return
        ws = [m for m in mods if m["workshop"]]
        own = [m for m in mods if not m["workshop"]]
        if ws:
            QMessageBox.information(self, t("Workshop-Mods an/aus"), t(self.WORKSHOP_TOGGLE) + (
                "\n\n" + t("Nicht-Workshop-Mods in der Auswahl schalte ich trotzdem um.") if own else ""))
        todo = [(m, not m["enabled"] if enabled is None else enabled) for m in own]
        todo = [(m, want) for m, want in todo if m["enabled"] != want]
        if not todo:
            return
        errors = []
        for m, want in todo:
            try:
                pm.set_enabled(m["name"], want, kind=m["kind"])
            except (pm.ParamodError, OSError) as e:
                errors.append(f"{pm.shown_name(m)}: {e}")
        self.refresh()
        if errors:
            self.say("; ".join(errors))
        elif enabled is None:
            self.say(t("{n} Mod(s) umgeschaltet.", n=len(todo)))
        else:
            self.say(t("{n} Mod(s) aktiviert.", n=len(todo)) if enabled
                     else t("{n} Mod(s) deaktiviert.", n=len(todo)))

    def switch_mod(self, name: str) -> None:
        if name in self._mods:
            self._set_enabled([self._mods[name]], None)

    def toggle_selected(self) -> None:
        self._set_enabled(self._selected(), None)

    def set_selected_enabled(self, enabled: bool) -> None:
        self._set_enabled(self._selected(), enabled)

    def remove_selected(self) -> None:
        if self._busy:
            return
        ws = [m for m in self._selected() if m["workshop"]]
        if ws:
            self.unsubscribe(ws)
        sel = [m for m in self._selected() if not m["workshop"]]
        if not sel:
            return
        names = "\n".join(f"• {pm.shown_name(m)}" for m in sel[:12])
        if len(sel) > 12:
            names += "\n" + t("… und {n} weitere", n=len(sel) - 12)
        if len(self._profiles) > 1:
            names += "\n\n" + t("Gilt für alle Profile. Nur aus diesem Profil raus = Deaktivieren.")
        if not self.ask(t("Wirklich löschen?"), t("Diese Mods werden gelöscht, nicht nur deaktiviert:") + f"\n\n{names}",
                        warn=True):
            return
        errors = []
        for m in sel:
            try:
                pm.remove_mod(m["name"], kind=m["kind"])
            except (pm.ParamodError, OSError) as e:
                errors.append(f"{m['name']}: {e}")
        self.refresh()
        self.say("; ".join(errors) if errors else t("{n} Mod(s) entfernt. Weg ist weg.", n=len(sel)))

    def rename_selected(self) -> None:
        sel = self._selected()
        if len(sel) != 1:
            return
        m = sel[0]
        text, ok = QInputDialog.getText(
            self, t("Umbenennen"),
            t("Neuer Anzeigename für „{name}“.\nOrdner, Datei und Nexus-/CurseForge-Verknüpfung bleiben, "
              "Updates funktionieren weiter. Leer lassen = Originalname.", name=m["name"]),
            QLineEdit.Normal, m.get("label") or pm.shown_name(m))
        if not ok:
            return
        new = pm.set_label(m["name"], text)
        self._state_mtime = self._mtime()
        self.refresh()
        self.say(t("Heißt jetzt „{x}“.", x=new) if new else t("Wieder der Originalname."))

    def open_selected_dir(self) -> None:
        sel = self._selected()
        p = self._path_of(sel[0]) if len(sel) == 1 else None
        if p and p.is_dir():
            open_path(p)

    def reveal_selected(self) -> None:
        sel = self._selected()
        p = self._path_of(sel[0]) if len(sel) == 1 else None
        if p and p.exists():
            # D-Bus-Aufruf kann einen Moment hängen, wenn der Dateimanager erst startet: nicht im GUI-Thread.
            threading.Thread(target=pm.reveal_path, args=(p,), daemon=True).start()

    # ------------------------------------------------------------------ Profile
    def _active_profile(self) -> dict | None:
        return next((p for p in self._profiles if p["active"]), None)

    def _refresh_profiles(self, mods: list[dict] | None = None) -> None:
        try:
            self._profiles = prof.list_profiles(mods=mods)
        except Exception as e:  # noqa: BLE001
            self._profiles = []
            self.say(t("Profile nicht lesbar: {e}", e=e))
        c = self.profile_combo
        c.blockSignals(True)
        c.clear()
        for p in self._profiles:
            c.addItem(p["name"], p["id"])
            c.setItemData(c.count() - 1, t("{n} von {total} Mods an", n=p["count"], total=p["total"]),
                          Qt.ToolTipRole)
            if p["active"]:
                c.setCurrentIndex(c.count() - 1)
        c.blockSignals(False)
        c.setEnabled(not self._busy)

    def _profile_chosen(self, index: int) -> None:
        pid = self.profile_combo.itemData(index)
        cur = self._active_profile()
        if not pid or (cur and cur["id"] == pid):
            return
        self.switch_profile(pid)

    def switch_profile(self, pid: str) -> None:
        if self._busy:
            self.say(t("Moment, ich installiere gerade. Danach."))
            self._refresh_profiles()
            return
        if reset.game_running():
            self._refresh_profiles()
            QMessageBox.warning(self, t("Profil wechseln"),
                                t("Paralives läuft noch. Erst das Spiel beenden, dann das Profil wechseln."))
            return
        name = next((p["name"] for p in self._profiles if p["id"] == pid), pid)

        def job():
            with nx._Lock():  # nicht parallel zu einem nxm-Download in einem anderen Prozess
                return prof.switch(pid, progress=self._progress)
        self._run(t("Wechsle zu „{name}“ …", name=name), job,
                  done=lambda r: self._profile_done(r, t("Profil „{name}“ aktiv.", name=name)),
                  on_error=lambda e: (self._refresh_profiles(), False)[1])

    def _profile_done(self, r: dict | None, head: str) -> str:
        if not r:
            return head
        msg = head + " " + t("{on} Mod(s) aktiviert, {off} deaktiviert.", on=r["enabled"], off=r["disabled"])
        if r["errors"]:
            lines = "\n".join(f"• {n}: {e}" for n, e in r["errors"][:15])
            QTimer.singleShot(0, lambda: QMessageBox.warning(
                self, t("Profil wechseln"),
                t("Diese Mods ließen sich nicht umschalten und sind geblieben, wie sie waren:") + f"\n\n{lines}"))
        return msg

    def _profile_menu(self) -> None:
        cur = self._active_profile()
        menu = GlassMenu(self)
        menu.addAction(t("Neues Profil …")).triggered.connect(self.new_profile)
        if cur:
            menu.addAction(t("„{name}“ duplizieren", name=cur["name"])).triggered.connect(
                lambda: self.duplicate_profile(cur["id"]))
            menu.addAction(t("„{name}“ umbenennen …", name=cur["name"])).triggered.connect(
                lambda: self.rename_profile(cur["id"]))
            dl = menu.addAction(t("„{name}“ löschen …", name=cur["name"]))
            dl.setEnabled(not cur["main"])
            if cur["main"]:
                dl.setToolTip(t("Das Hauptprofil bleibt. Irgendwo muss man ja nach Hause kommen."))
            dl.triggered.connect(lambda: self.delete_profile(cur["id"]))
        menu.addSeparator()
        info = menu.addAction(t("Workshop-Mods und BepInEx gelten für alle Profile."))
        info.setEnabled(False)
        menu.exec(self.btn_profiles.mapToGlobal(QPoint(self.btn_profiles.width() - menu.sizeHint().width(),
                                                       self.btn_profiles.height() + 6)))

    def new_profile(self) -> None:
        cur = self._active_profile()
        dlg = ProfileDialog(self, cur["name"] if cur else t("Hauptprofil"))
        if dlg.exec() != QDialog.Accepted:
            return
        name = dlg.name.text()
        try:
            pid = prof.create(name, copy_from=cur["id"] if (cur and dlg.rb_copy.isChecked()) else None)
        except pm.ParamodError as e:
            QMessageBox.warning(self, t("Neues Profil"), str(e))
            return
        self._state_mtime = self._mtime()
        self._refresh_profiles()
        if dlg.chk_switch.isChecked():
            self.switch_profile(pid)
        else:
            self.say(t("Profil „{name}“ angelegt.", name=" ".join(name.split())))

    def duplicate_profile(self, pid: str) -> None:
        try:
            new = prof.duplicate(pid)
        except pm.ParamodError as e:
            QMessageBox.warning(self, t("Profile verwalten"), str(e))
            return
        self._state_mtime = self._mtime()
        self._refresh_profiles()
        name = next((p["name"] for p in self._profiles if p["id"] == new), new)
        self.say(t("Profil „{name}“ angelegt.", name=name))

    def rename_profile(self, pid: str) -> None:
        old = next((p["name"] for p in self._profiles if p["id"] == pid), "")
        text, ok = QInputDialog.getText(self, t("Profil umbenennen"), t("Neuer Name für „{name}“:", name=old),
                                        QLineEdit.Normal, old)
        if not ok or text.strip() == old:
            return
        try:
            new = prof.rename(pid, text)
        except pm.ParamodError as e:
            QMessageBox.warning(self, t("Profil umbenennen"), str(e))
            return
        self._state_mtime = self._mtime()
        self._refresh_profiles()
        self.say(t("Heißt jetzt „{x}“.", x=new))

    def delete_profile(self, pid: str) -> None:
        p = next((x for x in self._profiles if x["id"] == pid), None)
        if not p or p["main"] or self._busy:
            return
        text = t("Profil „{name}“ löschen? Die Mods selbst bleiben installiert, nur diese Zusammenstellung ist weg.",
                 name=p["name"])
        if p["active"]:
            text += "\n\n" + t("Es ist gerade aktiv, also wechsle ich vorher zum Hauptprofil.")
            if reset.game_running():
                QMessageBox.warning(self, t("Profil wechseln"),
                                    t("Paralives läuft noch. Erst das Spiel beenden, dann das Profil wechseln."))
                return
        if not self.ask(t("Profil löschen"), text, warn=True):
            return

        def job():
            with nx._Lock():
                return prof.delete(pid, progress=self._progress)
        self._run(t("Lösche Profil „{name}“ …", name=p["name"]), job,
                  done=lambda r: self._profile_done(r, t("Profil „{name}“ gelöscht.", name=p["name"])))

    # ------------------------------------------------------------------ Zurücksetzen
    def reset_all(self) -> None:
        if self._busy:
            self.say(t("Erst fertig werden lassen, dann zurücksetzen."))
            return
        if reset.game_running():
            QMessageBox.warning(self, t("Alles zurücksetzen"),
                                t("Paralives läuft noch. Erst das Spiel beenden, dann zurücksetzen."))
            return
        dlg = ResetDialog(self)
        if dlg.exec() != QDialog.Accepted:
            self.say(t("Zurücksetzen abgebrochen. Alles noch da."))
            return
        items, backup = dlg.items, None
        if dlg.want_backup():
            backup, _ = QFileDialog.getSaveFileName(self, t("Backup speichern"),
                                                    str(Path.home() / bk.default_name()), t("Zip-Archiv (*.zip)"))
            if not backup:
                self.say(t("Ohne Backup-Ziel kein Zurücksetzen. Abgebrochen, alles noch da."))
                return

        def job():
            with nx._Lock():
                saved = bk.export_backup(backup, progress=self._progress) if backup else None
                return saved, reset.execute(items, progress=self._progress)

        def done(r):
            saved, res = r
            msg = t("Zurückgesetzt: {n} Einträge gelöscht, {size} frei.", n=res["removed"],
                    size=human_size(res["bytes"]))
            if saved:
                msg += " " + t("Backup: {path}", path=saved["path"])
            if res["errors"]:
                lines = "\n".join(f"• {p}: {e}" for p, e in res["errors"][:15])
                QTimer.singleShot(0, lambda: QMessageBox.warning(
                    self, t("Alles zurücksetzen"), t("Nicht alles ließ sich löschen:") + f"\n{lines}"))
            return msg
        self._run(t("Setze alles zurück …"), job, done=done)

    # ------------------------------------------------------------------ Backup
    def _backup_menu(self) -> None:
        menu = GlassMenu(self)
        menu.addAction(t("Backup exportieren …")).triggered.connect(self.backup_export)
        menu.addAction(t("Backup einspielen …")).triggered.connect(self.backup_import)
        menu.exec(self.btn_backup.mapToGlobal(QPoint(0, self.btn_backup.height() + 4)))

    def backup_export(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, t("Backup speichern"), str(Path.home() / bk.default_name()),
                                              t("Zip-Archiv (*.zip)"))
        if not path:
            return

        def job():
            with nx._Lock():
                return bk.export_backup(path, progress=self._progress)
        self._run(t("Sichere Mods …"), job,
                  done=lambda r: t("Backup fertig: {n} Mods, {size} → {path}", n=r["mods"],
                                   size=human_size(r["bytes"]), path=r["path"]))

    def backup_import(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, t("Backup einspielen"), str(Path.home()),
                                              t("paramod-Backup (*.zip);;Alle Dateien (*)"))
        if not path:
            return
        try:
            man = bk.read_manifest(path)
            clash = bk.clashes(man)
        except pm.ParamodError as e:
            QMessageBox.critical(self, t("Hat nicht geklappt"), str(e))
            return
        n = sum(1 for e in man["mods"] if e["kind"] != "workshop")
        when = (man.get("created") or "?").replace("T", " ")[:16]
        overwrite = False
        if clash:
            names = "\n".join(f"• {c}" for c in clash[:10]) + ("\n…" if len(clash) > 10 else "")
            box = QMessageBox(QMessageBox.Question, t("Backup einspielen"),
                              t("{n} Mods im Backup vom {when}. {c} davon gibt es hier schon:",
                                n=n, when=when, c=len(clash)) + f"\n\n{names}", parent=self)
            keep = box.addButton(t("Vorhandene behalten"), QMessageBox.AcceptRole)
            over = box.addButton(t("Überschreiben"), QMessageBox.DestructiveRole)
            box.addButton(t("Abbrechen"), QMessageBox.RejectRole)
            box.exec()
            if box.clickedButton() is over:
                overwrite = True
            elif box.clickedButton() is not keep:
                return
        elif not self.ask(t("Backup einspielen"), t("{n} Mods aus dem Backup vom {when} einspielen?", n=n, when=when)):
            return

        def job():
            with nx._Lock():
                return bk.import_backup(path, overwrite=overwrite, progress=self._progress)

        def done(r):
            if r["skipped"]:
                lines = "\n".join(f"• {name}: {why}" for name, why in r["skipped"][:15])
                QTimer.singleShot(0, lambda: QMessageBox.information(
                    self, t("Backup eingespielt"), t("Übersprungen:") + f"\n{lines}"))
            msg = t("Eingespielt: {n} Mods, {s} übersprungen.", n=len(r["restored"]), s=len(r["skipped"]))
            if r.get("profiles"):
                msg += " " + t("{n} Profil(e) dazu.", n=r["profiles"])
            return msg
        self._run(t("Spiele Backup ein …"), job, done=done)

    def unsubscribe(self, items: list[dict]) -> None:
        names = "\n".join(f"• {m['title'] or m['workshop_id']}" for m in items[:8])
        if not self.ask(t("Workshop-Abo kündigen"),
                        f"{names}\n\n" + t("Löschen geht bei Workshop-Mods nur über das Abo: Ich öffne die "
                        "Workshop-Seite im Steam-Client, dort auf „Abonniert“ klicken. Steam löscht die "
                        "Dateien dann selbst.\n(Oder im Spiel: Hauptmenü → Mods → Mülleimer.)")):
            return
        for m in items[:8]:
            pm.open_url(pm.workshop_page(m["workshop_id"]))
        self.say(t("Steam öffnet die Workshop-Seite(n). Kündigen musst du dort selbst klicken."))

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
            if not self._select_mode:
                self.list.clearSelection()
            it.setSelected(True)
        m = self._mods.get(it.data(Qt.UserRole)["name"])
        if not m:
            return
        menu = GlassMenu(self)
        add = lambda text, fn: menu.addAction(text).triggered.connect(fn)  # noqa: E731
        sel = self._selected()
        if len(sel) > 1:
            add(t("{n} Mods aktivieren", n=len(sel)), lambda: self.set_selected_enabled(True))
            add(t("{n} Mods deaktivieren", n=len(sel)), lambda: self.set_selected_enabled(False))
            menu.addSeparator()
            add(t("{n} Mods löschen …", n=len(sel)), self.remove_selected)
            menu.exec(self.list.viewport().mapToGlobal(pos))
            return
        p = self._path_of(m)
        if m["workshop"]:
            add(t("Workshop-Seite öffnen"), self.open_selected_page)
            add(t("Umbenennen …"), self.rename_selected)
            add(t("Ordner öffnen"), self.open_selected_dir)
            add(t("Im Ordner anzeigen"), self.reveal_selected)
            add(t("An / Aus …"), self.toggle_selected)
            add(t("Abo kündigen …"), lambda: self.unsubscribe([m]))
        else:
            add(t("An / Aus"), self.toggle_selected)
            add(t("Umbenennen …"), self.rename_selected)
            if p and p.is_dir():
                add(t("Ordner öffnen"), self.open_selected_dir)
            if p and p.exists():
                add(t("Im Ordner anzeigen"), self.reveal_selected)
            if m.get("curseforge"):
                add(t("CurseForge-Seite öffnen"), self.open_selected_page)
                if m["curseforge"].get("latest"):
                    add(t("Update holen"), lambda: self.get_updates([m]))
            elif m["nexus"]:
                add(t("Nexus-Seite öffnen"), self.open_selected_page)
                if m["nexus"].get("latest"):
                    add(t("Update holen"), lambda: self.get_updates([m]))
                add(t("Nexus-Verknüpfung ändern …"), lambda: self.link_nexus(m))
            else:
                add(t("Mit Nexus verknüpfen …"), lambda: self.link_nexus(m))
            menu.addSeparator()
            add(t("Entfernen …"), self.remove_selected)
        menu.addSeparator()
        add(t("Vorschaubild neu suchen"), lambda: self._reload_preview(m))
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
        if self.ask(t("Nexus-API-Key fehlt"), t("Für Nexus braucht paramod deinen persönlichen API-Key "
                                              "(kostenlos, kein Premium nötig). Zu den Einstellungen?")):
            self.show_page("settings")
        return True

    def link_nexus(self, m: dict) -> None:
        if self._need_key():
            return
        ref, ok = QInputDialog.getText(self, t("Mit Nexus verknüpfen"),
                                       t("Nexus-Link oder Mod-ID für „{name}“:\n"
                                         "z. B. https://www.nexusmods.com/paralives/mods/123", name=m["name"]))
        if ok and ref.strip():
            self._asked.discard(m["name"])  # neues Vorschaubild von Nexus holen
            self._run(t("Frage Nexus …"), lambda: nx.link_mod(m["name"], ref.strip()),
                      done=lambda info: t("Verknüpft mit „{name}“. Jetzt „Updates prüfen“.",
                                          name=info.get("name")))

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
                return t("Keine Mod mit Nexus oder CurseForge verknüpft. Über „Stöbern“ oder „Vortex“ "
                         "installieren, oder Rechtsklick → Mit Nexus verknüpfen.")
            n = sum(r["update"] for r in res)
            left = nx.rate_limits.get("X-RL-Daily-Remaining")
            return (t("{n} Update(s) gefunden.", n=n) if n
                    else t("Alle {n} Mods aktuell. Langweilig.", n=len(res))) + \
                ("  " + t("(Nexus-Kontingent heute: {left})", left=left) if left is not None else "")
        self._run(t("Suche Updates …"), job, done=done)

    def get_updates(self, items: list[dict] | None = None) -> None:
        todo = items or [m for m in self._mods.values()
                         if (m["nexus"] or {}).get("latest") or (m.get("curseforge") or {}).get("latest")]
        cf_todo = [m for m in todo if (m.get("curseforge") or {}).get("latest")]
        nx_todo = [m for m in todo if (m["nexus"] or {}).get("latest")]
        direct = nx_todo if nx.is_premium() else []
        for m in cf_todo:  # jede Mod ein eigener Eintrag in „Downloads“
            def job(m=m):
                try:
                    with nx._Lock():
                        return cf.install(m["curseforge"]["mod_id"], progress=self._progress)
                except cf.NotDistributable as e:
                    pm.open_url(e.url)
                    return None
            self.enqueue(m["curseforge"].get("title") or m["name"], "CurseForge · Update", job,
                         done=lambda name: t("Aktualisiert: {name}", name=name) if name
                         else t("Download hier nicht erlaubt, Seite geöffnet."))
        for m in direct:
            self.enqueue(m["nexus"].get("title") or m["name"], "Nexus · Update",
                         lambda m=m: nx.update_mod(m["name"], self._progress),  # sperrt selbst
                         done=lambda _r, m=m: t("Aktualisiert: {name}", name=m["name"]))
        todo = [m for m in nx_todo if m not in direct]
        if not todo:
            return
        if nx.nxm_handler() != nx.NXM_DESKTOP and self.ask(
                "nxm-Links", t("paramod ist noch nicht als Öffner für „Vortex“-Links "
                "eingetragen. Jetzt eintragen?")):
            self._register_nxm()
        for m in todo[:8]:
            pm.open_url(nx.update_mod(m["name"]))
        self.say(t("Ohne Premium lädt nur Nexus selbst: im Browser „Vortex“ klicken, "
                   "paramod installiert dann automatisch."))

    def _register_nxm(self) -> None:
        try:
            old = nx.nxm_handler()
            nx.register_nxm_handler()
            msg = t("paramod öffnet jetzt nxm://-Links.")
            if old and old != nx.NXM_DESKTOP:
                msg += " " + t("Vorher war {old} zuständig.", old=old)
            self.say(msg)
        except pm.ParamodError as e:
            QMessageBox.critical(self, t("Hat nicht geklappt"), str(e))
        self._update_nexus_card()

    def open_mods_dir(self) -> None:
        d = pm.find_mods_dir()
        if d is None:
            QMessageBox.information(self, t("Nicht gefunden"), t("Mods-Ordner nicht gefunden. Unter "
                                    "„Einstellungen“ kannst du ihn selbst setzen."))
            return
        open_path(d)

    # ------------------------------------------------------------------ Stöbern
    def _build_browse(self) -> QWidget:
        grid = QWidget()
        outer = QVBoxLayout(grid)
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
        self.b_query.setPlaceholderText(t("Mods suchen … (Enter)"))
        self.b_query.setClearButtonEnabled(True)
        self.b_query.returnPressed.connect(self.browse_search)
        bl.addWidget(self.b_query, 1)
        self.b_sort = GlassCombo()
        for s in br.SORTS:
            self.b_sort.addItem(t(s), s)
        self.b_sort.currentIndexChanged.connect(lambda _: self.browse_search())
        bl.addWidget(self.b_sort)
        self.b_cat = GlassCombo()
        self.b_cat.addItem(t("Alle Kategorien"), None)
        self.b_cat.currentIndexChanged.connect(lambda _: self.browse_search())
        bl.addWidget(self.b_cat)
        bl.addWidget(button(t("Suchen"), self.browse_search, accent=True))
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
        self.b_list.itemDoubleClicked.connect(lambda _: self.browse_details())
        self.b_list.verticalScrollBar().valueChanged.connect(self._browse_scrolled)
        ll.addWidget(self.b_list, 1)
        self.b_empty_box = QWidget()
        eb = QVBoxLayout(self.b_empty_box)
        eb.addStretch(1)
        self.b_empty = label("", muted=True, wrap=True)
        self.b_empty.setAlignment(Qt.AlignCenter)
        eb.addWidget(self.b_empty)
        eb.addSpacing(10)
        self.b_keybtn = button(t("CurseForge-Key eintragen"), lambda: self.show_page("settings"), accent=True)
        eb.addWidget(self.b_keybtn, 0, Qt.AlignHCenter)
        eb.addStretch(1)
        ll.addWidget(self.b_empty_box, 1)
        foot = QHBoxLayout()
        foot.setContentsMargins(6, 4, 6, 0)
        self.b_count = label("", muted=True)
        foot.addWidget(self.b_count, 1)
        self.b_more = button(t("Mehr laden"), self.browse_more)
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
        self.b_details = button(t("Beschreibung und Dateien"), self.browse_details)
        dl.addWidget(self.b_details)
        self.b_install = button(t("Installieren"), self.browse_install, accent=True)
        self.b_open = button(t("Seite öffnen"), self.browse_open)
        r = QHBoxLayout()
        r.addWidget(self.b_install, 1)
        r.addWidget(self.b_open)
        dl.addLayout(r)
        row.addWidget(self.b_detail)
        outer.addLayout(row, 1)

        self.b_stack = QStackedWidget()
        self.b_stack.addWidget(grid)
        self.b_stack.addWidget(self._build_browse_detail())
        self._set_source("nexus", search=False)
        return self.b_stack

    def _build_browse_detail(self) -> QWidget:
        """Detailansicht: volle Beschreibung links, Bild + Dateiliste rechts."""
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(14)

        bar, bl = glass_box(QHBoxLayout, margins=(10, 8, 14, 8), radius=22, tint=16, shadow=False)
        bl.setSpacing(12)
        bl.addWidget(button(t("← Zurück"), self.browse_back))
        titles = QVBoxLayout()
        titles.setSpacing(0)
        self.d_title = label("", h2=True)
        self.d_meta = label("", muted=True)
        titles.addWidget(self.d_title)
        titles.addWidget(self.d_meta)
        bl.addLayout(titles, 1)
        self.d_open = button(t("Seite öffnen"), self.browse_open)
        bl.addWidget(self.d_open)
        outer.addWidget(bar)
        QShortcut(QKeySequence(Qt.Key_Escape), page, activated=self.browse_back)

        row = QHBoxLayout()
        row.setSpacing(16)
        left, ll = glass_box(margins=(12, 12, 12, 12))
        self.d_desc = DescBrowser(self)
        ll.addWidget(self.d_desc, 1)
        row.addWidget(left, 1)

        right, rl = glass_box(margins=(14, 14, 14, 16))
        right.setFixedWidth(370)
        self.d_big = QLabel()
        self.d_big.setFixedSize(342, 192)
        self.d_big.setAlignment(Qt.AlignCenter)
        rl.addWidget(self.d_big)
        rl.addSpacing(8)
        rl.addWidget(label(t("Dateien"), h3=True))
        self.d_files = prop(QListWidget(), files=True)
        self.d_files.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.d_files.setWordWrap(True)
        self.d_files.viewport().setAutoFillBackground(False)
        self.d_files.itemSelectionChanged.connect(self._d_file_selected)
        self.d_files.itemDoubleClicked.connect(lambda _: self.browse_install_file())
        rl.addWidget(self.d_files, 1)
        self.d_file_info = label("", muted=True, wrap=True)
        self.d_file_info.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.d_file_info.setMaximumHeight(110)
        rl.addWidget(self.d_file_info)
        self.d_hint = label("", muted=True, wrap=True)
        rl.addWidget(self.d_hint)
        self.d_install = button(t("Diese Datei installieren"), self.browse_install_file, accent=True)
        rl.addWidget(self.d_install)
        row.addWidget(right)
        outer.addLayout(row, 1)
        return page

    def browse_details(self) -> None:
        it = self._browse_item()
        if not it:
            return
        self._d_item, self._d_files = dict(it), []
        self._d_token += 1
        token = self._d_token
        self.d_title.setText(it["name"])
        bits = [t("von {who}", who=it["author"] or "?")]
        if it.get("version"):
            bits.append(f"Version {it['version']}")
        if it.get("category"):
            bits.append(it["category"])
        bits.append(f"{short_num(it['downloads'])} Downloads")
        if it.get("updated"):
            bits.append(t("aktualisiert {d}", d=it["updated"]))
        self.d_meta.setText(" · ".join(bits))
        self._d_image()
        summary = html.escape(it.get("summary") or "")
        self.d_desc.show_html(f"<p><i>{summary}</i></p><p>" + html.escape(t("Lade Beschreibung …")) + "</p>")
        self.d_files.clear()
        self.d_file_info.setText(t("Frage {src} nach den Dateien …", src=br.SOURCES[it["source"]]))
        self.d_hint.setText("")
        self.d_install.setEnabled(False)
        self.b_stack.setCurrentIndex(1)

        def got(res, err):
            if token != self._d_token:
                return  # inzwischen eine andere Mod geöffnet
            if err:
                self.d_desc.show_html(f"<p><i>{summary}</i></p><p>"
                                      + html.escape(t("Beschreibung ließ sich nicht laden: {e}", e=err)) + "</p>")
                self.d_file_info.setText(t("Keine Dateiliste. Über „Seite öffnen“ geht's trotzdem."))
                return
            self.d_desc.show_html(res["html"], res["images"])
            self._d_files = res["files"]
            for f in self._d_files:
                cat = t(dt.CATEGORY_LABEL.get(f["category"], f["category"].title()))
                bits = [cat] + ([f"v{f['version']}"] if f.get("version") else [])
                if f.get("size"):
                    bits.append(human_size(f["size"]))
                if f.get("date"):
                    bits.append(f["date"])
                w = QListWidgetItem(("★ " if f.get("primary") else "") + f"{f['name']}\n" + " · ".join(bits))
                w.setData(Qt.UserRole, f)
                if not f.get("available", True):
                    w.setFlags(w.flags() & ~Qt.ItemIsEnabled)
                self.d_files.addItem(w)
            first = next((i for i in range(self.d_files.count())
                          if self.d_files.item(i).flags() & Qt.ItemIsEnabled), None)
            if first is None:
                self.d_file_info.setText(t("Keine Dateien gefunden. Seltsam, aber nicht mein Fehler."))
            else:
                self.d_files.setCurrentRow(first)
        self.pool.start(BgJob(lambda: dt.details(it), self.bridge, got))

    def browse_back(self) -> None:
        if self.b_stack.currentIndex() == 1:
            self._d_token += 1
            self.b_stack.setCurrentIndex(0)

    def _d_image(self) -> None:
        it = self._d_item
        if not it:
            return
        self._want_image(it.get("image_url"))
        url = it.get("image_url") if self._net_images.get(it.get("image_url") or "") else it.get("thumb_url")
        self.d_big.setPixmap(self.net_thumb(url, it["name"], self.d_big.size(), 16))

    def _d_file(self) -> dict | None:
        sel = self.d_files.selectedItems()
        return sel[0].data(Qt.UserRole) if sel else None

    def _d_file_selected(self) -> None:
        it, f = self._d_item, self._d_file()
        if not it or not f:
            self.d_install.setEnabled(False)
            return
        info = (f.get("description") or "").strip()
        info = html.unescape(re.sub(r"<br\s*/?>", "\n", re.sub(r"\[/?\w+[^\]]*\]", "", info)))
        self.d_file_info.setText(info[:400] + ("…" if len(info) > 400 else ""))
        inst = t("Installiert als {name}.", name=it["installed"]) + " " if it.get("installed") else ""
        self.d_install.setEnabled(True)
        if it["source"] == "curseforge":
            if not it.get("distributable", True):
                self.d_install.setText(t("Auf CurseForge laden"))
                self.d_hint.setText(inst + t("Der Autor erlaubt Downloads nur über CurseForge selbst. "
                                             "Zip dort laden, dann aufs Fenster ziehen."))
            else:
                self.d_install.setText(t("Diese Datei installieren"))
                self.d_hint.setText(inst + t("Lädt direkt über die CurseForge-API."))
        elif nx.is_premium():
            self.d_install.setText(t("Diese Datei installieren"))
            self.d_hint.setText(inst + t("Premium: lädt direkt."))
        else:
            self.d_install.setText(t("Über Nexus laden"))
            self.d_hint.setText(inst + t("Öffnet genau diese Datei auf Nexus. Dort „Mod Manager Download“ "
                                         "klicken, paramod übernimmt den Rest."))

    def browse_install_file(self) -> None:
        it, f = self._d_item, self._d_file()
        if not it or not f or not f.get("available", True):
            return
        label_ = f"{it['name']} · {f['name']}"
        if it["source"] == "curseforge" and not it.get("distributable", True):
            pm.open_url(dt.file_page(it, f["id"]))
            self.say(t("Geöffnet. Der Autor will, dass du über CurseForge lädst. Respektieren wir mal."))
            return
        if it["source"] == "nexus" and not nx.is_premium():
            if nx.nxm_handler() != nx.NXM_DESKTOP and self.ask(
                    "nxm-Links", t("paramod ist noch nicht als Öffner für „Vortex“-Links "
                    "eingetragen. Jetzt eintragen?")):
                self._register_nxm()
            pm.open_url(dt.file_page(it, f["id"]))
            self.say(t("„{name}“: im Browser „Mod Manager Download“ klicken, paramod übernimmt.", name=label_))
            return

        def done(res):
            name, url = res
            if url:
                pm.open_url(url)
                return t("Download hier nicht erlaubt, Seite geöffnet.")
            self._mark_installed(it, name)
            return t("Installiert: {name}", name=name)
        self.enqueue(label_, br.SOURCES[it["source"]], lambda: dt.install_file(it, f["id"], self._progress),
                     done=done)

    def _set_source(self, source: str, search: bool = True) -> None:
        self.browse_back()
        self._b_source = source
        for k, b in self.src_btns.items():
            b.setChecked(k == source)
        self.b_cat.blockSignals(True)
        self.b_cat.clear()
        self.b_cat.addItem(t("Alle Kategorien"), None)
        self.b_cat.blockSignals(False)
        self._b_items, self._b_total = [], 0
        self.b_list.clear()
        if source == "curseforge" and not cf.available():
            self._browse_state(t("CurseForge braucht einen API-Key, und den gibt's nur per Antrag. "
                               "Sobald er da ist, in den Einstellungen eintragen, dann geht hier "
                               "alles von allein."), key_button=True)
            return
        self._browse_state("")

        def got(cats, err):
            if err or self._b_source != source:
                return
            cur = self.b_cat.currentData()
            self.b_cat.blockSignals(True)
            self.b_cat.clear()
            self.b_cat.addItem(t("Alle Kategorien"), None)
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
            self.browse_back()
            self._b_token += 1
            self._b_items, self._b_total = [], 0
            self.b_list.clear()
        token = self._b_token
        term, sort, cat = self.b_query.text(), self.b_sort.currentData(), self.b_cat.currentData()
        adult = bool(pm.load_state()["settings"].get("browse_adult"))
        offset = len(self._b_items)
        self._b_loading = True
        self.b_more.setEnabled(False)
        self.b_count.setText(t("Frage {src} …", src=br.SOURCES[source]))
        if not more:
            self._browse_state("")
            self.b_count.setText(t("Frage {src} …", src=br.SOURCES[source]))

        def got(res, err):
            if token != self._b_token or source != self._b_source:
                return  # veraltete Antwort, inzwischen wurde neu gesucht
            self._b_loading = False
            self.b_more.setEnabled(True)
            if err:
                if not self._b_items:
                    self._browse_state(t("Hat nicht geklappt:") + f"\n{err}")
                else:
                    self.say(t("Fehler: {e}", e=err))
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
                self._browse_state(t("Nichts gefunden. Entweder gibt's die Mod nicht, oder du hast dich "
                                   "vertippt. Statistisch eher Letzteres."))
                return
            self._browse_state("")
            self.b_count.setText(t("{n} von {total} · {src}", n=len(self._b_items), total=total, src=br.SOURCES[source]))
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
            self.b_meta.setText(t("Mod anklicken für Details. Doppelklick zeigt Beschreibung und Dateien."))
            self.b_summary.setText("")
            self.b_hint.setText("")
            self.b_install.setText(t("Installieren"))
            self.b_install.setEnabled(False)
            self.b_open.setEnabled(False)
            self.b_details.setEnabled(False)
            return
        self._want_image(it.get("image_url"))
        img_url = it.get("image_url") if self._net_images.get(it.get("image_url") or "") else it.get("thumb_url")
        self.b_big.setPixmap(self.net_thumb(img_url, it["name"], self.b_big.size(), 16))
        self.b_title.setText(it["name"])
        bits = [t("von {who}", who=it["author"] or "?")]
        if it.get("version"):
            bits.append(f"Version {it['version']}")
        if it.get("category"):
            bits.append(it["category"])
        bits.append(f"{short_num(it['downloads'])} Downloads · {short_num(it['likes'])} {t(it['likes_label'])}")
        if it.get("updated"):
            bits.append(t("aktualisiert {d}", d=it["updated"]))
        self.b_meta.setText("\n".join(bits))
        self.b_summary.setText(it.get("summary") or "")
        text, hint = self._install_label(it)
        self.b_install.setText(text)
        self.b_install.setEnabled(True)
        self.b_open.setEnabled(True)
        self.b_details.setEnabled(True)
        self.b_hint.setText(hint)

    def _install_label(self, it: dict) -> tuple[str, str]:
        again = bool(it.get("installed"))
        inst = t("Installiert als {name}.", name=it["installed"]) + " " if again else ""
        install = t("Neu installieren") if again else t("Installieren")
        if it["source"] == "curseforge":
            if not it.get("distributable", True):
                return t("Auf CurseForge laden"), inst + t("Der Autor erlaubt Downloads nur über CurseForge "
                                                           "selbst. Zip dort laden, dann „Mod installieren“.")
            return install, inst + t("Lädt direkt über die CurseForge-API.")
        if nx.is_premium():
            return install, inst + t("Premium: lädt direkt.")
        return t("Über Nexus laden"), inst + t("Ohne Premium lädt nur Nexus selbst: Seite öffnet sich, dort "
                                               "beim Download auf „Vortex“ klicken (in der Dateiliste heißt "
                                               "der Knopf „Mod Manager Download“). Keine Sorge, Vortex "
                                               "brauchst du nicht, paramod fängt den Link ab und "
                                               "installiert den Rest.")

    def browse_install(self) -> None:
        it = self._browse_item()
        if not it:
            return
        if it["source"] == "curseforge" and not it.get("distributable", True):
            pm.open_url(it["page_url"])
            self.say(t("Geöffnet. Der Autor will, dass du über CurseForge lädst. Respektieren wir mal."))
            return
        if it["source"] == "nexus" and not nx.is_premium():
            if nx.nxm_handler() != nx.NXM_DESKTOP and self.ask(
                    "nxm-Links", t("paramod ist noch nicht als Öffner für „Vortex“-Links "
                    "eingetragen. Jetzt eintragen?")):
                self._register_nxm()
            pm.open_url(nx.mod_page(it["id"]))
            self.say(t("„{name}“: im Browser „Vortex“ klicken, paramod übernimmt.", name=it["name"]))
            return

        def done(res):
            name, url = res
            if url:
                pm.open_url(url)
                return t("Download hier nicht erlaubt, Seite geöffnet.")
            self._mark_installed(it, name)
            return t("Installiert: {name}", name=name)
        self.enqueue(it["name"], br.SOURCES[it["source"]], lambda: br.install(it, self._progress), done=done)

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
        if self._d_item and self._d_item["source"] == it["source"] and self._d_item["id"] == it["id"]:
            self._d_item["installed"] = name
            self._d_file_selected()
        self._browse_selected()

    def browse_open(self) -> None:
        it = self._d_item if self.b_stack.currentIndex() == 1 else self._browse_item()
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
        if self._d_item and url in (self._d_item.get("image_url"), self._d_item.get("thumb_url")):
            self._d_image()
        if url in self.d_desc.images:
            self.d_desc.refresh_soon()

    def net_thumb(self, url: str | None, name: str, size: QSize, radius: int) -> QPixmap:
        img = self._net_images.get(url or "")
        key = (url or name, size.width(), size.height(), img is not None)
        if key not in self._net_thumbs:
            if len(self._net_thumbs) > 600:
                self._net_thumbs.clear()
            self._net_thumbs[key] = (rounded_pixmap(img, size, radius) if img is not None
                                     else placeholder(name, size, radius))
        return self._net_thumbs[key]

    # ------------------------------------------------------------------ Downloads (Warteschlange)
    def _build_downloads(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        box, bl = glass_box(margins=(10, 10, 10, 12))
        self.dl_list = QListWidget()
        self.dl_list.setItemDelegate(DownloadDelegate(self))
        self.dl_list.setSelectionMode(QAbstractItemView.SingleSelection)
        self.dl_list.setMouseTracking(True)
        self.dl_list.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.dl_list.viewport().setAutoFillBackground(False)
        self.dl_list.itemSelectionChanged.connect(self._dl_buttons)
        bl.addWidget(self.dl_list, 1)
        self.dl_empty = label(t("Noch nichts geladen. Installierst du etwas (Stöbern, „Vortex“-Klick auf "
                                "Nexus, Updates, eigene Zips), taucht es hier auf: was fertig ist, was "
                                "gerade läuft und was noch wartet."), muted=True, wrap=True)
        self.dl_empty.setAlignment(Qt.AlignCenter)
        bl.addWidget(self.dl_empty, 1)
        bar = QHBoxLayout()
        bar.setContentsMargins(6, 4, 6, 0)
        self.dl_count = label("", muted=True)
        bar.addWidget(self.dl_count, 1)
        self.dl_cancel = button(t("Aus Warteschlange nehmen"), self._dl_cancel)
        self.dl_retry = button(t("Nochmal versuchen"), self._dl_retry)
        self.dl_clear = button(t("Erledigte ausblenden"), self._dl_clear)
        for b in (self.dl_cancel, self.dl_retry, self.dl_clear):
            bar.addWidget(b)
        bl.addLayout(bar)
        lay.addWidget(box, 1)
        return page

    def enqueue(self, title: str, source: str, fn, done=None, on_error=None, local: bool = False) -> dict:
        """Download/Installation in die Warteschlange. Läuft einer nach dem anderen, weil paramod
        state.json und den Mods-Ordner nicht von zwei Jobs gleichzeitig umgraben lassen will."""
        self._dl_seq += 1
        e = {"id": self._dl_seq, "title": title, "source": source, "state": "queued", "d": 0, "t": 0,
             "msg": "", "fn": fn, "done": done, "on_error": on_error, "local": local,
             "added": time.time(), "finished": None}
        self.downloads.append(e)
        if fn is None:
            return e  # nur Protokoll-Eintrag (z. B. kaputter nxm-Link), Aufrufer setzt den Status
        if self._busy:
            self.say(t("„{name}“ steht in der Warteschlange (Platz {n}).", name=title, n=self._queued_pos(e)))
        self._refresh_downloads()
        self._pump_downloads()
        return e

    def _queued(self) -> list[dict]:
        return [x for x in self.downloads if x["state"] == "queued"]

    def _queued_pos(self, e: dict) -> int:
        q = self._queued()
        return q.index(e) + 1 if e in q else 0

    def _pump_downloads(self) -> None:
        if self._busy:
            return
        q = self._queued()
        if not q:
            return
        e = q[0]
        e["state"] = "install" if e["local"] else "download"
        e["d"] = e["t"] = 0
        self._active_dl = e
        rest = len(q) - 1
        msg = (t("Installiere „{name}“ …", name=e["title"]) if e["local"]
               else t("Lade „{name}“ …", name=e["title"]))
        if rest:
            msg += "  " + t("({n} weitere warten)", n=rest)

        def done(res):
            text = e["done"](res) if e["done"] else t("Fertig.")
            e.update(state="done", msg=text or "", finished=time.time())
            return text

        def failed(exc):
            if isinstance(exc, pm.InstallCancelled):  # nach Warnung abgebrochen: kein Fehler, nur Notiz
                e.update(state="cancelled", msg=str(exc), finished=time.time())
                self.say(str(exc))
                return True
            e.update(state="error", msg=str(exc), finished=time.time())
            if not (e["on_error"] and e["on_error"](exc)):
                self.say(t("Fehler bei „{name}“: {e}", name=e["title"], e=exc))
                if self.stack.currentWidget() is not self.pages["downloads"]:
                    self._dl_alert = True
            return True  # kein Popup: der Fehler steht in „Downloads“, die Schlange läuft weiter
        self._run(msg, e["fn"], done=done, on_error=failed)
        self._refresh_downloads()

    def _dl_sorted(self) -> list[dict]:
        active = [x for x in self.downloads if x["state"] in ("download", "install")]
        ended = sorted((x for x in self.downloads if x["state"] in ("done", "error", "cancelled")),
                       key=lambda x: x["finished"] or 0, reverse=True)
        return active + self._queued() + ended

    def _refresh_downloads(self) -> None:
        if not hasattr(self, "dl_list"):
            return
        sel = self._dl_selected()
        keep = sel["id"] if sel else None
        self.dl_list.blockSignals(True)
        self.dl_list.clear()
        for e in self._dl_sorted():
            it = QListWidgetItem()
            it.setData(Qt.UserRole, e["id"])
            self.dl_list.addItem(it)
            if e["id"] == keep:
                it.setSelected(True)
        self.dl_list.blockSignals(False)
        self.dl_list.setVisible(bool(self.downloads))
        self.dl_empty.setVisible(not self.downloads)
        n_q = len(self._queued())
        n_done = sum(x["state"] == "done" for x in self.downloads)
        n_err = sum(x["state"] == "error" for x in self.downloads)
        running = 1 if self._active_dl else 0
        self.dl_count.setText(t("{run} läuft · {q} warten · {ok} fertig · {err} Fehler",
                                run=running, q=n_q, ok=n_done, err=n_err) if self.downloads else "")
        self._dl_buttons()
        self._update_dl_tab()

    def _update_dl_tab(self) -> None:
        if not hasattr(self, "tab_btns"):
            return
        open_ = len(self._queued()) + (1 if self._active_dl else 0)
        text = t("Downloads") + (f" ({open_})" if open_ else "") + (" ⚠" if self._dl_alert else "")
        self.tab_btns["downloads"].setText(text)

    def _dl_entry(self, ident) -> dict | None:
        return next((x for x in self.downloads if x["id"] == ident), None)

    def _dl_selected(self) -> dict | None:
        if not hasattr(self, "dl_list"):
            return None
        sel = self.dl_list.selectedItems()
        return self._dl_entry(sel[0].data(Qt.UserRole)) if sel else None

    def _dl_buttons(self) -> None:
        e = self._dl_selected()
        self.dl_cancel.setEnabled(bool(e and e["state"] == "queued"))
        self.dl_retry.setEnabled(bool(e and e["state"] in ("error", "cancelled") and e["fn"]))
        self.dl_clear.setEnabled(any(x["state"] in ("done", "error", "cancelled") for x in self.downloads))

    def _dl_cancel(self) -> None:
        e = self._dl_selected()
        if e and e["state"] == "queued":
            e.update(state="cancelled", msg=t("Aus der Warteschlange genommen."), finished=time.time())
            self._refresh_downloads()

    def _dl_retry(self) -> None:
        e = self._dl_selected()
        if e and e["fn"] and e["state"] in ("error", "cancelled"):
            e.update(state="queued", msg="", d=0, t=0, finished=None, added=time.time())
            self.downloads.remove(e)
            self.downloads.append(e)  # hinten anstellen, wie alle anderen auch
            self._refresh_downloads()
            self._pump_downloads()

    def _dl_clear(self) -> None:
        self.downloads = [x for x in self.downloads if x["state"] not in ("done", "error", "cancelled")]
        self._dl_alert = False
        self._refresh_downloads()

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
        intro = label(t("Script-Mods brauchen BepInEx im Spielordner. paramod lädt alles direkt von den "
                      "offiziellen GitHub-Releases und installiert BepInEx automatisch mit, sobald du "
                      "einen Script-Mod installierst. Entfernen löscht nur die Loader-Dateien, "
                      "Plugins und Configs bleiben liegen."), muted=True)
        intro.setWordWrap(True)
        top.addWidget(intro, 1)
        self.btn_all = button(t("Alles Empfohlene installieren"), self.install_all, accent=True)
        top.addWidget(self.btn_all, 0, Qt.AlignTop)
        lay.addLayout(top)
        self.loader_box = QVBoxLayout()
        self.loader_box.setSpacing(14)
        lay.addLayout(self.loader_box)

        lc, ll = glass_box()
        row = QHBoxLayout()
        row.addWidget(label(t("Steam-Startoption (Proton)"), h2=True))
        row.addStretch(1)
        self.launch_lbl = label("")
        row.addWidget(self.launch_lbl)
        ll.addLayout(row)
        txt = label(t("Ohne diese Zeile lädt Proton BepInEx einfach nicht. Steam → Paralives → Eigenschaften → "
                  "Allgemein → Startoptionen. paramod ändert Steams Config absichtlich nicht selbst, das "
                  "geht schief, während Steam läuft."), muted=True)
        txt.setWordWrap(True)
        ll.addWidget(txt)
        row = QHBoxLayout()
        e = QLineEdit(pm.PROTON_LAUNCH_OPTION)
        e.setReadOnly(True)
        row.addWidget(e, 1)
        row.addWidget(button(t("Kopieren"), self._copy_launch))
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
                st = label(t("installiert") + (" · v" + l["version"] if l["version"] else ""))
                st.setStyleSheet(f"color: {OK.name()};")
            else:
                st = label(t("nicht installiert"))
                st.setStyleSheet(f"color: {WARN.name()};")
            g.addWidget(st, 0, 1)
            b1 = button(t("Aktualisieren") if l["installed"] else t("Installieren"),
                        lambda _=False, k=l["key"]: self.install_loader(k), accent=not l["installed"])
            b1.setEnabled(not self._busy and gd is not None)
            b2 = button(t("Entfernen"), lambda _=False, k=l["key"]: self.uninstall_loader(k))
            b2.setEnabled(l["managed"] and not self._busy)
            bb = QHBoxLayout()
            bb.addWidget(b1)
            bb.addWidget(b2)
            g.addLayout(bb, 0, 2, 2, 1, Qt.AlignRight | Qt.AlignTop)
            note = t(l["about"])
            if l["installed"] and not l["managed"]:
                note += "\n" + t("Von Hand installiert: paramod kann aktualisieren, entfernt aber nur Eigenes.")
            n = label(note, muted=True)
            n.setWordWrap(True)
            g.addWidget(n, 1, 0, 1, 2)
            g.addWidget(label(f"{l['license']} · {l['url'].replace('https://', '')}", muted=True), 2, 0, 1, 3)
            cl.addLayout(g)
            self.loader_box.addWidget(c)
        self.btn_all.setEnabled(any(not l["installed"] for l in status) and gd is not None and not self._busy)
        lo = pm.launch_option_set()
        self.launch_lbl.setText(t({True: "✓ gesetzt", False: "✗ fehlt", None: "Status unbekannt"}[lo]))
        self.launch_lbl.setStyleSheet(f"color: {({True: OK, False: BAD, None: MUTED}[lo]).name()};")

    def install_loader(self, key: str) -> None:
        title = pm.LOADERS[key]["title"]
        self.enqueue(title, "Loader", lambda: pm.install_loader(key, progress=self._progress),
                     done=lambda v: t("{title} {v} installiert. Startoption nicht vergessen.", title=title, v=v))

    def install_all(self) -> None:
        self.enqueue(t("Alles Empfohlene"), "Loader", lambda: pm.install_recommended(progress=self._progress),
                     done=lambda done: t("Installiert: {name}",
                                         name=", ".join(done) or t("nichts, war schon alles da.")))

    def uninstall_loader(self, key: str) -> None:
        title = pm.LOADERS[key]["title"]
        if self.ask(t("Loader entfernen?"), t("{title} entfernen? Plugins und Configs bleiben liegen.",
                                              title=title)):
            self._run(t("Entferne …"), lambda: pm.uninstall_loader(key),
                      done=lambda _: t("{title} entfernt.", title=title))

    def _copy_launch(self) -> None:
        QGuiApplication.clipboard().setText(pm.PROTON_LAUNCH_OPTION)
        self.say(t("Startoption kopiert. Jetzt in Steam einfügen, das kann ich dir nicht abnehmen."))

    # ------------------------------------------------------------------ Einstellungen
    def _build_settings(self) -> QWidget:
        area, lay = self._scroll_page()
        settings = pm.load_state()["settings"]

        c, cl = glass_box()
        cl.addWidget(label(t("Pfade"), h2=True))
        cl.addWidget(label(t("Leer lassen = automatisch erkennen."), muted=True))
        g = QGridLayout()
        g.setColumnStretch(1, 1)
        self.path_edits: dict[str, QLineEdit] = {}
        for row, (key, text) in enumerate((("mods_dir", "Mods-Ordner"), ("game_dir", "Spielordner"))):
            g.addWidget(label(t(text)), row, 0)
            e = QLineEdit(settings.get(key, ""))
            self.path_edits[key] = e
            g.addWidget(e, row, 1)
            g.addWidget(button("…", lambda _=False, e=e: self._pick_dir(e)), row, 2)
        cl.addLayout(g)
        r = QHBoxLayout()
        r.addStretch(1)
        r.addWidget(button(t("Speichern"), self._save_settings, accent=True))
        cl.addLayout(r)
        lay.addWidget(c)

        n, nl = glass_box()
        nl.addWidget(label("Nexus Mods", h2=True))
        txt = label(t("Persönlicher API-Key (kostenlos, ohne Premium) für Update-Prüfung und Vorschaubilder. "
                    "Liegt nur lokal in {path} (nur für dich lesbar), nie im Repo. Downloads ohne "
                    "Premium: auf Nexus „Vortex“ bzw. „Mod Manager Download“ klicken, paramod übernimmt den "
                    "nxm://-Link (Vortex selbst brauchst du nicht).", path=nx.KEY_FILE),
                    muted=True)
        txt.setWordWrap(True)
        nl.addWidget(txt)
        r = QHBoxLayout()
        r.addWidget(label(t("API-Key")))
        self.key_edit = QLineEdit(nx.get_key() or "")
        self.key_edit.setEchoMode(QLineEdit.Password)
        r.addWidget(self.key_edit, 1)
        r.addWidget(button(t("Key holen"), lambda: pm.open_url(nx.KEY_PAGE)))
        r.addWidget(button(t("Prüfen && speichern"), self._save_key, accent=True))
        nl.addLayout(r)
        r = QHBoxLayout()
        self.nexus_lbl = label("", muted=True)
        r.addWidget(self.nexus_lbl, 1)
        self.btn_nxm = button(t("Als nxm://-Handler eintragen"), self._register_nxm)
        r.addWidget(self.btn_nxm)
        nl.addLayout(r)
        self._update_nexus_card()
        self.chk_adult = QCheckBox(t("Beim Stöbern auch Mods ab 18 zeigen"))
        self.chk_adult.setChecked(bool(settings.get("browse_adult")))
        self.chk_adult.toggled.connect(self._set_adult)
        nl.addWidget(self.chk_adult)
        lay.addWidget(n)

        c2, cl2 = glass_box()
        cl2.addWidget(label("CurseForge", h2=True))
        txt = label(t("Für Stöbern, Downloads und Updates von CurseForge. Den Key gibt's nur per Antrag "
                    "(CurseForge for Studios). Liegt nur lokal in {path} (nur für dich lesbar). "
                    "Ohne Key bleibt CurseForge einfach aus.", path=cf.KEY_FILE), muted=True)
        txt.setWordWrap(True)
        cl2.addWidget(txt)
        r = QHBoxLayout()
        r.addWidget(label(t("API-Key")))
        self.cf_edit = QLineEdit(cf.get_key() or "")
        self.cf_edit.setEchoMode(QLineEdit.Password)
        r.addWidget(self.cf_edit, 1)
        r.addWidget(button(t("Konsole"), lambda: pm.open_url(cf.KEY_PAGE)))
        r.addWidget(button(t("Prüfen && speichern"), self._save_cf_key, accent=True))
        cl2.addLayout(r)
        self.cf_lbl = label("", muted=True)
        cl2.addWidget(self.cf_lbl)
        self._update_cf_card()
        lay.addWidget(c2)

        lg, lgl = glass_box()
        lgl.addWidget(label("Sprache / Language", h2=True))
        r = QHBoxLayout()
        self.lang_combo = GlassCombo()
        for code, name in i18n.LANGUAGES.items():
            self.lang_combo.addItem(t(name) if code == "auto" else name, code)
        self.lang_combo.setCurrentIndex(max(0, self.lang_combo.findData(settings.get("language") or "auto")))
        self.lang_combo.currentIndexChanged.connect(lambda _: self._set_language(self.lang_combo.currentData()))
        r.addWidget(self.lang_combo)
        r.addWidget(label(t("Automatisch = Systemsprache. Wirkt nach einem Neustart von paramod."),
                          muted=True, wrap=True), 1)
        lgl.addLayout(r)
        lay.addWidget(lg)

        a, al = glass_box()
        al.addWidget(label(t("Aussehen"), h2=True))
        al.addWidget(label(t("Design. Wechselt sofort und wird gespeichert."), muted=True, wrap=True))
        tiles = QHBoxLayout()
        tiles.setSpacing(12)
        self.theme_tiles: dict[str, ThemeTile] = {}
        for key, title, desc in (
                ("dark", t("Dunkel"), t("Standard. Dunkler Grund, getöntes Glas mit Lichtbrechung am Rand.")),
                ("clear", t("Klares Glas"), t("Klares Glas, der Rand verbiegt den Hintergrund wie eine Linse.")),
                ("frost", t("Milchglas"), t("Das alte Design bis 0.13, stark weichgezeichnet."))):
            tile = ThemeTile(key, title, desc)
            tile.setChecked(key == glass.theme())
            tile.clicked.connect(lambda _=False, k=key: self._set_theme(k))
            self.theme_tiles[key] = tile
            tiles.addWidget(tile)
        al.addLayout(tiles)
        al.addSpacing(6)
        self.chk_see = QCheckBox(t("Echter Durchblick: Desktop scheint durchs Fenster (braucht Neustart)"))
        self.chk_see.setChecked(self.see_through)
        self.chk_see.toggled.connect(self._set_see_through)
        al.addWidget(self.chk_see)
        txt = label(t("Braucht einen Compositor. Unscharf wird der Desktop dahinter nur unter KDE (X11). "
                  "Unter GNOME ist er dann klar zu sehen, was je nach Hintergrundbild eher Mut erfordert."),
                    muted=True)
        txt.setWordWrap(True)
        al.addWidget(txt)
        lay.addWidget(a)

        fs, fsl = glass_box()
        fsl.addWidget(label(t("Fehlersuche"), h2=True))
        txt = label(t("paramod schreibt mit, was es tut und was schiefgeht: {path} (rotiert bei 1 MB). "
                      "API-Keys, Link-Schlüssel und dein Home-Pfad werden geschwärzt. Für einen Bug-Report "
                      "„Fehlerbericht kopieren“ und ins GitHub-Issue einfügen. Kurz drüberschauen schadet nie.",
                      path=plog.LOG_FILE), muted=True)
        txt.setWordWrap(True)
        txt.setTextInteractionFlags(Qt.TextSelectableByMouse)
        fsl.addWidget(txt)
        r = QHBoxLayout()
        r.addStretch(1)
        r.addWidget(button(t("Log öffnen"), self._open_log))
        r.addWidget(button(t("Log-Ordner öffnen"), lambda: open_path(plog.LOG_DIR)))
        r.addWidget(button(t("Fehlerbericht kopieren"), self._copy_report))
        r.addWidget(button(t("Fehler melden"), self._report_bug, accent=True))
        fsl.addLayout(r)
        lay.addWidget(fs)

        rs, rsl = glass_box()
        rsl.addWidget(label(t("Alles zurücksetzen"), h2=True))
        txt = label(t("Wenn gar nichts mehr geht: alle Mods, Script-Mods, Loader (BepInEx, Configuration "
                      "Manager) und Caches löschen und bei null anfangen. Spielstände bleiben. Du siehst "
                      "vorher genau, was weg wäre."), muted=True)
        txt.setWordWrap(True)
        rsl.addWidget(txt)
        r = QHBoxLayout()
        r.addStretch(1)
        self.btn_reset = prop(button(t("Alles zurücksetzen …"), self.reset_all), danger=True)
        r.addWidget(self.btn_reset)
        rsl.addLayout(r)
        lay.addWidget(rs)

        i, il = glass_box()
        self.detect_lbl = label("", muted=True)
        self.detect_lbl.setWordWrap(True)
        self.detect_lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
        il.addWidget(self.detect_lbl)
        r = QHBoxLayout()
        r.addStretch(1)
        r.addWidget(button(t("Mods-Ordner öffnen"), self.open_mods_dir))
        r.addWidget(button(t("Spielordner öffnen"), self._open_game))
        il.addLayout(r)
        self._update_detect()
        lay.addWidget(i)
        lay.addStretch(1)
        return area

    def _open_log(self) -> None:
        if plog.LOG_FILE.exists():
            pm.open_url(str(plog.LOG_FILE))
        else:
            self.say(t("Noch kein Log da. Offenbar ist noch nichts passiert."))

    def _copy_report(self) -> None:
        copy_report()
        self.say(t("Fehlerbericht ist in der Zwischenablage. Keys sind geschwärzt, kurz drüberschauen schadet trotzdem nicht."))

    def _report_bug(self) -> None:
        report_bug()
        self.say(t("Fehlerbericht ist in der Zwischenablage, GitHub öffnet sich. Einfügen, kurz beschreiben, fertig."))

    def _set_see_through(self, on: bool) -> None:
        state = pm.load_state()
        if on:
            state["settings"]["see_through"] = True
        else:
            state["settings"].pop("see_through", None)
        pm.save_state(state)
        self.say(t("Gemerkt. Wirkt nach einem Neustart von paramod."))

    def _set_theme(self, key: str) -> None:
        for k, tile in self.theme_tiles.items():
            tile.setChecked(k == key)
        if key == glass.theme():
            return
        state = pm.load_state()
        if key == glass.DEFAULT_THEME:
            state["settings"].pop("theme", None)
        else:
            state["settings"]["theme"] = key
        pm.save_state(state)
        apply_theme(key)
        _log.info("Design gewechselt: %s", key)

    def _set_language(self, code: str) -> None:
        state = pm.load_state()
        if code in ("de", "en"):
            state["settings"]["language"] = code
        else:
            state["settings"].pop("language", None)
        pm.save_state(state)
        # Absichtlich zweisprachig: die Oberfläche läuft bis zum Neustart noch in der alten Sprache.
        self.say("Gemerkt, wirkt nach einem Neustart. / Saved, takes effect after a restart.")

    def _save_key(self) -> None:
        key = self.key_edit.text().strip()
        if not key:
            nx.set_key(None)
            self._update_nexus_card()
            self.say(t("Nexus-Key gelöscht."))
            return

        def job():
            user = nx.validate_key(key)
            nx.set_key(key, user)
            return user

        def done(u):
            self._asked -= {n for n, m in self._mods.items() if m["nexus"]}  # jetzt gibt's Nexus-Bilder
            return t("Key passt: {name}, Premium: {prem}.", name=u.get("name"),
                     prem=t("ja") if u.get("is_premium") else t("nein"))
        self._run(t("Prüfe Key bei Nexus …"), job, done=done)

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
            self.say(t("CurseForge-Key gelöscht."))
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
            return t("CurseForge-Key passt. Paralives hat dort die ID {gid}. Ab zum Stöbern.", gid=gid)
        self._run(t("Prüfe Key bei CurseForge …"), job, done=done)

    def _update_cf_card(self) -> None:
        meta = cf._meta()
        if not cf.get_key():
            self.cf_lbl.setText(t("Kein Key gesetzt. CurseForge ist aus."))
        elif meta.get("game_id"):
            self.cf_lbl.setText(t("Key gesetzt und geprüft · Paralives-ID {id}", id=meta["game_id"]))
        else:
            self.cf_lbl.setText(t("Key gesetzt (noch nicht geprüft)"))

    def _update_nexus_card(self) -> None:
        meta = nx._key_meta()
        if nx.get_key():
            who = (t("Angemeldet als {user}", user=meta.get("user")) if meta.get("user")
                   else t("Key gesetzt (noch nicht geprüft)"))
            prem = " · Premium" if meta.get("is_premium") else " · " + t("ohne Premium")
            line1 = who + (prem if meta.get("user") else "")
        else:
            line1 = t("Kein Key gesetzt.")
        h = nx.nxm_handler()
        ok = h == nx.NXM_DESKTOP
        line2 = t("nxm://-Links: ") + ("paramod ✓" if ok else (t("gehen an {h}", h=h) if h else t("kein Programm eingetragen")))
        self.nexus_lbl.setText(f"{line1}\n{line2}")
        self.btn_nxm.setText(t("Neu eintragen") if ok else t("Als nxm://-Handler eintragen"))

    def _pick_dir(self, edit: QLineEdit) -> None:
        d = QFileDialog.getExistingDirectory(self, t("Ordner wählen"), edit.text() or str(Path.home()))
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
        self.say(t("Gespeichert."))

    def _update_detect(self) -> None:
        libs = "\n".join(f"    {p}" for p in pm.steam_libraries()) or "    " + t("(keine gefunden)")
        self.detect_lbl.setText(t("Erkannt:\n  Mods-Ordner: {mods}\n  Spielordner: {game}\n"
                                  "  Steam-Bibliotheken:\n{libs}\n  paramod-Daten: {data}\n  Bilder-Cache: {cache}",
                                  mods=pm.find_mods_dir() or "—", game=pm.find_game_dir() or "—", libs=libs,
                                  data=pm.STATE_DIR, cache=pv.CACHE_DIR))

    def _open_game(self) -> None:
        gd = pm.find_game_dir()
        if gd:
            open_path(gd)

    # ------------------------------------------------------------------ Hintergrund-Jobs
    def _progress(self, d: int, total: int) -> None:
        self.bridge.progress.emit(d, total)  # aus dem Worker-Thread, Qt reicht es sicher weiter

    def _on_progress(self, d: int, total: int) -> None:
        if total:
            self.progress.setRange(0, total)
            self.progress.setValue(d)
        e = self._active_dl
        if e:
            e["d"], e["t"] = d, total
            # Download fertig = jetzt wird entpackt/installiert. Lokale Dateien laden gar nicht erst.
            e["state"] = "install" if e["local"] or (total and d >= total) else "download"
            self.dl_list.viewport().update()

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
        # Nächsten Download erst nach dem Event-Loop-Durchlauf, damit die Meldung/Box hier zuerst kommt.
        QTimer.singleShot(0, self._pump_downloads)
        if error is None:
            self.say(done(result) if done else t("Fertig."))
            self.refresh()
            self._update_nexus_card()
        else:
            self.refresh()
            if on_error and on_error(error):
                pass
            elif isinstance(error, pm.InstallCancelled):  # nach Warnung abgebrochen: kein Fehler-Popup
                self.say(str(error))
            else:
                self.say(t("Fehler: {e}", e=error))
                if plog.is_unexpected(error):  # echter Bug: mit Log-Pfad und Bug-Report-Knöpfen
                    bug_box(self, t("Hat nicht geklappt"), f"{type(error).__name__}: {error}")
                else:
                    QMessageBox.critical(self, t("Hat nicht geklappt"), str(error))
        self._active_dl = None
        self._refresh_downloads()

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
                self.say(t("nxm-Weiterleitung aus: {e}", e=server.errorString()))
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
            self._bring_to_front()
            self.add_nxm(arg.strip())
        elif cmd == "show" and arg and arg != pm.__version__ and not self._busy and not self._queued():
            # paramod wurde aktualisiert, aber die alte Version läuft noch: Platz machen, statt
            # dass der Neustart wieder die alte Oberfläche nach vorn holt.
            sock.write(b"restart\n")
            sock.flush()
            sock.disconnectFromServer()
            QTimer.singleShot(0, QApplication.instance().quit)
            return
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

    def add_nxm(self, url: str) -> None:
        """nxm-Link vom Browser: ab in die Download-Warteschlange, einer nach dem anderen."""
        try:
            link = nx.parse_nxm(url)
        except pm.ParamodError as e:
            nx.log("Nexus-Link unbrauchbar", str(e), error=True)
            entry = self.enqueue(t("Nexus-Link unbrauchbar"), "Nexus", None)
            entry.update(state="error", msg=str(e), finished=time.time())
            self._dl_alert = True
            self._refresh_downloads()
            self.say(t("Fehler: {e}", e=e))
            return

        def job():
            nx.log("Link erhalten", url.split("?")[0])
            try:
                name = nx.handle_nxm(url, self._progress)
            except Exception as e:  # noqa: BLE001
                nx.log("Nexus-Download fehlgeschlagen", f"{type(e).__name__}: {e}", error=True)
                raise
            nx.log("Mod installiert", name)
            return name

        def done(name):
            entry["title"] = name  # statt „Nexus-Mod 123“ jetzt der echte Name
            return t("„{name}“ von Nexus installiert. Nächste?", name=name)
        entry = self.enqueue(t("Nexus-Mod {id}", id=link["mod_id"]), "Nexus", job, done=done)

    def remember_geometry(self) -> None:
        if not self._geometry_saved:
            self._geometry_saved = True
            save_window_geometry(self)

    def closeEvent(self, event) -> None:  # noqa: N802
        self.remember_geometry()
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


_QT_LEVELS = {QtMsgType.QtWarningMsg: 30, QtMsgType.QtCriticalMsg: 40, QtMsgType.QtFatalMsg: 50}


def _qt_message(mode, context, message) -> None:
    """Qt-Warnungen ins Log statt nur auf ein stderr, das beim Start per .desktop niemand sieht."""
    level = _QT_LEVELS.get(mode)
    if level:
        _log.log(level, "Qt: %s", message)


def _install_gui_excepthook(app: QApplication) -> None:
    """Unbehandelte Fehler in Slots/Callbacks: ins Log (macht plog) UND sichtbar melden, statt still weiter."""
    plog.install_hooks()
    prev = sys.excepthook
    showing = [False]

    def hook(exc_type, exc, tb):
        prev(exc_type, exc, tb)  # loggt samt Traceback
        if issubclass(exc_type, KeyboardInterrupt) or showing[0]:
            return
        if QThread.currentThread() != app.thread():
            return  # Dialoge nur aus dem GUI-Thread, geloggt ist es trotzdem

        def show():
            showing[0] = True
            try:
                bug_box(app.activeWindow(), t("Hat nicht geklappt"), f"{exc_type.__name__}: {exc}")
            finally:
                showing[0] = False
        QTimer.singleShot(0, show)
    sys.excepthook = hook


def apply_theme(key: str | None) -> None:
    """Design setzen und sofort überall neu malen (Stylesheet, Hintergründe, Linsen-Caches)."""
    glass.set_theme(key)
    app = QApplication.instance()
    if app is None:
        return
    app.setStyleSheet(style_for())
    for w in app.allWidgets():
        if isinstance(w, Backdrop):
            w.invalidate()
    for w in app.topLevelWidgets():
        w.update()


_control_glass: glass.ControlGlass | None = None


def install_glass(app: QApplication, key: str | None) -> None:
    """Design aus den Einstellungen übernehmen und die Linse unter Knöpfen/Feldern einschalten."""
    global _control_glass
    glass.set_theme(key)
    app.setStyleSheet(style_for())
    if _control_glass is None:
        _control_glass = glass.ControlGlass(app)
        app.installEventFilter(_control_glass)


def main() -> None:
    plog.setup("gui", pm.__version__)
    reply = pm.gui_request(f"show {pm.__version__}", timeout=2)
    if reply == "ok":
        return  # läuft schon: das vorhandene Fenster nach vorn, keine zweite Instanz
    if reply == "restart":  # alte Version hat sich beendet, kurz warten, bis ihr Socket weg ist
        for _ in range(30):
            if pm.gui_request("ping", timeout=0.5) is None:
                break
            time.sleep(0.1)
    os.environ.setdefault("QT_ENABLE_HIGHDPI_SCALING", "1")
    app = QApplication.instance() or QApplication(sys.argv[:1])
    app.setApplicationName("paramod")
    app.setDesktopFileName("paramod")
    app.setStyle("Fusion")
    settings = pm.load_state()["settings"]
    install_glass(app, settings.get("theme"))
    i18n.set_lang(settings.get("language"))
    app.setWindowIcon(QIcon.fromTheme("applications-games"))
    qInstallMessageHandler(_qt_message)
    _install_gui_excepthook(app)
    import PySide6
    from PySide6.QtCore import qVersion
    _log.info("Qt-Oberfläche: PySide6 %s, Qt %s, Plattform %s", PySide6.__version__, qVersion(),
              QGuiApplication.platformName())
    win = MainWindow()
    load_window_geometry(win)
    app.aboutToQuit.connect(win.remember_geometry)  # quit() über den Socket umgeht closeEvent
    win.show()
    if win.see_through:
        _kde_blur(win)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
