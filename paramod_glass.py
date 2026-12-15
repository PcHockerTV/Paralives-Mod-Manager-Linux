"""Glas für die Qt-Oberfläche: Hintergrund, Glasflächen und die eingebackene Lichtbrechung.

Drei Designs (Einstellung `theme` in state.json):
- "dark"  (Standard): fast schwarzer Grund, satte Farbflecken, dunkel getöntes Glas mit Linsenrand.
- "clear": klares Glas, der Rand verbiegt den Hintergrund wie eine Linse.
- "frost": das alte Milchglas bis 0.13 (weichgezeichneter Ausschnitt, keine Brechung).

Echte Brechung live (Shader pro Frame) gibt es in Qt Widgets nicht ohne OpenGL-Umbau. Stattdessen wird
die Linse wie im BeamNG-Mod-Manager einmal pro Größe/Position „eingebacken“: Der Rand einer Glasfläche
wird Ring für Ring nach außen verschoben aus dem scharfen Hintergrund gezeichnet (gerade Kanten = Streifen
verschieben, Ecken = radial skalieren), mit leichtem Farbsaum (Rot bricht weniger als Blau). Das sind ein
paar hundert QPainter-Aufrufe pro Fläche statt Millionen Pixel-Rechnungen in Python, läuft also auch
ohne numpy und ohne GPU flott (1–3 ms pro Fläche, gemessen offscreen). Gebacken wird neu, sobald sich
Größe oder Lage ändern; der Hintergrund selbst erst 150 ms nach dem letzten Größe-Ziehen.
"""
from __future__ import annotations

import math
import weakref

from PySide6.QtCore import QEvent, QObject, QPoint, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import (QBrush, QColor, QConicalGradient, QImage, QLinearGradient, QPainter, QPainterPath,
                           QPen, QPixmap, QRadialGradient, QTransform)
from PySide6.QtWidgets import QFrame, QWidget

THEMES = ("dark", "clear", "frost")
DEFAULT_THEME = "dark"
RADIUS = 20

_theme = DEFAULT_THEME
_gen = 0  # zählt bei jedem Designwechsel hoch, damit alle Caches wissen, dass sie alt sind


def theme() -> str:
    return _theme


def set_theme(name: str | None) -> str:
    global _theme, _gen
    _theme = name if name in THEMES else DEFAULT_THEME
    _gen += 1
    return _theme


def lens_on() -> bool:
    """Brechung und neue Glas-Optik nur in "dark" und "clear"; "frost" bleibt wie früher."""
    return _theme != "frost"


# =========================================================================== Hintergrund

# Gleiche Anordnung wie im BeamNG-Manager: orange oben rechts, blau unten links, grün rechts unten.
_LAYOUT = ((lambda w, h: (w * 0.92 - 210, 130), 210),
           (lambda w, h: (180, h - 100), 260),
           (lambda w, h: (w - 90, h * 0.9 - 150), 150))
PALETTES = {
    "dark": {"base": ((17, 19, 29), (4, 5, 9)),
             "blobs": (((214, 84, 52), 0.50), ((52, 86, 214), 0.52), ((26, 170, 130), 0.34)),
             "grid": 0.05},
    "clear": {"base": ((29, 37, 80), (13, 16, 32)),
              "blobs": (((255, 122, 89), 0.62), ((79, 124, 255), 0.62), ((47, 211, 166), 0.42)),
              "grid": 0.07},
}
_BLUR = 70  # wie weich die Farbflecken auslaufen
# altes Milchglas-Design
FROST_BLOBS = ((0.12, 0.10, 0.55, (79, 124, 255)), (0.88, 0.18, 0.50, (162, 91, 255)),
               (0.70, 0.92, 0.60, (46, 197, 182)), (0.10, 0.85, 0.45, (255, 111, 174)),
               (0.48, 0.45, 0.35, (255, 186, 92)))


def paint_background(p: QPainter, name: str, w: float, h: float, alpha: float = 1.0,
                     fill: QRectF | None = None) -> None:
    """Hintergrund eines Designs für ein Fenster der Größe w x h malen. Auch für die kleinen Vorschauen in den
    Einstellungen. fill: zu füllende Fläche, falls größer als das Fenster (Rand für die Linse)."""
    fill = fill or QRectF(0, 0, w, h)
    if name == "frost":
        base = QLinearGradient(0, 0, w, h)
        base.setColorAt(0, QColor(14, 17, 34, int(255 * alpha)))
        base.setColorAt(1, QColor(26, 16, 44, int(255 * alpha)))
        p.fillRect(fill, base)
        for x, y, r, (cr, cg, cb) in FROST_BLOBS:
            g = QRadialGradient(x * w, y * h, r * max(w, h))
            g.setColorAt(0, QColor(cr, cg, cb, 150 if alpha < 1 else 170))
            g.setColorAt(1, QColor(cr, cg, cb, 0))
            p.fillRect(fill, g)
        return
    pal = PALETTES[name]
    scale = min(1.0, max(w, h) / 1100)  # Vorschau-Kacheln: Flecken mitverkleinern
    base = QRadialGradient(w * 0.2, h * 0.1, math.hypot(w * 0.8, h * 0.9) * 0.6)
    (r0, g0, b0), (r1, g1, b1) = pal["base"]
    base.setColorAt(0, QColor(r0, g0, b0, int(255 * alpha)))
    base.setColorAt(1, QColor(r1, g1, b1, int(255 * alpha)))
    p.fillRect(fill, base)
    for (pos, rad), ((cr, cg, cb), a) in zip(_LAYOUT, pal["blobs"]):
        if scale < 1:
            cx, cy = pos(w / scale, h / scale)
            cx, cy, rad = cx * scale, cy * scale, rad * scale
        else:
            cx, cy = pos(w, h)
        blur = _BLUR * scale
        outer = rad + blur * 1.3
        g = QRadialGradient(cx, cy, outer)
        g.setColorAt(0, QColor(cr, cg, cb, int(255 * a)))
        g.setColorAt(max(0.0, (rad - blur * 0.7) / outer), QColor(cr, cg, cb, int(255 * a * 0.92)))
        g.setColorAt(rad / outer, QColor(cr, cg, cb, int(255 * a * 0.5)))
        g.setColorAt(1, QColor(cr, cg, cb, 0))
        p.fillRect(fill, g)
    # Bögen mit Rille und Lichtlinie: Ohne klare Linien sieht man keine Brechung (weiche Flecken sehen
    # verbogen genauso aus wie vorher).
    grid = pal["grid"]
    cx, cy = -w * 0.25, h * 1.35
    far = math.hypot(w - cx, cy)
    step = 70 * max(scale, 0.35)
    rr = math.hypot(w * 0.2, h * 0.5)
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(Qt.NoBrush)
    while rr < far:
        for width, a in ((22, grid * 0.8), (14, grid * 1.4), (8, grid * 2.6)):  # Rille mit weichem Schatten
            p.setPen(QPen(QColor(0, 0, 0, int(255 * a)), width * max(scale, 0.35)))
            p.drawEllipse(QPointF(cx, cy), rr, rr)
        p.setPen(QPen(QColor(200, 230, 255, int(255 * grid * 2.2)), 1.3))
        p.drawEllipse(QPointF(cx, cy), rr + 5 * max(scale, 0.35), rr + 5 * max(scale, 0.35))
        rr += step
    p.restore()


class Backdrop(QWidget):
    """Fensterhintergrund. Liefert den scharfen Hintergrund (für die Linse) und für "frost" die
    weichgezeichnete Fassung, aus der das Milchglas ausgeschnitten wird."""

    BLOBS = FROST_BLOBS  # alte Konstante, falls jemand sie noch sucht

    def __init__(self, see_through: bool = False) -> None:
        super().__init__()
        self.see_through = see_through
        self._key: tuple | None = None
        self._img: QImage | None = None      # scharf, in Gerätepixeln, ohne DPR (für Linsen-Pinsel)
        self._sharp: QPixmap | None = None
        self._blur: QPixmap | None = None
        self._chan: tuple[QImage, QImage, QImage] | None = None
        self.version = 0
        # Neu malen kostet bei HiDPI spürbar: beim Größe-Ziehen erst 150 ms nach dem letzten Schritt.
        self._resize_timer = QTimer(self, singleShot=True, interval=150, timeout=self.update)

    def resizeEvent(self, e) -> None:  # noqa: N802
        if self._img is not None:
            self._resize_timer.start()
        super().resizeEvent(e)

    def dpr(self) -> float:
        return max(1.0, self.devicePixelRatioF())

    def _ensure(self) -> None:
        dpr = self.dpr()
        key = (self.width(), self.height(), dpr, _gen, self.see_through)
        if key == self._key:
            return
        if self._key is not None and self._key[2:] == key[2:] and self._resize_timer.isActive():
            return  # mitten im Ziehen am Fensterrand: altes Bild gestreckt weiterverwenden
        self._key = key
        self.version += 1
        w, h = max(self.width(), 1), max(self.height(), 1)
        W, H, pad = max(1, round(w * dpr)), max(1, round(h * dpr)), self.pad()
        # Für die Linse mit Rand drumherum: Flächen am Fensterrand holen sich sonst „Licht“ von außerhalb
        # des Bildes, und das wäre schwarz.
        big = QImage(W + 2 * pad, H + 2 * pad, QImage.Format_ARGB32_Premultiplied)
        big.fill(Qt.transparent)
        p = QPainter(big)
        p.setRenderHint(QPainter.Antialiasing)
        p.translate(pad, pad)
        p.scale(dpr, dpr)
        m = pad / dpr
        paint_background(p, _theme, w, h, 150 / 255 if self.see_through else 1.0, QRectF(-m, -m, w + 2 * m, h + 2 * m))
        p.end()
        self._img = big
        self._chan = None
        img = big.copy(pad, pad, W, H)
        pix = QPixmap.fromImage(img)
        pix.setDevicePixelRatio(dpr)
        self._sharp = pix
        # Billige, aber hübsche Unschärfe: stark verkleinern, glatt wieder hochskalieren (zweimal).
        small = img.scaled(max(img.width() // 28, 1), max(img.height() // 28, 1), Qt.IgnoreAspectRatio,
                           Qt.SmoothTransformation)
        mid = small.scaled(max(img.width() // 6, 1), max(img.height() // 6, 1), Qt.IgnoreAspectRatio,
                           Qt.SmoothTransformation)
        blur = QPixmap.fromImage(mid.scaled(img.width(), img.height(), Qt.IgnoreAspectRatio,
                                            Qt.SmoothTransformation))
        blur.setDevicePixelRatio(dpr)
        self._blur = blur

    def pad(self) -> int:
        """Rand des Linsen-Bilds in Gerätepixeln (größer als die stärkste Verschiebung)."""
        return round(110 * self.dpr())

    def blurred(self) -> QPixmap:
        self._ensure()
        return self._blur

    def sharp(self) -> QPixmap:
        self._ensure()
        return self._sharp

    def image(self) -> QImage:
        """Scharfer Hintergrund mit Rand (siehe pad()), in Gerätepixeln."""
        self._ensure()
        return self._img

    def channels(self) -> tuple[QImage, QImage, QImage]:
        """Rot-, Grün- und Blauanteil als eigene Bilder (für den Farbsaum der Linse)."""
        self._ensure()
        if self._chan is None:
            out = []
            for col in (QColor(255, 0, 0), QColor(0, 255, 0), QColor(0, 0, 255)):
                c = self._img.copy()
                p = QPainter(c)
                p.setCompositionMode(QPainter.CompositionMode_Multiply)
                p.fillRect(c.rect(), col)
                p.end()
                out.append(c)
            self._chan = tuple(out)
        return self._chan

    def invalidate(self) -> None:
        self._key = None
        self.update()

    def paintEvent(self, e) -> None:  # noqa: N802
        p = QPainter(self)
        p.setCompositionMode(QPainter.CompositionMode_Source)
        pix = self.sharp()
        if pix.deviceIndependentSize().toSize() == self.size():
            p.drawPixmap(0, 0, pix)
        else:
            p.drawPixmap(self.rect(), pix)


def backdrop_of(w: QWidget | None) -> Backdrop | None:
    while w is not None and not isinstance(w, Backdrop):
        w = w.parentWidget()
    return w


# =========================================================================== Linse

BEVEL = 18           # Breite des gewölbten Rands großer Flächen (schmal, sonst wirkt es kaputt)
STRENGTH = 0.9
SMALL_MAX = 64       # bis zu dieser Höhe gilt eine Fläche als Knopf/Leiste: ganz gewölbt wie ein Glasstab
CHROMA_MAX = 2.5     # Farbsaum höchstens so viele Pixel breit, sonst sieht es nach kaputtem Monitor aus
SMALL_STRENGTH = 1.6
CHROMA = (0.88, 1.0, 1.14)  # Rot bricht weniger als Blau


def _brush(img: QImage, dx: float, dy: float, scale: float = 1.0, cx: float = 0, cy: float = 0) -> QBrush:
    """Pinsel aus dem Hintergrund, so verschoben (und um (cx, cy) skaliert), dass Zielpunkt P die Stelle
    C + (P - C) * scale + (dx, dy) des Hintergrunds zeigt. Alles in Gerätepixeln."""
    b = QBrush(img)
    if scale == 1.0:
        b.setTransform(QTransform.fromTranslate(-dx, -dy))
    else:
        b.setTransform(QTransform().translate(cx, cy).scale(1 / scale, 1 / scale).translate(-cx - dx, -cy - dy))
    return b


def bake_lens(bd: Backdrop, off: QPointF, w: float, h: float, radius: float) -> QPixmap:
    """Hintergrund hinter einer Fläche (w x h an off im Backdrop) mit Linsenrand als Pixmap."""
    dpr = bd.dpr()
    W, H = max(1, round(w * dpr)), max(1, round(h * dpr))
    out = QImage(W, H, QImage.Format_ARGB32_Premultiplied)
    out.fill(Qt.transparent)
    src = bd.image()
    ox, oy = off.x() * dpr + bd.pad(), off.y() * dpr + bd.pad()
    rad = min(radius, w / 2, h / 2) * dpr
    # Glasstab nur bei echten Pillen (Knöpfe, Felder). Leisten mit kleinerem Eckenradius bekommen den
    # normalen schmalen Rand, sonst leuchten ihre geraden Enden wie Neonröhren.
    small = min(w, h) <= SMALL_MAX and radius >= min(w, h) / 2 - 3
    bevel = (min(w, h) * 0.5 if small else min(BEVEL, min(w, h) * 0.5)) * dpr
    strength = SMALL_STRENGTH if small else STRENGTH
    p = QPainter(out)
    p.drawImage(0, 0, src, round(ox), round(oy), W, H)  # Inneres: unverändert durchscheinen
    p.setPen(Qt.NoPen)
    chans = None
    step = max(1, round(dpr))  # Ringbreite: ein logischer Pixel
    d = 0
    while d < bevel:
        k = 1 - (d + step / 2) / bevel
        amt = bevel * strength * (k * k if small else k * k * k)
        if amt < 0.35 * dpr:
            break  # weiter innen verschiebt sich praktisch nichts mehr
        colour = amt * (CHROMA[2] - 1) >= 0.5 and not bd.see_through
        if colour and chans is None:
            chans = bd.channels()
        layers = tuple(zip(CHROMA, chans)) if colour else ((1.0, src),)
        cr = rad - d  # Eckenradius dieses Rings
        straight_x0 = max(rad, d)
        straight_y0 = max(rad, d)
        segs = []  # (Pfad oder Rechteck, Funktion f -> Pinsel)
        # gerade Kanten: oben, unten, links, rechts (Normale zeigt nach außen, Linse holt von weiter außen)
        if W - 2 * straight_x0 > 0:
            segs.append((QRectF(straight_x0, d, W - 2 * straight_x0, step), 0, -1))
            segs.append((QRectF(straight_x0, H - d - step, W - 2 * straight_x0, step), 0, 1))
        top = straight_y0 if cr > 0 else d + step
        if H - 2 * top > 0:
            segs.append((QRectF(d, top, step, H - top - top), -1, 0))
            segs.append((QRectF(W - d - step, top, step, H - top - top), 1, 0))
        corners = []
        if cr > 0:
            ro, ri = cr + 0.4, max(cr - step, 0)
            mid = max(cr - step / 2, 0.5)
            for (ccx, ccy, a0) in ((rad, rad, 90), (W - rad, rad, 0), (W - rad, H - rad, 270), (rad, H - rad, 180)):
                path = QPainterPath()
                path.arcMoveTo(QRectF(ccx - ro, ccy - ro, 2 * ro, 2 * ro), a0)
                path.arcTo(QRectF(ccx - ro, ccy - ro, 2 * ro, 2 * ro), a0, 90)
                path.arcTo(QRectF(ccx - ri, ccy - ri, 2 * ri, 2 * ri), a0 + 90, -90)
                path.closeSubpath()
                corners.append((path, ccx, ccy, mid))
        for i, (f, img) in enumerate(layers):
            p.setCompositionMode(QPainter.CompositionMode_Source if i == 0 else QPainter.CompositionMode_Plus)
            a = amt + max(-CHROMA_MAX * dpr, min(CHROMA_MAX * dpr, amt * (f - 1)))
            for rect, nx, ny in segs:
                p.fillRect(rect, _brush(img, ox + nx * a, oy + ny * a))
            for path, ccx, ccy, mid in corners:
                p.fillPath(path, _brush(img, ox, oy, (mid + a) / mid, ccx, ccy))
        d += step
    p.end()
    pix = QPixmap.fromImage(out)
    pix.setDevicePixelRatio(dpr)
    return pix


_caches: "weakref.WeakKeyDictionary" = weakref.WeakKeyDictionary()


def lens_for(w: QWidget, bd: Backdrop, off: QPoint, radius: float) -> QPixmap:
    """Gecachte Linse für ein Widget. Backen kostet ein bis drei Millisekunden, deshalb wird beim Scrollen
    einfach neu gebacken, ohne Verzögerung (kein sichtbares „Nachploppen“)."""
    key = (w.width(), w.height(), off.x(), off.y(), round(radius), bd.version, _gen)
    cached = _caches.get(w)
    if cached and cached[0] == key:
        return cached[1]
    pix = bake_lens(bd, QPointF(off), w.width(), w.height(), radius)
    _caches[w] = (key, pix)
    return pix


# =========================================================================== Glasfläche malen

def _overlay(p: QPainter, path: QPainterPath, w: float, h: float, strength: float = 1.0) -> None:
    """Tönung und schräger Schimmer über der Linse."""
    if _theme == "dark":
        p.fillPath(path, QColor(6, 7, 12, int(128 * strength)))
        s0, s1 = 0.07, 0.025
    else:
        p.fillPath(path, QColor(10, 14, 32, int(41 * strength)))
        s0, s1 = 0.12, 0.04
    sheen = QLinearGradient(0, 0, w, h if w < 2 * h else w)  # 135°, bei breiten Flächen flacher
    sheen.setColorAt(0, QColor(255, 255, 255, int(255 * s0)))
    sheen.setColorAt(0.4, QColor(255, 255, 255, 0))
    sheen.setColorAt(1, QColor(255, 255, 255, int(255 * s1)))
    p.fillPath(path, sheen)


def rim_pen(r: QRectF, bright: float = 1.0, width: float = 1.2) -> QPen:
    """Lichtkante: hell oben links (Licht fällt von dort ein), schwächer gegenüber unten rechts,
    an den Seiten fast nichts. So sieht der Rand nach gewölbtem Glas aus statt nach Strich."""
    g = QConicalGradient(r.center(), 0)
    clear = _theme == "clear"
    lo, hi, mid = (0.16, 0.75, 0.42) if clear else (0.09, 0.48, 0.26)
    for pos, a in ((0.0, lo), (0.13, mid * 0.8), (0.30, hi), (0.45, mid), (0.62, lo * 0.8),
                   (0.80, mid * 0.75), (0.92, lo), (1.0, lo)):
        g.setColorAt(pos, QColor(255, 255, 255, int(255 * min(1.0, a * bright))))
    return QPen(QBrush(g), width)


def paint_glass(p: QPainter, w: QWidget, radius: float, tint: int, bd: Backdrop | None,
                off: QPoint | None, base: QColor | None = None) -> None:
    """Glasfläche malen. "frost": Milchglas wie bisher. Sonst: scharfer Hintergrund mit Linsenrand,
    Tönung, Schimmer und Lichtkante. base: deckende Grundfarbe darunter (Popups über dem Fensterrand)."""
    p.setRenderHint(QPainter.Antialiasing)
    r = QRectF(w.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
    path = QPainterPath()
    path.addRoundedRect(r, radius, radius)
    if not lens_on():
        p.save()
        p.setClipPath(path)
        if base is not None:
            p.fillPath(path, base)
        if bd is not None and off is not None:
            p.drawPixmap(QPointF(0, 0), bd.blurred(), QRectF(off.x() * bd.dpr(), off.y() * bd.dpr(),
                                                            w.width() * bd.dpr(), w.height() * bd.dpr()))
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
        return
    p.save()
    p.setClipPath(path)
    if base is not None:
        p.fillPath(path, base)
    if bd is not None and off is not None:
        p.drawPixmap(0, 0, lens_for(w, bd, off, radius))
    # kleine Flächen (Tab-Leiste, Werkzeugleiste) etwas weniger dunkel, sonst wirken sie wie Löcher
    _overlay(p, path, r.width(), r.height(), 1.0 if tint >= 20 else 0.8)
    if base is not None:  # Popups liegen über Inhalt: etwas dunkler, damit die Einträge lesbar bleiben
        p.fillPath(path, QColor(8, 9, 14, 110))
    p.restore()
    p.setPen(rim_pen(r))
    p.drawPath(path)
    # zweite, ganz feine Kante innen: gibt dem Rand Dicke
    inner = QPainterPath()
    inner.addRoundedRect(r.adjusted(1.5, 1.5, -1.5, -1.5), max(radius - 1.5, 0), max(radius - 1.5, 0))
    p.setPen(rim_pen(r, 0.35, 1.0))
    p.drawPath(inner)


class Glass(QFrame):
    """Glasfläche. Malt sich je nach Design als Milchglas oder als getöntes Glas mit Linsenrand."""

    def __init__(self, radius: int = RADIUS, tint: int = 22, shadow: bool = False) -> None:
        super().__init__()
        self.radius, self.tint = radius, tint
        self.setAttribute(Qt.WA_TranslucentBackground)
        # Früher mit QGraphicsDropShadowEffect: der wurde an den unteren runden Ecken vom Layout bzw.
        # Scrollbereich abgeschnitten und sah wie ein schmutziger Rand aus. Glas braucht keinen Schatten,
        # der Lichtrand trennt die Fläche schon. shadow bleibt nur als Parameter für alte Aufrufe.

    def _backdrop(self) -> Backdrop | None:
        return backdrop_of(self.parentWidget())

    def paintEvent(self, e) -> None:  # noqa: N802
        p = QPainter(self)
        bd = self._backdrop()
        paint_glass(p, self, self.radius, self.tint, bd, self.mapTo(bd, QPoint(0, 0)) if bd else None)


# =========================================================================== Knöpfe & Felder

def control_radius(w: QWidget) -> float:
    return min(w.height() / 2, 17)


class ControlGlass(QObject):
    """App-weiter Filter: malt unter Knöpfe, Eingabefelder und Dropdowns die eingebackene Linse,
    bevor Qt (Stylesheet) Rand und Text darüber malt. So bleiben alle bestehenden Knöpfe, wie sie sind."""

    def eventFilter(self, obj, e) -> bool:  # noqa: N802
        if e.type() != QEvent.Paint or not lens_on():
            return False
        from PySide6.QtWidgets import QComboBox, QLineEdit, QPushButton
        if not isinstance(obj, (QPushButton, QLineEdit, QComboBox)):
            return False
        if obj.property("tab") or obj.property("nolens") or not obj.isEnabled() and isinstance(obj, QPushButton):
            return False
        if isinstance(obj, QLineEdit) and isinstance(obj.parentWidget(), QComboBox):
            return False
        bd = backdrop_of(obj.parentWidget())
        if bd is None or obj.width() < 8 or obj.height() < 8:
            return False
        rad = control_radius(obj)
        p = QPainter(obj)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(obj.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = QPainterPath()
        path.addRoundedRect(r, rad, rad)
        p.setClipPath(path)
        off = obj.mapTo(bd, QPoint(0, 0))
        p.drawPixmap(0, 0, lens_for(obj, bd, off, rad))
        dark = _theme == "dark"
        if isinstance(obj, QPushButton):
            p.fillPath(path, QColor(6, 7, 12, 115) if dark else QColor(10, 14, 32, 26))
        else:  # Felder dunkler, damit Text gut lesbar bleibt
            p.fillPath(path, QColor(4, 5, 9, 165) if dark else QColor(8, 10, 24, 110))
        p.end()
        return False  # Qt malt Rand, Verlauf und Text darüber


# =========================================================================== Karten in Listen

def paint_card(p: QPainter, r: QRectF, radius: float, sel: bool = False, hover: bool = False) -> None:
    """Eintrag in einer Liste (Mods, Stöbern, Downloads). Die scrollen, deshalb keine Linse pro Eintrag
    (wie „Fast-Glas“ im BeamNG-Manager): die Glasfläche dahinter scheint durch, dazu Lichtkante."""
    path = QPainterPath()
    path.addRoundedRect(r, radius, radius)
    if not lens_on():
        p.fillPath(path, QColor(255, 255, 255, 46 if sel else 24 if hover else 13))
        p.setPen(QPen(QColor(150, 178, 255, 200) if sel else QColor(255, 255, 255, 32), 1))
        p.drawPath(path)
        return
    dark = _theme == "dark"
    if sel:
        p.fillPath(path, QColor(124, 156, 255, 52))
    else:
        p.fillPath(path, QColor(255, 255, 255, (22 if hover else 9) if dark else (34 if hover else 18)))
    g = QLinearGradient(r.topLeft(), QPointF(r.left(), r.top() + min(r.height(), 60)))
    g.setColorAt(0, QColor(255, 255, 255, 16 if dark else 26))
    g.setColorAt(1, QColor(255, 255, 255, 0))
    p.fillPath(path, g)
    if sel:
        p.setPen(QPen(QColor(150, 178, 255, 210), 1.2))
    else:
        p.setPen(rim_pen(r, 0.75 if dark else 0.7, 1.0))
    p.drawPath(path)
