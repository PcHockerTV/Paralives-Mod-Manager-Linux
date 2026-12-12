#!/usr/bin/env python3
"""paramod – ein kleiner Mod Manager für Paralives, Linux-first (Steam/Proton).

Prototyp. Nur Python-Standardbibliothek, keine Abhängigkeiten.

ANNAHMEN (bitte prüfen, siehe README.md):
  * Paralives läuft unter Linux via Proton, Steam-AppID 1118520.
  * Mods liegen im Prefix unter .../AppData/LocalLow/Paralives/Paralives
    (Fallback: .../LocalLow/Paralives/Mods, falls nur der existiert).
  * Eine Mod = ein Ordner namens <Name>.mod direkt im Mods-Ordner.
  * Workshop-Mods (steamapps/workshop/content/1118520) werden nur angezeigt.
  * "Deaktivieren" = Mod aus dem Mods-Ordner in einen Parkplatz-Ordner verschieben.
    Das Spiel sieht sie dann gar nicht mehr. Der In-Game-Schalter bleibt unberührt.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
import tempfile
import time
import zipfile
from pathlib import Path

APP_ID = "1118520"
LOCALLOW = Path("pfx/drive_c/users/steamuser/AppData/LocalLow/Paralives")
# Kandidaten in Prioritätsreihenfolge. Steam-Forum sagt "Paralives/Paralives" mit *.mod-Ordnern,
# ein Community-Guide sagt "Paralives/Mods". Wir nehmen den, der existiert; sonst den ersten.
MOD_SUBDIRS = ["Paralives", "Mods"]
STATE_DIR = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")) / "paramod"
DISABLED_DIR = STATE_DIR / "disabled"
STATE_FILE = STATE_DIR / "state.json"

STEAM_ROOTS = [
    Path.home() / ".steam/steam",
    Path.home() / ".local/share/Steam",
    Path.home() / ".var/app/com.valvesoftware.Steam/.local/share/Steam",  # Flatpak
    Path.home() / "snap/steam/common/.local/share/Steam",                # Snap
]


# --------------------------------------------------------------------------- Pfade

def steam_libraries() -> list[Path]:
    """Alle Steam-Bibliotheken finden (inkl. Zusatzlaufwerke aus libraryfolders.vdf)."""
    libs: list[Path] = []
    for root in STEAM_ROOTS:
        if not root.exists():
            continue
        libs.append(root.resolve())
        vdf = root / "steamapps/libraryfolders.vdf"
        if vdf.is_file():
            for m in re.finditer(r'"path"\s+"([^"]+)"', vdf.read_text(errors="ignore")):
                libs.append(Path(m.group(1).replace("\\\\", "\\")))
    seen, out = set(), []
    for p in libs:
        key = str(p.resolve()) if p.exists() else str(p)
        if key not in seen:
            seen.add(key)
            out.append(p)
    return out


def find_mods_dir() -> Path | None:
    env = os.environ.get("PARAMOD_MODS_DIR")
    if env:
        return Path(env).expanduser()
    for lib in steam_libraries():
        compat = lib / "steamapps/compatdata" / APP_ID
        if compat.is_dir():
            base = compat / LOCALLOW
            for sub in MOD_SUBDIRS:
                if (base / sub).is_dir():
                    return base / sub
            return base / MOD_SUBDIRS[0]
    return None


def workshop_mods() -> list[Path]:
    out = []
    for lib in steam_libraries():
        ws = lib / "steamapps/workshop/content" / APP_ID
        if ws.is_dir():
            out += sorted(p for item in ws.iterdir() if item.is_dir() for p in item.iterdir())
    return out


def mods_dir_or_die(args) -> Path:
    d = Path(args.mods_dir).expanduser() if args.mods_dir else find_mods_dir()
    if d is None:
        sys.exit("Paralives-Prefix nicht gefunden. Spiel einmal starten oder --mods-dir / "
                 "PARAMOD_MODS_DIR setzen. Wahnsinn, ich weiß.")
    d.mkdir(parents=True, exist_ok=True)
    return d


# --------------------------------------------------------------------------- State

def load_state() -> dict:
    if STATE_FILE.is_file():
        return json.loads(STATE_FILE.read_text())
    return {"mods": {}}


def save_state(state: dict) -> None:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    tmp = STATE_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=2, ensure_ascii=False))
    tmp.replace(STATE_FILE)


# --------------------------------------------------------------------------- Install

def _safe_extract(zf: zipfile.ZipFile, dest: Path) -> None:
    dest = dest.resolve()
    for member in zf.infolist():
        target = (dest / member.filename).resolve()
        if dest != target and dest not in target.parents:
            raise ValueError(f"Böses Zip, Pfad außerhalb: {member.filename}")
    zf.extractall(dest)


def _unwrap(folder: Path) -> Path:
    """Wenn das Archiv nur einen einzigen Ordner enthält, diesen nehmen (kein Doppel-Nesting)."""
    entries = [e for e in folder.iterdir() if e.name not in ("__MACOSX", ".DS_Store")]
    if len(entries) == 1 and entries[0].is_dir():
        return entries[0]
    return folder


def cmd_install(args) -> None:
    mods = mods_dir_or_die(args)
    src = Path(args.source).expanduser()
    if not src.exists():
        sys.exit(f"{src} existiert nicht. Tippfehler sind auch eine Art von Mod.")
    state = load_state()

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        if src.is_file() and zipfile.is_zipfile(src):
            with zipfile.ZipFile(src) as zf:
                _safe_extract(zf, tmp / "x")
            payload = _unwrap(tmp / "x")
            name = args.name or (payload.name if payload != tmp / "x" else src.stem)
        else:
            payload = src
            name = args.name or (src.stem if src.is_file() and src.suffix != ".paralives" else src.name)

        if name in state["mods"] or (mods / name).exists():
            if not args.force:
                sys.exit(f"'{name}' gibt's schon. --force zum Überschreiben.")
            _remove(name, mods, state)

        if payload.is_dir() and not name.endswith(".mod") and not args.keep_name:
            name += ".mod"  # Paralives erwartet <Name>.mod-Ordner
            if name in state["mods"] or (mods / name).exists():
                if not args.force:
                    sys.exit(f"'{name}' gibt's schon. --force zum Überschreiben.")
                _remove(name, mods, state)
        dest = mods / name
        if payload.is_dir():
            shutil.copytree(payload, dest)
        else:
            shutil.copy2(payload, dest)

    state["mods"][name] = {
        "enabled": True,
        "source": str(src.resolve()),
        "installed_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "version": args.version,
        "update_url": args.update_url,  # Platzhalter für automatische Updates
    }
    save_state(state)
    print(f"Installiert: {name} -> {dest}")


# --------------------------------------------------------------------------- Enable/Disable/Remove

def _move(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(src), str(dst))


def cmd_disable(args) -> None:
    mods = mods_dir_or_die(args)
    state = load_state()
    for name in args.names:
        p = mods / name
        if not p.exists():
            print(f"'{name}' ist nicht aktiv (oder existiert nicht).")
            continue
        _move(p, DISABLED_DIR / name)
        state["mods"].setdefault(name, {"source": None})["enabled"] = False
        print(f"Deaktiviert: {name}")
    save_state(state)


def cmd_enable(args) -> None:
    mods = mods_dir_or_die(args)
    state = load_state()
    for name in args.names:
        p = DISABLED_DIR / name
        if not p.exists():
            print(f"'{name}' ist nicht deaktiviert (oder existiert nicht).")
            continue
        if (mods / name).exists():
            print(f"'{name}' liegt schon im Mods-Ordner. Übersprungen.")
            continue
        _move(p, mods / name)
        state["mods"].setdefault(name, {"source": None})["enabled"] = True
        print(f"Aktiviert: {name}")
    save_state(state)


def _remove(name: str, mods: Path, state: dict) -> None:
    for p in (mods / name, DISABLED_DIR / name):
        if p.is_dir():
            shutil.rmtree(p)
        elif p.exists():
            p.unlink()
    state["mods"].pop(name, None)


def cmd_remove(args) -> None:
    mods = mods_dir_or_die(args)
    state = load_state()
    for name in args.names:
        _remove(name, mods, state)
        print(f"Entfernt: {name}")
    save_state(state)


# --------------------------------------------------------------------------- List/Info

def cmd_list(args) -> None:
    mods = mods_dir_or_die(args)
    state = load_state()
    # Der Ordner kann auch Nicht-Mod-Kram enthalten (Saves?), also nur *.mod/.paralives oder Bekanntes.
    def is_mod(n): return n.endswith((".mod", ".paralives")) or n in state["mods"]
    active = {p.name for p in mods.iterdir() if is_mod(p.name)} if mods.exists() else set()
    disabled = {p.name for p in DISABLED_DIR.iterdir()} if DISABLED_DIR.exists() else set()
    names = sorted(active | disabled)
    if not names:
        print("Keine lokalen Mods. Ein Spiel, so rein wie dein Browserverlauf. Vermutlich.")
    for n in names:
        status = "AN " if n in active else "AUS"
        meta = state["mods"].get(n)
        tag = "" if meta else "  (extern, z. B. Workshop/manuell)"
        ver = f"  v{meta['version']}" if meta and meta.get("version") else ""
        print(f"[{status}] {n}{ver}{tag}")
    ws = workshop_mods()
    if ws:
        print("Workshop (nur Anzeige, Steam verwaltet die selbst):")
        for p in ws:
            print(f"  [WS ] {p.parent.name}/{p.name}")


def cmd_where(args) -> None:
    print("Steam-Bibliotheken:")
    for lib in steam_libraries():
        print(f"  {lib}")
    print(f"Mods-Ordner:  {args.mods_dir or find_mods_dir() or '(nicht gefunden)'}")
    print(f"Deaktiviert:  {DISABLED_DIR}")
    print(f"State-Datei:  {STATE_FILE}")


# --------------------------------------------------------------------------- CLI

def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="paramod", description="Paralives Mod Manager (Linux/Proton)")
    ap.add_argument("--mods-dir", help="Mods-Ordner manuell setzen (überschreibt Auto-Erkennung)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("install", help="Mod aus .zip, Ordner oder .paralives-Datei installieren")
    p.add_argument("source")
    p.add_argument("--name", help="Ordnername im Mods-Ordner")
    p.add_argument("--version")
    p.add_argument("--update-url", help="Für spätere Auto-Updates (noch ohne Funktion)")
    p.add_argument("--force", action="store_true")
    p.add_argument("--keep-name", action="store_true", help="Kein .mod an Ordnernamen anhängen")
    p.set_defaults(func=cmd_install)

    for cmd, fn, h in (("enable", cmd_enable, "Mod(s) aktivieren"),
                       ("disable", cmd_disable, "Mod(s) deaktivieren"),
                       ("remove", cmd_remove, "Mod(s) löschen")):
        p = sub.add_parser(cmd, help=h)
        p.add_argument("names", nargs="+")
        p.set_defaults(func=fn)

    sub.add_parser("list", help="Mods anzeigen").set_defaults(func=cmd_list)
    sub.add_parser("where", help="Erkannte Pfade anzeigen").set_defaults(func=cmd_where)

    args = ap.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
