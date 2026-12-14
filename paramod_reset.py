"""Alles zurücksetzen: Mods, Script-Mods, Loader und Caches weg, damit man bei null anfängt. Nur stdlib.

Ablauf: plan() sammelt, was gelöscht würde (nichts wird angefasst), execute() löscht genau diese Liste.
So sieht man in GUI und Kommandozeile vorher schwarz auf weiß, was passiert.

Gruppen:
  mods     *.mod-Ordner und .paralives-Dateien im Mods-Ordner, dazu von paramod deaktivierte Mods.
  scripts  Der komplette BepInEx-Ordner im Spielordner (Loader, Plugins, Configs, Logs), die
           Doorstop-Dateien daneben (winhttp.dll, doorstop_config.ini …) und was Framework-Mods sonst
           noch in den Spielordner gelegt haben, plus deaktivierte Plugins.
  cache    Falls vorhanden: Unitys Cache im Proton-Prefix (LocalLow/Unity), Ordner mit „cache“ im
           Namen neben den Mods, Steams Shader-Cache für Paralives, paramods eigene Downloads und
           Vorschaubilder. Alles davon baut sich von selbst neu auf.

Niemals: Spielstände/Optionen/Premades (MySavedGames.mod, Local.mod, MyOptions.mod, MyPremade*),
Workshop-Abos (gehören Steam), Spieldateien selbst (*.exe, *_Data, UnityPlayer.dll …), API-Keys und
paramod-Einstellungen.
"""
from __future__ import annotations

import shutil
from pathlib import Path

import paramod as pm
import paramod_log as plog
from paramod_i18n import t
from paramod_log import traced

_log = plog.get("reset")

GROUPS = ("mods", "scripts", "cache")

# Dateien, die BepInEx 5 (Doorstop) neben die Spiel-Exe legt. Eindeutig nicht vom Spiel.
DOORSTOP_FILES = ("winhttp.dll", "doorstop_config.ini", ".doorstop_version")

# Was eine Framework-Mod im Spielordner vielleicht überschrieben hat, aber trotzdem zum Spiel gehört.
# Lieber stehen lassen als das Spiel zerschießen (Steam → „Dateien überprüfen“ repariert den Rest).
GAME_FILE_SUFFIXES = (".exe",)
GAME_FILE_NAMES = {"unityplayer.dll", "unitycrashhandler64.exe", "steam_api64.dll", "steam_api.dll",
                   "steam_appid.txt"}
GAME_DIR_PREFIXES = ("monobleedingedge",)


class ResetError(pm.ParamodError):
    pass


def _is_game_file(rel: str) -> bool:
    parts = Path(rel).parts
    if not parts:
        return True
    top = parts[0].lower()
    if top.endswith("_data") or top.startswith(GAME_DIR_PREFIXES):
        return True
    name = parts[-1].lower()
    return name in GAME_FILE_NAMES or name.endswith(GAME_FILE_SUFFIXES)


def _size(p: Path) -> int:
    try:
        if p.is_symlink() or p.is_file():
            return p.lstat().st_size
        return sum(f.lstat().st_size for f in p.rglob("*") if f.is_file() and not f.is_symlink())
    except OSError:
        return 0


def _compat_dirs() -> list[Path]:
    out = []
    for lib in pm.steam_libraries():
        c = lib / "steamapps/compatdata" / pm.APP_ID
        if c.is_dir():
            out.append(c)
    return out


def _shader_caches() -> list[Path]:
    return [lib / "steamapps/shadercache" / pm.APP_ID for lib in pm.steam_libraries()
            if (lib / "steamapps/shadercache" / pm.APP_ID).is_dir()]


def game_running() -> bool:
    """Läuft Paralives gerade? Dann wird nichts gelöscht (offene Dateien, halbe Saves …)."""
    proc = Path("/proc")
    if not proc.is_dir():
        return False
    for d in proc.iterdir():
        if not d.name.isdigit():
            continue
        try:
            args = (d / "cmdline").read_bytes().split(b"\0")
        except OSError:
            continue
        # Nur echte Programmpfade zählen, nicht irgendein Shell-Befehl, der das Wort enthält.
        if any(a.replace(b"\\", b"/").rsplit(b"/", 1)[-1].lower() == b"paralives.exe" for a in args):
            return True
    return False


def plan(groups=GROUPS, mods_dir: Path | None = None, game_dir: Path | None = None) -> list[dict]:
    """Was würde gelöscht? Liste von {"group", "path", "what", "bytes"}. Fasst nichts an."""
    groups = set(groups)
    state = pm.load_state()
    md = Path(mods_dir) if mods_dir else pm.find_mods_dir()
    gd = Path(game_dir) if game_dir else pm.find_game_dir()
    items: list[dict] = []
    seen: set[Path] = set()

    def add(group: str, path: Path, what: str) -> None:
        if path in seen or not (path.exists() or path.is_symlink()):
            return
        if pm.is_game_data(path.name):
            return  # Saves & Co.: nie, egal was sonst passiert
        seen.add(path)
        items.append({"group": group, "path": path, "what": what, "bytes": _size(path)})

    if "mods" in groups:
        if md and md.is_dir():
            for p in sorted(md.iterdir(), key=lambda p: p.name.lower()):
                if p.name.lower().endswith((".mod", ".paralives")) or p.name in state["mods"]:
                    add("mods", p, t("Mod"))
        if pm.DISABLED_DIR.is_dir():
            for p in sorted(pm.DISABLED_DIR.iterdir()):
                add("mods", p, t("deaktivierte Mod"))

    if "scripts" in groups and gd and gd.is_dir():
        add("scripts", gd / "BepInEx", t("BepInEx-Ordner (Loader, Plugins, Configs, Logs)"))
        for f in DOORSTOP_FILES:
            add("scripts", gd / f, t("BepInEx-Startdatei"))
        tracked = set()
        for meta in state["loaders"].values():
            tracked.update(meta.get("files", []))
        for meta in state["mods"].values():
            if meta.get("kind") == "framework":
                tracked.update(meta.get("files", []))
        root = gd.resolve()
        for rel in sorted(tracked):
            if Path(rel).parts[:1] and Path(rel).parts[0].lower() == "bepinex":
                continue  # steckt schon im BepInEx-Ordner
            p = gd / rel
            if _is_game_file(rel) or not p.resolve().is_relative_to(root):
                continue
            add("scripts", p, t("Datei eines Loaders/einer Framework-Mod"))
        for meta in state["mods"].values():
            if meta.get("kind") == "framework" and md:
                for e in meta.get("mod_entries", []):
                    add("scripts", md / e, t("Teil einer Framework-Mod"))
    if "scripts" in groups:
        for d, what in ((pm.DISABLED_PLUGINS_DIR, t("deaktiviertes Plugin")),
                        (pm.DISABLED_FILES_DIR, t("geparkte Dateien einer Framework-Mod"))):
            if d.is_dir():
                for p in sorted(d.iterdir()):
                    add("scripts", p, what)

    if "cache" in groups:
        for c in _compat_dirs():
            locallow = c / pm.LOCALLOW.parent
            add("cache", locallow / "Unity", t("Unity-Cache des Spiels"))
            for base in (c / pm.LOCALLOW, *(c / pm.LOCALLOW / s for s in pm.MOD_SUBDIRS)):
                if base.is_dir():
                    for p in sorted(base.iterdir()):
                        if "cache" in p.name.lower():
                            add("cache", p, t("Spiel-Cache"))
        if md and md.is_dir():
            for p in sorted(md.iterdir()):
                if "cache" in p.name.lower():
                    add("cache", p, t("Spiel-Cache"))
        for s in _shader_caches():
            add("cache", s, t("Steam-Shader-Cache (baut Steam neu)"))
        add("cache", pm.DOWNLOAD_DIR, t("paramod-Downloads"))
        try:
            import paramod_previews as pv
            add("cache", pv.CACHE_DIR, t("paramod-Vorschaubilder"))
        except Exception:  # noqa: BLE001
            pass
    return items


def _allowed_roots(mods_dir: Path | None, game_dir: Path | None) -> list[Path]:
    roots = [pm.STATE_DIR, *(_compat_dirs()), *(s.parent for s in _shader_caches())]
    for d in (mods_dir or pm.find_mods_dir(), game_dir or pm.find_game_dir()):
        if d:
            roots.append(Path(d))
    try:
        import paramod_previews as pv
        roots.append(pv.CACHE_DIR.parent)
    except Exception:  # noqa: BLE001
        pass
    return [r.resolve() for r in roots]


@traced("Alles zurücksetzen")
def execute(items: list[dict], mods_dir: Path | None = None, game_dir: Path | None = None,
            progress=None) -> dict:
    """Die Liste aus plan() löschen und paramods Buchführung (state.json) passend leeren.
    Gibt {"removed": n, "bytes": n, "errors": [(Pfad, Fehler)]} zurück."""
    if game_running():
        raise ResetError(t("Paralives läuft noch. Erst das Spiel beenden, dann zurücksetzen."))
    roots = _allowed_roots(mods_dir, game_dir)
    removed, freed, errors = 0, 0, []
    groups = {i["group"] for i in items}
    for n, it in enumerate(items, 1):
        p = Path(it["path"])
        try:
            real = p.parent.resolve() / p.name
            if pm.is_game_data(p.name) or not any(real != r and real.is_relative_to(r) for r in roots):
                raise ResetError(t("liegt außerhalb der erlaubten Ordner, übersprungen"))
            if p.is_dir() and not p.is_symlink():
                shutil.rmtree(p)
            elif p.exists() or p.is_symlink():
                p.unlink()
            removed += 1
            freed += it.get("bytes", 0)
        except (OSError, pm.ParamodError) as e:
            errors.append((str(p), str(e)))
        if progress:
            progress(n, len(items))
    gd = game_dir or pm.find_game_dir()
    if gd and "scripts" in groups:
        tracked = [i for i in items if i["group"] == "scripts"]
        pm._prune_empty_dirs(Path(gd), [str(Path(i["path"]).relative_to(gd)) for i in tracked
                                        if Path(i["path"]).is_relative_to(gd)])
    state = pm.load_state()
    if "mods" in groups:
        for name in [n for n, m in state["mods"].items() if m.get("kind", "mod") == "mod"]:
            state["mods"].pop(name, None)
            state["labels"].pop(name, None)
    if "scripts" in groups:
        for name in [n for n, m in state["mods"].items() if m.get("kind") in ("plugin", "framework")]:
            state["mods"].pop(name, None)
            state["labels"].pop(name, None)
        state["loaders"] = {}
    pm.save_state(state)
    return {"removed": removed, "bytes": freed, "errors": errors}


def human_size(n: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024
    return f"{n} B"

