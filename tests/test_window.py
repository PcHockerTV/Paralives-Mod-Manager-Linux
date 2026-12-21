"""Fenstergröße merken: läuft nur, wenn PySide6 da ist."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtWidgets import QApplication, QMainWindow
    import paramod_qt as gui
except ImportError:  # pragma: no cover
    gui = None


@unittest.skipIf(gui is None, "PySide6 fehlt")
class WindowGeometryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self._old = gui.WINDOW_FILE
        gui.WINDOW_FILE = Path(self.tmp.name) / "sub" / "window.json"

    def tearDown(self):
        gui.WINDOW_FILE = self._old
        self.tmp.cleanup()

    def test_roundtrip(self):
        a = QMainWindow()
        a.resize(700, 500)
        a.show()
        gui.save_window_geometry(a)
        self.assertTrue(gui.WINDOW_FILE.is_file())
        b = QMainWindow()
        b.resize(400, 300)
        self.assertTrue(gui.load_window_geometry(b))
        self.assertEqual((b.width(), b.height()), (700, 500))
        a.close()

    def test_missing_or_broken_file(self):
        w = QMainWindow()
        w.resize(500, 400)
        self.assertFalse(gui.load_window_geometry(w))
        gui.WINDOW_FILE.parent.mkdir(parents=True)
        gui.WINDOW_FILE.write_text("{kaputt")
        self.assertFalse(gui.load_window_geometry(w))
        gui.WINDOW_FILE.write_text('{"geometry": "AAAA"}')
        self.assertFalse(gui.load_window_geometry(w))
        self.assertEqual((w.width(), w.height()), (500, 400))


if __name__ == "__main__":
    unittest.main()
