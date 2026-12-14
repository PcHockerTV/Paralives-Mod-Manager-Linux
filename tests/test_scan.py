"""Tests für die Mod-Prüfung (paramod_scan) und ihre Anbindung an install_mod.
Start: python3 -m unittest discover -s tests   (aus dem Repo-Ordner)"""
from __future__ import annotations

import os
import stat
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
_tmp_home = tempfile.mkdtemp(prefix="paramod-test-")
os.environ["XDG_DATA_HOME"] = str(Path(_tmp_home) / "data")
os.environ["XDG_STATE_HOME"] = str(Path(_tmp_home) / "state")
os.environ["XDG_CACHE_HOME"] = str(Path(_tmp_home) / "cache")
os.environ["LANGUAGE"] = "de"

import paramod as pm  # noqa: E402
import paramod_i18n  # noqa: E402
import paramod_scan as scan  # noqa: E402

paramod_i18n.set_lang("de")

# Minimal-„DLLs“: nur die Merkmale, auf die die Prüfung schaut.
DOTNET_PLUGIN = b"MZ" + b"\0" * 64 + b"BSJB" + b"\0" * 16 + b"BepInEx" + b"\0" * 32
DOTNET_LIB = b"MZ" + b"\0" * 64 + b"BSJB" + b"\0" * 48
NATIVE_DLL = b"MZ" + b"\0" * 120


def make_zip(path: Path, files: dict[str, bytes], symlinks: dict[str, str] | None = None) -> Path:
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, data in files.items():
            zf.writestr(name, data)
        for name, target in (symlinks or {}).items():
            zi = zipfile.ZipInfo(name)
            zi.create_system = 3
            zi.external_attr = (stat.S_IFLNK | 0o777) << 16
            zf.writestr(zi, target)
    return path


def sids(found) -> set[str]:
    return {f.sid for f in found}


class ScanTests(unittest.TestCase):
    def setUp(self) -> None:
        self.dir = Path(tempfile.mkdtemp(dir=_tmp_home))

    def scan_zip(self, files, symlinks=None):
        return scan.scan_path(make_zip(self.dir / "m.zip", files, symlinks))

    def test_normale_mod_meldet_nichts(self):
        self.assertEqual(self.scan_zip({"Cool.mod/data.json": b"{}", "Cool.mod/tex.png": b"\x89PNG...."}), [])

    def test_bepinex_plugin_mit_bibliothek_meldet_nichts(self):
        found = self.scan_zip({"BepInEx/plugins/X/X.dll": DOTNET_PLUGIN,
                               "BepInEx/plugins/X/Newtonsoft.Json.dll": DOTNET_LIB})
        self.assertEqual(found, [])

    def test_zip_slip(self):
        for bad, sid in (("../evil.txt", "parent_path"), ("a/../../evil", "parent_path"),
                         ("..\\..\\evil.dll", "parent_path"), ("/etc/passwd", "abs_path"),
                         ("C:/Windows/evil.dll", "abs_path"), ("c:evil", "abs_path")):
            with self.subTest(bad=bad):
                self.assertIn(sid, sids(self.scan_zip({bad: b"x"})))
                self.assertTrue(scan.blocking(self.scan_zip({bad: b"x"})))

    def test_symlink_im_zip(self):
        found = self.scan_zip({"a.mod/x.json": b"{}"}, {"a.mod/link": "/home"})
        self.assertIn("symlink", sids(scan.blocking(found)))

    def test_zip_bombe_faktor(self):
        old = scan.RATIO_MIN_SIZE
        scan.RATIO_MIN_SIZE = 1024 * 1024
        try:
            found = self.scan_zip({"bomb.bin": b"\0" * (4 * 1024 * 1024)})
        finally:
            scan.RATIO_MIN_SIZE = old
        self.assertIn("ratio", sids(scan.blocking(found)))

    def test_zip_bombe_anzahl_und_groesse(self):
        old = scan.MAX_FILES, scan.MAX_TOTAL
        scan.MAX_FILES, scan.MAX_TOTAL = 5, 100
        try:
            found = self.scan_zip({f"f{i}.txt": b"x" * 30 for i in range(6)})
        finally:
            scan.MAX_FILES, scan.MAX_TOTAL = old
        self.assertEqual({"too_many", "too_big"}, sids(scan.blocking(found)))

    def test_programme_und_skripte(self):
        found = self.scan_zip({"m.mod/setup.exe": b"MZ", "m.mod/run.bat": b"@echo", "m.mod/x.ps1": b"",
                               "m.mod/y.sh": b"#!/bin/sh"})
        self.assertEqual({"exec"}, sids(found))
        self.assertEqual(len(scan.warnings(found)), 4)
        self.assertFalse(scan.blocking(found))

    def test_getarnte_programme(self):
        found = self.scan_zip({"m.mod/tex.png": b"MZ\x90\0" + b"\0" * 20, "m.mod/a.json": b"\x7fELF\x02",
                               "m.mod/b.cfg": b"#!/usr/bin/env python3\n"})
        self.assertEqual({"disguised"}, sids(found))
        self.assertEqual(len(found), 3)

    def test_native_dll_und_dll_ohne_bepinex(self):
        self.assertIn("native_dll", sids(self.scan_zip({"BepInEx/plugins/n.dll": NATIVE_DLL})))
        self.assertIn("dll_no_bepinex", sids(self.scan_zip({"x/lib.dll": DOTNET_LIB})))
        # winhttp.dll gehört zu BepInEx selbst
        self.assertEqual(self.scan_zip({"winhttp.dll": NATIVE_DLL, "BepInEx/core/BepInEx.dll": DOTNET_PLUGIN}), [])

    def test_ordner_mit_symlink(self):
        d = self.dir / "Mod.mod"
        d.mkdir()
        (d / "a.json").write_text("{}")
        (d / "link").symlink_to(Path.home())
        self.assertIn("symlink", sids(scan.blocking(scan.scan_path(d))))

    def test_einzelne_datei(self):
        f = self.dir / "Mod.paralives"
        f.write_bytes(b"MZ\x90\0")
        self.assertIn("disguised", sids(scan.scan_path(f)))

    def test_texte_behaupten_nie_sicher(self):
        # Nutzer-Vorgabe: nichts darf „sicher“/“safe“ behaupten, nur verneint im Hinweis.
        for lang in ("de", "en"):
            paramod_i18n.set_lang(lang)
            text = scan.disclaimer().lower()
            self.assertIn("kein virenscanner" if lang == "de" else "not a virus scanner", text)
            self.assertIn("nicht, dass die mod sicher ist" if lang == "de" else "does not mean the mod is safe", text)
        paramod_i18n.set_lang("de")


class InstallTests(unittest.TestCase):
    def setUp(self) -> None:
        self.dir = Path(tempfile.mkdtemp(dir=_tmp_home))
        self.mods = self.dir / "Mods"
        self.mods.mkdir()
        pm.confirm_suspicious = None
        pm._accepted.clear()

    def test_saubere_mod_installiert(self):
        z = make_zip(self.dir / "Clean.zip", {"Clean.mod/a.json": b"{}"})
        self.assertEqual(pm.install_mod(z, mods_dir=self.mods), "Clean.mod")
        self.assertTrue((self.mods / "Clean.mod/a.json").exists())

    def test_zip_slip_wird_blockiert_auch_mit_erlaubnis(self):
        z = make_zip(self.dir / "Evil.zip", {"../../outside.txt": b"x"})
        with self.assertRaises(pm.BlockedArchive):
            pm.install_mod(z, mods_dir=self.mods, allow_suspicious=True)
        self.assertFalse((self.dir / "outside.txt").exists())

    def test_ordner_mit_symlink_wird_blockiert(self):
        d = self.dir / "Linky.mod"
        d.mkdir()
        (d / "secret").symlink_to(Path.home())
        with self.assertRaises(pm.BlockedArchive):
            pm.install_mod(d, mods_dir=self.mods)
        self.assertFalse((self.mods / "Linky.mod").exists())

    def test_warnung_ohne_rueckfrage_bricht_ab(self):
        z = make_zip(self.dir / "Sus.zip", {"Sus.mod/a.json": b"{}", "Sus.mod/x.exe": b"MZ"})
        with self.assertRaises(pm.SuspiciousContent) as cm:
            pm.install_mod(z, mods_dir=self.mods)
        self.assertIn("--allow-suspicious", str(cm.exception))
        self.assertIn("kein Virenscanner", str(cm.exception))
        self.assertFalse((self.mods / "Sus.mod").exists())

    def test_warnung_abgelehnt(self):
        z = make_zip(self.dir / "Sus.zip", {"Sus.mod/x.bat": b"x"})
        asked = []
        pm.confirm_suspicious = lambda err: asked.append(err) or False
        with self.assertRaises(pm.InstallCancelled):
            pm.install_mod(z, mods_dir=self.mods)
        self.assertEqual(len(asked), 1)
        self.assertFalse((self.mods / "Sus.mod").exists())

    def test_warnung_bestaetigt_und_nur_einmal_gefragt(self):
        z = make_zip(self.dir / "Sus.zip", {"Sus.mod/x.bat": b"x"})
        asked = []
        pm.confirm_suspicious = lambda err: asked.append(err) or True
        name = pm.install_mod(z, mods_dir=self.mods)
        self.assertTrue((self.mods / name / "x.bat").exists())
        self.assertEqual(pm.load_state()["mods"][name]["scan_warnings"][0]["sid"], "exec")
        pm.install_mod(z, mods_dir=self.mods, force=True)  # „Überschreiben?“ fragt nicht nochmal
        self.assertEqual(len(asked), 1)

    def test_allow_suspicious(self):
        z = make_zip(self.dir / "Sus2.zip", {"Sus2.mod/x.vbs": b"x"})
        self.assertEqual(pm.install_mod(z, mods_dir=self.mods, allow_suspicious=True), "Sus2.mod")


if __name__ == "__main__":
    unittest.main()
