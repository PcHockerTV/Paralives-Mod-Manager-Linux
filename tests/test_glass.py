"""Glas/Linse: läuft nur, wenn PySide6 da ist (der Kern-Test braucht es nicht)."""
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtCore import QPointF
    from PySide6.QtWidgets import QApplication
    import paramod_glass as glass
except ImportError:  # pragma: no cover
    glass = None


@unittest.skipIf(glass is None, "PySide6 fehlt")
class LensTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def tearDown(self):
        glass.set_theme(None)

    def test_themes(self):
        self.assertEqual(glass.set_theme("quatsch"), glass.DEFAULT_THEME)
        self.assertEqual(glass.set_theme("frost"), "frost")
        self.assertFalse(glass.lens_on())

    def test_lens_bends_edge_only(self):
        for name in ("dark", "clear"):
            glass.set_theme(name)
            bd = glass.Backdrop()
            bd.resize(800, 600)
            off = QPointF(100, 120)
            pix = glass.bake_lens(bd, off, 400, 300, 20).toImage()
            self.assertEqual((pix.width(), pix.height()), (400, 300))
            sharp = bd.sharp().toImage()
            # Mitte: unverändert durchscheinend
            self.assertEqual(pix.pixel(200, 150), sharp.pixel(300, 270))
            # Rand: irgendwo verschoben (Bögen im Hintergrund sorgen für Unterschiede)
            diff = sum(pix.pixel(x, 1) != sharp.pixel(100 + x, 121) for x in range(30, 370))
            self.assertGreater(diff, 20)
            # nirgends schwarze Löcher, auch nicht am Fensterrand
            edge = glass.bake_lens(bd, QPointF(0, 0), 120, 34, 17).toImage()
            self.assertTrue(all(edge.pixelColor(x, 0).alpha() == 255 for x in range(17, 103)))


if __name__ == "__main__":
    unittest.main()
