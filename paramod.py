#!/usr/bin/env python3
"""paramod – ein kleiner Mod Manager für Paralives, Linux-first (Steam/Proton).

Kern + Kommandozeile. Die GUI (paramod_gui.py) benutzt dieselben Funktionen.
Nur Python-Standardbibliothek, keine Abhängigkeiten.

ANNAHMEN (bitte prüfen, siehe README.md):
  * Paralives läuft unter Linux via Proton, Steam-AppID 1118520.
  * Mods liegen im Prefix unter .../AppData/LocalLow/Paralives/Paralives
    (Fallback: .../LocalLow/Paralives/Mods, falls nur der existiert).
  * Eine Mod = ein Ordner namens <Name>.mod direkt im Mods-Ordner.
  * Script-Mods = BepInEx-5-Plugins in <Spielordner>/BepInEx/plugins.
  * BepInEx 5 (Unity Mono, win x64) und der Configuration Manager kommen direkt von den
    offiziellen GitHub-Releases. Script-Mods ziehen BepInEx automatisch nach.
  * Workshop-Mods (steamapps/workshop/content/1118520) gehören Steam. paramod zeigt sie mit Titel an
    und öffnet für "Abo kündigen" die Workshop-Seite in Steam. An/Aus geht nur im Spiel
    (Hauptmenü → Mods), weil das Speicherformat des Spiels unbekannt ist.
  * "Deaktivieren" = Mod in einen Parkplatz-Ordner verschieben. Das Spiel sieht sie dann nicht.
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
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

import paramod_log as plog
import paramod_scan as scan
from paramod_i18n import t
from paramod_log import traced

__version__ = "0.13.0"

log = plog.get("core")

APP_ID = "1118520"
LOCALLOW = Path("pfx/drive_c/users/steamuser/AppData/LocalLow/Paralives")
# Steam-Forum sagt "Paralives/Paralives" mit *.mod-Ordnern, ein Community-Guide "Paralives/Mods".
MOD_SUBDIRS = ["Paralives", "Mods"]
STATE_DIR = Path((os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")) / "paramod"
DISABLED_DIR = STATE_DIR / "disabled"
DISABLED_PLUGINS_DIR = STATE_DIR / "disabled-plugins"
DISABLED_FILES_DIR = STATE_DIR / "disabled-files"  # geparkte Dateien von Mods mit eigenem BepInEx-Ordner
DOWNLOAD_DIR = STATE_DIR / "downloads"
STATE_FILE = STATE_DIR / "state.json"

# Paralives legt eigene Spielstände/Einstellungen als *.mod-Ordner neben die Mods (LocalLow/Paralives/
# Paralives). Das sind keine Mods: nie anzeigen, nie anfassen. Gemeldet: Local.mod, MyOptions.mod,
# MyPremadeHouseholds.mod, MyPremadeLot.mod, MyPremadeOutfits.mod, MySavedGames.mod.
GAME_DATA_NAMES = {"local.mod", "myoptions.mod", "mysavedgames.mod"}
GAME_DATA_PREFIXES = ("mypremade", "mysaved")


def is_game_data(name: str) -> bool:
    """True für Spielinhalte von Paralives selbst (Saves, Optionen, Premades) im Mods-Ordner."""
    n = name.lower()
    return n.endswith(".mod") and (n in GAME_DATA_NAMES or n.startswith(GAME_DATA_PREFIXES))


GAME_DATA_HINT = ("Das ist kein Mod, sondern ein Spielstand/Einstellungsordner von Paralives selbst. "
                  "Den fasse ich nicht an, sonst sind deine Saves weg.")

PROTON_LAUNCH_OPTION = 'WINEDLLOVERRIDES="winhttp=n,b" %command%'

USER_AGENT = f"paramod/{__version__} (+https://github.com/PcHockerTV/Paralives-Mod-Manager-Linux)"

STEAM_ROOTS = [
    Path.home() / ".steam/steam",
    Path.home() / ".local/share/Steam",
    Path.home() / ".var/app/com.valvesoftware.Steam/.local/share/Steam",  # Flatpak
    Path.home() / "snap/steam/common/.local/share/Steam",                # Snap
]

# Loader und gemeinsame Abhängigkeiten, die paramod selbst laden darf: nur offizielle GitHub-Releases
# mit freier Lizenz. Mod-spezifische Abhängigkeiten von Nexus (z. B. MasterCore, ParaScript) kommen
# später über den nxm://-Weg, bis dahin per Zip.
# Stand 12/2026: praktisch jede Paralives-Script-Mod verlangt nur BepInEx 5 (Mono, x64).
LOADERS = {
    "bepinex": {
        "title": "BepInEx 5",
        "repo": "BepInEx/BepInEx",
        "license": "MIT",
        "about": "Pflicht für alle Script-Mods (Unity Mono, Windows x64, läuft über Proton).",
        "tag_prefix": "5.",
        "asset": lambda n: n.endswith(".zip") and ("win_x64" in n or n.startswith("BepInEx_x64_")),
        # Fallback, falls die GitHub-API nicht will (Rate-Limit o. ä.). Von Mod-Autoren getestete Version.
        "fallback": ("5.4.23.5", "https://github.com/BepInEx/BepInEx/releases/download/v5.4.23.5/"
                                 "BepInEx_win_x64_5.4.23.5.zip"),
        "markers": ("winhttp.dll", "BepInEx/core/BepInEx.dll"),
        "requires": None,
        "recommended": True,
    },
    "configmanager": {
        "title": "Configuration Manager",
        "repo": "BepInEx/BepInEx.ConfigurationManager",
        "license": "LGPL-3.0",
        "about": "Einstellungsmenü im Spiel (F1) für Script-Mods, die Optionen haben. "
                 "ANNAHME: läuft mit Paralives, nicht im echten Spiel getestet.",
        "tag_prefix": "",
        "asset": lambda n: n.endswith(".zip") and "BepInEx5" in n,
        "fallback": ("19.1", "https://github.com/BepInEx/BepInEx.ConfigurationManager/releases/download/"
                             "v19.1/BepInEx.ConfigurationManager_BepInEx5_v19.1.zip"),
        "markers": ("BepInEx/plugins/ConfigurationManager/ConfigurationManager.dll",),
        "plugin_dir": "ConfigurationManager",  # nicht nochmal als Script-Mod in der Liste zeigen
        "requires": "bepinex",
        "recommended": True,
    },
}


class ParamodError(Exception):
    """Fehler, die dem Nutzer angezeigt werden (CLI: Meldung, GUI: Dialog)."""


class AlreadyExists(ParamodError):
    """Mod ist schon installiert; mit force=True wird überschrieben. Eigene Klasse, damit die GUIs
    nicht am (übersetzten) Meldungstext erkennen müssen, dass sie fragen dürfen."""


class BlockedArchive(ParamodError):
    """Archiv/Ordner verstößt gegen die Archiv-Hygiene (../, absolute Pfade, Symlinks, Zip-Bombe).
    Wird nie installiert, auch nicht auf Nachfrage."""

    def __init__(self, msg: str, findings: list | None = None) -> None:
        super().__init__(msg)
        self.findings = findings or []


class SuspiciousContent(ParamodError):
    """Auffällige Dateien (Programme, Skripte, getarnte Programme …). Mit allow_suspicious=True oder
    einer Zusage über confirm_suspicious wird trotzdem installiert."""

    def __init__(self, msg: str, findings: list, source: Path) -> None:
        super().__init__(msg)
        self.findings = findings
        self.source = source


class InstallCancelled(ParamodError):
    """Nutzer hat nach einer Warnung abgebrochen. Kein Fehler im eigentlichen Sinn."""


# Rückfrage bei Warnungen: Funktion(SuspiciousContent) -> bool. Setzen GUI bzw. CLI (nur mit Terminal).
# None = niemand kann gefragt werden (z. B. nxm vom Browser ohne GUI) → Installation bricht ab.
confirm_suspicious = None
_accepted: set[tuple] = set()  # schon bestätigte Quellen dieser Sitzung, damit „Überschreiben?“ nicht nochmal fragt


# CLI --sort (sprachneutral) → Anzeigename in paramod_browse.SORTS. Alte deutsche Werte gehen weiter.
SORT_ALIASES = {"popular": "Beliebt", "downloads": "Downloads", "new": "Neu", "updated": "Zuletzt aktualisiert",
                "name": "Name", "beliebt": "Beliebt", "neu": "Neu", "aktualisiert": "Zuletzt aktualisiert"}


# --------------------------------------------------------------------------- Pfade

def steam_roots() -> list[Path]:
    return [r for r in STEAM_ROOTS if r.exists()]


def steam_libraries() -> list[Path]:
    """Alle Steam-Bibliotheken finden (inkl. Zusatzlaufwerke aus libraryfolders.vdf)."""
    libs: list[Path] = []
    for root in steam_roots():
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


def _setting(key: str) -> str | None:
    """Manuell gesetzte Pfade aus der GUI (Einstellungen)."""
    try:
        return load_state()["settings"].get(key) or None
    except (OSError, ValueError):
        return None


def find_mods_dir() -> Path | None:
    env = os.environ.get("PARAMOD_MODS_DIR") or _setting("mods_dir")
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


def find_game_dir() -> Path | None:
    """Spielordner (steamapps/common/<installdir>), nötig für BepInEx."""
    env = os.environ.get("PARAMOD_GAME_DIR") or _setting("game_dir")
    if env:
        return Path(env).expanduser()
    for lib in steam_libraries():
        acf = lib / "steamapps" / f"appmanifest_{APP_ID}.acf"
        if acf.is_file():
            m = re.search(r'"installdir"\s+"([^"]+)"', acf.read_text(errors="ignore"))
            if m and (lib / "steamapps/common" / m.group(1)).is_dir():
                return lib / "steamapps/common" / m.group(1)
        guess = lib / "steamapps/common/Paralives"
        if guess.is_dir():
            return guess
    return None


def workshop_items() -> list[Path]:
    """Ein Ordner pro abonniertem Workshop-Item: .../workshop/content/1118520/<ID>."""
    out = []
    for lib in steam_libraries():
        ws = lib / "steamapps/workshop/content" / APP_ID
        if ws.is_dir():
            out += sorted((p for p in ws.iterdir() if p.is_dir() and p.name.isdigit()),
                          key=lambda p: int(p.name))
    return out


def workshop_mods() -> list[Path]:
    """Inhalt der Workshop-Items (alte Schnittstelle, eine Ebene tiefer)."""
    return [p for item in workshop_items() for p in sorted(item.iterdir())]


def workshop_page(item_id: str, steam_client: bool = True) -> str:
    """Workshop-Seite. Im Steam-Client (steam://) ist man eingeloggt, dort gibt's „Abo kündigen“."""
    web = f"https://steamcommunity.com/sharedfiles/filedetails/?id={item_id}"
    return f"steam://openurl/{web}" if steam_client else web


def workshop_titles(ids: list[str], refresh: bool = False) -> dict[str, str]:
    """Titel der Workshop-Items über die öffentliche Steam-Web-API (ohne Key). Wird gecacht.
    Netz weg? Dann eben IDs statt Namen, die Welt geht davon nicht unter."""
    state = load_state()
    cache = state.setdefault("workshop_titles", {})
    previews = state.setdefault("workshop_previews", {})
    # Ein Aufruf liefert Titel UND Vorschaubild-URL, also beides auf einmal cachen.
    missing = [i for i in ids if refresh or i not in cache or i not in previews]
    if missing:
        form = {"itemcount": str(len(missing))}
        form.update({f"publishedfileids[{n}]": i for n, i in enumerate(missing)})
        req = urllib.request.Request(
            "https://api.steampowered.com/ISteamRemoteStorage/GetPublishedFileDetails/v1/",
            data=urllib.parse.urlencode(form).encode(), headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=15) as r:
                details = json.load(r).get("response", {}).get("publishedfiledetails", [])
            for d in details:
                if d.get("title"):
                    cache[str(d["publishedfileid"])] = d["title"]
                previews[str(d["publishedfileid"])] = d.get("preview_url") or ""
            save_state(state)
        except Exception as e:  # noqa: BLE001
            log.warning("Steam-Workshop-Titel nicht geladen (%d Items): %s: %s", len(missing), type(e).__name__, e)
    return {i: cache[i] for i in ids if i in cache}


def ensure_mods_dir(mods_dir: str | Path | None = None) -> Path:
    d = Path(mods_dir).expanduser() if mods_dir else find_mods_dir()
    if d is None:
        raise ParamodError(t("Paralives-Prefix nicht gefunden. Spiel einmal starten oder den Mods-Ordner manuell setzen (--mods-dir / PARAMOD_MODS_DIR)."))
    d.mkdir(parents=True, exist_ok=True)
    return d


def ensure_game_dir(game_dir: str | Path | None = None) -> Path:
    d = Path(game_dir).expanduser() if game_dir else find_game_dir()
    if d is None or not d.is_dir():
        raise ParamodError(t("Paralives-Spielordner nicht gefunden. Ist das Spiel installiert? Sonst manuell setzen (--game-dir / PARAMOD_GAME_DIR)."))
    return d


# --------------------------------------------------------------------------- State

def load_state() -> dict:
    state = {}
    if STATE_FILE.is_file():
        state = json.loads(STATE_FILE.read_text())
    state.setdefault("mods", {})
    state.setdefault("loaders", {})
    state.setdefault("settings", {})
    state.setdefault("labels", {})  # Anzeigenamen: Mod-Name (Ordner/Datei) -> eigener Name
    return state


def save_state(state: dict) -> None:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    tmp = STATE_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=2, ensure_ascii=False))
    tmp.replace(STATE_FILE)


# --------------------------------------------------------------------------- Archiv-Helfer

def _blocked(found: list, what: str) -> BlockedArchive:
    scan.log_findings(found, what)
    return BlockedArchive(t("Nicht installiert. Das Archiv ist kaputt gebaut oder will außerhalb seines "
                            "Ordners schreiben:") + "\n" + scan.summary(found), found)


def _safe_extract(zf: zipfile.ZipFile, dest: Path) -> None:
    """Entpacken nur, wenn die Archiv-Hygiene passt (../, absolute Pfade, Symlinks, Zip-Bomben, Platz)."""
    found = scan.zip_hygiene(zf) or scan.space_check(zf, dest)
    if found:
        raise _blocked(found, f"Entpacken nach {dest.name}")
    dest = dest.resolve()
    for member in zf.infolist():  # doppelt hält besser: das Gleiche nochmal über echte Pfade
        target = (dest / member.filename).resolve()
        if dest != target and dest not in target.parents:
            raise ParamodError(t("Böses Zip, Pfad außerhalb: {filename}", filename=member.filename))
    zf.extractall(dest)


def _source_key(src: Path) -> tuple:
    st = src.stat()
    return (str(src.resolve()), st.st_size, st.st_mtime_ns)


def vet_source(src: Path, allow_suspicious: bool = False) -> list:
    """Quelle vor dem Installieren prüfen. Hygiene-Verstöße → BlockedArchive (immer).
    Warnungen → nachfragen (confirm_suspicious) oder SuspiciousContent. Gibt die akzeptierten
    Warnungen zurück (leer = nichts gemeldet, was NICHT „sicher“ heißt)."""
    found = scan.scan_path(src)
    bad = scan.blocking(found)
    if bad:
        raise _blocked(bad, f"Prüfung {src.name}")
    warn = scan.warnings(found)
    if not warn:
        log.info("Prüfung %s: nichts gemeldet (heißt nicht sicher)", src.name)
        return []
    scan.log_findings(warn, f"Prüfung {src.name}")
    key = _source_key(src)
    if allow_suspicious or key in _accepted:
        log.warning("Prüfung %s: %d Warnung(en), trotzdem installieren (vorher bestätigt)", src.name, len(warn))
        _accepted.add(key)
        return warn
    err = SuspiciousContent(
        t("„{name}“ enthält Dateien, die in einer Paralives-Mod ungewöhnlich sind:", name=src.name) + "\n"
        + scan.summary(warn) + "\n\n" + scan.disclaimer() + "\n\n"
        + t("Nicht installiert. Wenn du der Quelle vertraust: paramod install --allow-suspicious \"{path}\"",
            path=src.resolve()), warn, src)
    if confirm_suspicious is not None and confirm_suspicious(err):
        log.warning("Prüfung %s: Nutzer installiert trotz %d Warnung(en)", src.name, len(warn))
        _accepted.add(key)
        return warn
    if confirm_suspicious is not None:
        log.info("Prüfung %s: Nutzer hat abgebrochen", src.name)
        raise InstallCancelled(t("„{name}“ nicht installiert, du hast nach der Warnung abgebrochen.", name=src.name))
    raise err


def _unwrap(folder: Path) -> Path:
    """Wenn das Archiv nur einen einzigen Ordner enthält, diesen nehmen (kein Doppel-Nesting)."""
    entries = [e for e in folder.iterdir() if e.name not in ("__MACOSX", ".DS_Store")]
    if len(entries) == 1 and entries[0].is_dir() and entries[0].name.lower() != "bepinex":
        return entries[0]
    return folder


def classify(payload: Path) -> str:
    """Was ist das? 'framework' (bringt eigenen BepInEx-Ordner mit, wird in den Spielordner gemerged),
    'plugin' (enthält DLLs → BepInEx/plugins) oder 'mod' (normale Paralives-Mod)."""
    if payload.is_dir():
        names = {e.name.lower() for e in payload.iterdir()}
        if "bepinex" in names or "winhttp.dll" in names:
            return "framework"
        if any(p.suffix.lower() == ".dll" for p in payload.rglob("*")):
            return "plugin"
        return "mod"
    return "plugin" if payload.suffix.lower() == ".dll" else "mod"


def _merge_into(src: Path, dest: Path, skip: set[str] = frozenset()) -> list[str]:
    """src-Inhalt in dest kopieren (überschreiben), relative Pfade aller Dateien zurückgeben.
    skip: Einträge der obersten Ebene, die nicht mitkopiert werden."""
    written = []
    for f in sorted(src.rglob("*")):
        if f.is_dir() or "__MACOSX" in f.parts:
            continue
        rel = f.relative_to(src)
        if rel.parts[0] in skip:
            continue
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(f, target)
        written.append(rel.as_posix())
    return written


def safe_url(url: str) -> str:
    """Leerzeichen & Co. im Pfad/Query maskieren. Nexus liefert Links wie
    …/183/DishSoap 3470976687741406206.Mod-183-1-….zip?expires=… – urllib nimmt die nicht.
    Schon maskierte %XX bleiben, Query-Trennzeichen auch."""
    parts = urllib.parse.urlsplit(url.strip())
    path = urllib.parse.quote(parts.path, safe="/%:@!$&'()*+,;=~")
    query = urllib.parse.quote(parts.query, safe="=&%/:@!$'()*+,;?~")
    return urllib.parse.urlunsplit((parts.scheme, parts.netloc, path, query, parts.fragment))


def download(url: str, dest_dir: Path = DOWNLOAD_DIR, progress=None, filename: str | None = None,
             headers: dict | None = None) -> Path:
    """Datei laden. progress(gelesen, gesamt) wird optional aufgerufen.
    headers: zusätzliche Header, z. B. der CurseForge-Key für deren CDN."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    url = safe_url(url)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, **(headers or {})})
    if not filename:  # CDN-Links haben Query-Strings, die gehören nicht in den Dateinamen
        filename = urllib.parse.unquote(urllib.parse.urlsplit(url).path.rstrip("/").rsplit("/", 1)[-1])
    filename = Path(filename).name or "download.bin"  # nie aus dem Ordner ausbrechen
    target = dest_dir / filename
    log.info("Download startet: %s", url)
    t0 = time.monotonic()
    with urllib.request.urlopen(req, timeout=60) as r, open(target.with_suffix(".part"), "wb") as fh:
        total = int(r.headers.get("Content-Length") or 0)
        done = 0
        while chunk := r.read(64 * 1024):
            fh.write(chunk)
            done += len(chunk)
            if progress:
                progress(done, total)
    target.with_suffix(".part").replace(target)
    log.info("Download fertig: %s (%d Bytes, %.1f s)", target.name, done, time.monotonic() - t0)
    return target


# --------------------------------------------------------------------------- Mods

def _plugins_dir(game_dir: Path) -> Path:
    return game_dir / "BepInEx" / "plugins"


def _remove_path(p: Path) -> None:
    if p.is_dir() and not p.is_symlink():
        shutil.rmtree(p)
    elif p.exists() or p.is_symlink():
        p.unlink()


@traced("Mod installieren", "source", "name", "kind", "force")
def install_mod(source: str | Path, mods_dir: Path | None = None, game_dir: Path | None = None,
                name: str | None = None, version: str | None = None, update_url: str | None = None,
                force: bool = False, keep_name: bool = False, kind: str | None = None,
                auto_deps: bool = True, progress=None, extra: dict | None = None,
                allow_suspicious: bool = False) -> str:
    """Mod/Plugin installieren. Gibt den Namen zurück, unter dem es verwaltet wird.
    auto_deps: fehlt BepInEx für einen Script-Mod, wird es automatisch mitinstalliert.
    allow_suspicious: Warnungen der Prüfung (paramod_scan) ohne Rückfrage hinnehmen. Hygiene-Verstöße
    (../, Symlinks, Zip-Bomben) blockieren trotzdem."""
    src = Path(source).expanduser()
    if not src.exists():
        raise ParamodError(t("{src} existiert nicht. Tippfehler sind auch eine Art von Mod.", src=src))
    accepted = vet_source(src, allow_suspicious)
    if accepted:
        extra = {**(extra or {}), "scan_warnings": [f.as_dict() for f in accepted]}
    state = load_state()

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        if src.is_file() and zipfile.is_zipfile(src):
            with zipfile.ZipFile(src) as zf:
                _safe_extract(zf, tmp / "x")
            payload = _unwrap(tmp / "x")
            name = name or (payload.name if payload != tmp / "x" else src.stem)
        else:
            payload = src
            name = name or (src.stem if src.is_file() and src.suffix not in (".paralives", ".dll")
                            else src.name)
        kind = kind or classify(payload)

        if kind in ("framework", "plugin") and auto_deps:
            gd = ensure_game_dir(game_dir)
            if not bepinex_installed(gd):
                install_loader("bepinex", gd, progress)  # Script-Mods ohne BepInEx tun nichts
                state = load_state()  # install_loader hat den State geändert

        if kind == "framework":
            gd = ensure_game_dir(game_dir)
            if name in state["mods"]:
                if not force:
                    raise AlreadyExists(t("'{name}' gibt's schon. Überschreiben erzwingen (--force).", name=name))
                _remove(name, state, mods_dir=mods_dir, game_dir=gd)  # alte Version samt Altlasten weg
                save_state(state)
            # Manche Archive bringen BepInEx-Teil UND normale Paralives-Mods (*.mod/*.paralives) mit.
            # Letztere gehören in den Mods-Ordner, nicht ins Spielverzeichnis.
            mod_entries = sorted(e.name for e in payload.iterdir()
                                 if e.name.lower().endswith((".mod", ".paralives")))
            if mod_entries:
                md = ensure_mods_dir(mods_dir)
                clash = [e for e in mod_entries if (md / e).exists() or (DISABLED_DIR / e).exists()
                         or is_game_data(e)]
                if clash:
                    raise ParamodError(t("{x0} liegt schon im Mods-Ordner. Ich überschreibe nichts, was mir nicht gehört.", x0=', '.join(clash)))
                for e in mod_entries:
                    (shutil.copytree if (payload / e).is_dir() else shutil.copy2)(payload / e, md / e)
            files = _merge_into(payload, gd, skip=set(mod_entries))
            state["mods"][name] = {"kind": "framework", "enabled": True, "files": files,
                                   "mod_entries": mod_entries,
                                   "source": str(src.resolve()), "version": version,
                                   "installed_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                                   "update_url": update_url, **(extra or {})}
            save_state(state)
            return name

        if kind == "plugin":
            base = _plugins_dir(ensure_game_dir(game_dir))
            if not base.parent.is_dir():
                raise ParamodError(t("Das ist ein Script-Mod (BepInEx-Plugin), aber BepInEx ist nicht installiert. Erst BepInEx installieren (oder auto_deps an)."))
            base.mkdir(exist_ok=True)
        else:
            base = ensure_mods_dir(mods_dir)
            if payload.is_dir() and not name.endswith(".mod") and not keep_name:
                name += ".mod"  # Paralives erwartet <Name>.mod-Ordner

        disabled = DISABLED_PLUGINS_DIR if kind == "plugin" else DISABLED_DIR
        if kind == "mod" and is_game_data(name) and (base / name).exists() \
                and not (state["mods"].get(name) or {}).get("source"):
            raise ParamodError(t("'{name}' heißt wie ein Spielordner von Paralives. Den überschreibe ich nicht, auch nicht mit --force.", name=name))
        if name in state["mods"] or (base / name).exists() or (disabled / name).exists():
            if not force:
                raise AlreadyExists(t("'{name}' gibt's schon. Überschreiben erzwingen (--force).", name=name))
            _remove(name, state, mods_dir=base if kind == "mod" else None, game_dir=game_dir)
            _remove_path(base / name)
            _remove_path(disabled / name)

        dest = base / name
        if payload.is_dir():
            shutil.copytree(payload, dest)
        else:
            shutil.copy2(payload, dest)

    state["mods"][name] = {
        "kind": kind,
        "enabled": True,
        "source": str(src.resolve()),
        "installed_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "version": version,
        "update_url": update_url,
        **(extra or {}),  # z. B. {"nexus": {...}} für Update-Prüfung
    }
    save_state(state)
    return name


def _kind_of(name: str, meta: dict | None, kind: str | None, game_dir: Path | None) -> str:
    """Art einer Mod: aus dem State, sonst vom Aufrufer, sonst danach, wo sie tatsächlich liegt.
    Ohne das landete ein von Hand installiertes Plugin beim Löschen im Mods-Ordner – und blieb."""
    if meta and meta.get("kind"):
        return meta["kind"]
    if kind:
        return kind
    gd = game_dir or find_game_dir()
    if (gd and (_plugins_dir(gd) / name).exists()) or (DISABLED_PLUGINS_DIR / name).exists():
        return "plugin"
    return "mod"


def _locations(name: str, kind: str, mods_dir: Path | None, game_dir: Path | None):
    """(aktiv-Pfad, geparkt-Pfad) für eine Mod oder ein Plugin."""
    if kind == "plugin":
        gd = game_dir or find_game_dir()
        active = _plugins_dir(gd) / name if gd else None
        return active, DISABLED_PLUGINS_DIR / name
    md = mods_dir or find_mods_dir()
    return (md / name if md else None), DISABLED_DIR / name


def _claimed_by_others(state: dict, name: str) -> set[str]:
    """Spielordner-Dateien, die BepInEx & Co. oder eine andere Mod auch für sich beanspruchen.
    Die fasst eine Mod beim Löschen/Deaktivieren nicht an, auch wenn sie sie mitgebracht hat."""
    claimed: set[str] = set()
    for meta in state["loaders"].values():
        claimed.update(meta.get("files", []))
    for other, meta in state["mods"].items():
        if other != name and meta.get("kind") == "framework":
            claimed.update(meta.get("files", []))
    return claimed


def _framework_owned(meta: dict) -> tuple[set[str], set[str]]:
    """Welche Einträge in BepInEx/plugins bzw. im Mods-Ordner gehören zu dieser Framework-Mod?
    Die sollen in der Liste nicht nochmal als eigene, scheinbar fremde Mod auftauchen."""
    plugins = {Path(f).parts[2] for f in meta.get("files", [])
               if len(Path(f).parts) > 2 and [p.lower() for p in Path(f).parts[:2]] == ["bepinex", "plugins"]}
    return plugins, set(meta.get("mod_entries", []))


WORKSHOP_HINT = ("Workshop-Mods gehören Steam. An/Aus: im Spiel unter Hauptmenü → Mods. "
                 "Löschen = Abo kündigen: 'paramod workshop unsubscribe <ID>' oder im Spiel der Mülleimer. "
                 "Ordner verschieben/löschen bringt nichts, Steam lädt sie beim nächsten Start wieder.")


def _set_framework_enabled(name: str, meta: dict, state: dict, enabled: bool,
                           mods_dir: Path | None, game_dir: Path | None) -> None:
    """Framework-Mod an/aus: genau ihre Dateien zwischen Spielordner und Parkplatz verschieben."""
    gd = ensure_game_dir(game_dir)
    park = DISABLED_FILES_DIR / name
    shared = _claimed_by_others(state, name)
    files = [f for f in meta.get("files", []) if f not in shared]
    entries = meta.get("mod_entries", [])
    md = (mods_dir or find_mods_dir()) if entries else None
    if entries and md is None:
        raise ParamodError(t("Mods-Ordner nicht gefunden."))
    moves = [(gd / f, park / "game" / f) for f in files]
    moves += [(md / e, park / "mods" / e) for e in entries]
    if enabled:
        moves = [(b, a) for a, b in moves]
    moves = [(a, b) for a, b in moves if a.exists() or a.is_symlink()]
    clash = [str(b) for a, b in moves if b.exists() or b.is_symlink()]
    if clash:
        raise ParamodError(t("'{x0}' existiert schon. Ich überschreibe nichts ungefragt.", x0=clash[0]))
    for a, b in moves:
        b.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(a), str(b))
    if enabled:
        _remove_path(park)
    else:
        _prune_empty_dirs(gd, files, keep=KEEP_DIRS)
    meta["enabled"] = enabled


@traced("Mod an/aus", "name", "enabled")
def set_enabled(name: str, enabled: bool, mods_dir: Path | None = None,
                game_dir: Path | None = None, kind: str | None = None) -> None:
    if name.startswith("workshop:"):
        raise ParamodError(t(WORKSHOP_HINT))
    state = load_state()
    meta = state["mods"].get(name)
    kind = _kind_of(name, meta, kind, game_dir)
    if not enabled and is_game_data(name) and not (meta or {}).get("source"):
        raise ParamodError(t(GAME_DATA_HINT))
    if kind == "framework":
        if not meta:
            raise ParamodError(t("'{name}' kenne ich nicht.", name=name))
        if meta.get("enabled", True) == enabled:
            raise ParamodError(t("'{name}' ist schon {x0}.", name=name, x0=t('an') if enabled else t('aus')))
        _set_framework_enabled(name, meta, state, enabled, mods_dir, game_dir)
        save_state(state)
        return
    active, parked = _locations(name, kind, mods_dir, game_dir)
    if active is None:
        raise ParamodError(t("Ziel-Ordner nicht gefunden."))
    src, dst = (parked, active) if enabled else (active, parked)
    if not src.exists():
        raise ParamodError(t("'{name}' ist schon {x0} (oder existiert nicht).", name=name, x0=t('an') if enabled else t('aus')))
    if dst.exists():
        raise ParamodError(t("'{dst}' existiert schon. Ich überschreibe nichts ungefragt.", dst=dst))
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(src), str(dst))
    state["mods"].setdefault(name, {"kind": kind, "source": None})["enabled"] = enabled
    save_state(state)


def _remove(name: str, state: dict, mods_dir: Path | None = None, game_dir: Path | None = None,
            kind: str | None = None) -> None:
    meta = state["mods"].get(name)
    kind = _kind_of(name, meta, kind, game_dir)
    if kind == "framework" and meta:
        if meta.get("enabled", True):
            gd = game_dir or find_game_dir()
            if meta.get("files") and not gd:
                raise ParamodError(t("Spielordner nicht gefunden – ohne den kann ich die Plugin-Dateien nicht löschen. Mit --game-dir angeben."))
            shared = _claimed_by_others(state, name)
            if gd:
                _remove_files(gd, [f for f in meta.get("files", []) if f not in shared], keep=KEEP_DIRS)
            md = mods_dir or find_mods_dir()
            for e in meta.get("mod_entries", []):
                if md:
                    _remove_path(md / e)
        _remove_path(DISABLED_FILES_DIR / name)
    else:
        for p in _locations(name, kind, mods_dir, game_dir):
            if p is not None:
                _remove_path(p)
    state["mods"].pop(name, None)


@traced("Mod löschen", "name", "kind")
def remove_mod(name: str, mods_dir: Path | None = None, game_dir: Path | None = None,
               kind: str | None = None) -> None:
    """Mod löschen – egal ob sie im Mods-Ordner, in BepInEx/plugins oder verteilt im Spielordner liegt.
    kind: Art laut list_mods(); hilft bei Mods, die paramod nicht selbst installiert hat."""
    if name.startswith("workshop:"):
        raise ParamodError(t(WORKSHOP_HINT))
    state = load_state()
    if is_game_data(name) and not (state["mods"].get(name) or {}).get("source"):
        raise ParamodError(t(GAME_DATA_HINT))
    _remove(name, state, mods_dir, game_dir, kind)
    state["labels"].pop(name, None)  # nur hier: Updates laufen über _remove und behalten den Namen
    _profiles_rename(state, name, None)  # weg ist weg, auch aus allen Profilen
    save_state(state)


# --------------------------------------------------------------------------- Anzeigenamen

def set_label(name: str, label: str | None) -> str | None:
    """Eigenen Anzeigenamen setzen. Ordner/Datei und Quellen-IDs bleiben, wie sie sind, damit Updates
    die Mod weiter finden. Leer oder gleich dem echten Namen = zurücksetzen. Gibt den neuen Namen zurück."""
    label = " ".join((label or "").split())[:120]
    state = load_state()
    if not label or label == name:
        state["labels"].pop(name, None)
        label = None
    else:
        state["labels"][name] = label
    save_state(state)
    return label


def move_label(old: str, new: str) -> None:
    """Update hat die Mod unter neuem Ordnernamen installiert: Anzeigenamen und Profil-Zugehörigkeit
    mitnehmen (sonst wäre die aktualisierte Mod in allen anderen Profilen plötzlich aus)."""
    if old == new:
        return
    state = load_state()
    if old in state["labels"] and new not in state["labels"]:
        state["labels"][new] = state["labels"].pop(old)
    _profiles_rename(state, old, new)
    save_state(state)


def _profiles_rename(state: dict, old: str, new: str | None) -> None:
    """Mod in allen Profil-Listen umbenennen (new=None: entfernen). Siehe paramod_profiles."""
    lst = (state.get("profiles") or {}).get("list") or {}
    for meta in lst.values():
        en = meta.get("enabled") if isinstance(meta, dict) else None
        if isinstance(en, list) and old in en:
            en.remove(old)
            if new and new not in en:
                en.append(new)
                en.sort()


def shown_name(m: dict) -> str:
    """Was die Oberfläche anzeigt: eigener Name > Workshop-Titel > Ordnername."""
    if m.get("label"):
        return m["label"]
    if m.get("workshop"):
        return m.get("title") or m["name"]
    return m["name"]


def locate(m: dict, mods_dir: Path | None = None, game_dir: Path | None = None) -> Path | None:
    """Wo die Mod (an oder aus) auf der Platte liegt. Bei Framework-Mods der Plugin-Ordner bzw. Parkplatz."""
    if m.get("path"):
        return Path(m["path"])
    name, kind = m["name"], m["kind"]
    if kind == "framework":
        if not m["enabled"]:
            return DISABLED_FILES_DIR / name
        meta = load_state()["mods"].get(name) or {}
        gd = game_dir or find_game_dir()
        if not gd:
            return None
        files = [Path(f) for f in meta.get("files", [])]
        plug = sorted({f.parts[2] for f in files
                       if len(f.parts) > 3 and [x.lower() for x in f.parts[:2]] == ["bepinex", "plugins"]})
        if plug:
            return _plugins_dir(gd) / plug[0]
        return (gd / files[0]) if files else gd
    active, parked = _locations(name, kind, mods_dir, game_dir)
    return active if m["enabled"] else parked


def reveal_path(path: Path) -> None:
    """Datei/Ordner im Dateimanager anzeigen (markiert), nicht nur den Ordner öffnen.
    Freedesktop-Standard ShowItems (Dolphin, Nautilus, Nemo, Thunar, Caja …); sonst Elternordner öffnen."""
    import subprocess
    path = Path(path)
    uri = path.absolute().as_uri()
    cmds = [["gdbus", "call", "--session", "--dest", "org.freedesktop.FileManager1",
             "--object-path", "/org/freedesktop/FileManager1",
             "--method", "org.freedesktop.FileManager1.ShowItems", f"['{uri}']", ""],
            ["dbus-send", "--session", "--print-reply", "--dest=org.freedesktop.FileManager1",
             "/org/freedesktop/FileManager1", "org.freedesktop.FileManager1.ShowItems",
             f"array:string:{uri}", "string:"]]
    for cmd in cmds:
        if not shutil.which(cmd[0]):
            continue
        try:
            if subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                              timeout=4).returncode == 0:
                return
        except (OSError, subprocess.TimeoutExpired):
            pass
    target = path.parent if path.parent.is_dir() else path
    try:
        subprocess.Popen(["xdg-open", str(target)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        print(t("Bitte selbst öffnen: {url}", url=target))


def list_mods(mods_dir: Path | None = None, game_dir: Path | None = None) -> list[dict]:
    """Alle Mods als Liste von Dicts: name, kind, enabled, managed, version, source, update_url."""
    state = load_state()
    md = Path(mods_dir) if mods_dir else find_mods_dir()
    gd = Path(game_dir) if game_dir else find_game_dir()
    out: dict[str, dict] = {}

    def add(name, kind, enabled, managed_by_steam=False):
        meta = state["mods"].get(name) or {}
        out[name] = {"name": name, "kind": kind, "enabled": enabled,
                     "managed": bool(meta), "workshop": managed_by_steam,
                     "version": meta.get("version"), "update_url": meta.get("update_url"),
                     "source": meta.get("source"), "nexus": meta.get("nexus"),
                     "curseforge": meta.get("curseforge"),
                     "label": state["labels"].get(name),
                     "workshop_id": None, "title": None}

    # Was eine Framework-Mod mitgebracht hat, zählt zu ihr und nicht als eigene (fremde) Mod.
    owned_plugins: set[str] = set()
    owned_entries: set[str] = set()
    for name, meta in state["mods"].items():
        if meta.get("kind") == "framework":
            pl, en = _framework_owned(meta)
            owned_plugins |= pl
            owned_entries |= en

    def is_mod(n): return n.endswith((".mod", ".paralives")) or n in state["mods"]
    if md and md.is_dir():
        for p in md.iterdir():
            if is_game_data(p.name) and not (state["mods"].get(p.name) or {}).get("source"):
                continue  # Saves/Optionen des Spiels, keine Mod
            if is_mod(p.name) and p.name not in owned_entries:
                add(p.name, "mod", True)
    if DISABLED_DIR.is_dir():
        for p in DISABLED_DIR.iterdir():
            add(p.name, "mod", False)
    loader_dirs = {l.get("plugin_dir") for l in LOADERS.values()}
    if gd and _plugins_dir(gd).is_dir():
        for p in _plugins_dir(gd).iterdir():
            if p.name not in loader_dirs and p.name not in owned_plugins:
                add(p.name, "plugin", True)
    if DISABLED_PLUGINS_DIR.is_dir():
        for p in DISABLED_PLUGINS_DIR.iterdir():
            add(p.name, "plugin", False)
    for name, meta in state["mods"].items():
        if meta.get("kind") == "framework":
            add(name, "framework", meta.get("enabled", True))
    for item in workshop_items():
        add(f"workshop:{item.name}", "workshop", True, managed_by_steam=True)
        out[f"workshop:{item.name}"].update(
            workshop_id=item.name, path=str(item),
            title=state.get("workshop_titles", {}).get(item.name))
    return sorted(out.values(), key=lambda m: (m["kind"] == "workshop", m["name"].lower()))


# --------------------------------------------------------------------------- Loader (BepInEx & Co.)

def loader_installed(key: str, game_dir: Path | None) -> bool:
    return bool(game_dir) and all((game_dir / m).exists() for m in LOADERS[key]["markers"])


def bepinex_installed(game_dir: Path | None) -> bool:
    return loader_installed("bepinex", game_dir)


def loader_latest(key: str) -> tuple[str, str]:
    """(Version, Download-URL) des neuesten stabilen Releases auf GitHub.
    Bei BepInEx die Windows-x64-Variante, weil Paralives unter Proton läuft."""
    info = LOADERS[key]
    try:
        req = urllib.request.Request(f"https://api.github.com/repos/{info['repo']}/releases?per_page=40",
                                     headers={"User-Agent": USER_AGENT,
                                              "Accept": "application/vnd.github+json"})
        with urllib.request.urlopen(req, timeout=20) as r:
            releases = json.load(r)
        for rel in releases:
            tag = rel.get("tag_name", "").lstrip("v")
            if rel.get("prerelease") or rel.get("draft") or not tag.startswith(info["tag_prefix"]):
                continue
            for a in rel.get("assets", []):
                if info["asset"](a["name"]):
                    return tag, a["browser_download_url"]
    except Exception as e:  # noqa: BLE001 – Netz weg/Rate-Limit: dann eben Fallback
        log.warning("GitHub-Releases für %s nicht abrufbar, nehme Fallback-Version: %s: %s",
                    key, type(e).__name__, e)
    return info["fallback"]


@traced("Loader-Zip entpacken", "key", "archive", "version")
def install_loader_zip(key: str, archive: Path, game_dir: Path | None = None,
                       version: str | None = None) -> list[str]:
    """Loader-Zip in den Spielordner mergen und die geschriebenen Dateien merken."""
    gd = ensure_game_dir(game_dir)
    if not zipfile.is_zipfile(archive):
        raise ParamodError(t("{archive} ist kein Zip.", archive=archive))
    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(archive) as zf:
            _safe_extract(zf, Path(tmp))
        files = _merge_into(_unwrap(Path(tmp)), gd)
    state = load_state()
    old = set(state["loaders"].get(key, {}).get("files", []))
    state["loaders"][key] = {"version": version, "files": sorted(old | set(files)),
                             "source": str(archive),
                             "installed_at": time.strftime("%Y-%m-%dT%H:%M:%S")}
    save_state(state)
    return files


@traced("Loader installieren", "key")
def install_loader(key: str, game_dir: Path | None = None, progress=None) -> str:
    """Loader von GitHub laden und installieren, fehlende Voraussetzungen gleich mit."""
    gd = ensure_game_dir(game_dir)
    req = LOADERS[key]["requires"]
    if req and not loader_installed(req, gd):
        install_loader(req, gd, progress)
    version, url = loader_latest(key)
    archive = download(url, progress=progress)
    install_loader_zip(key, archive, gd, version)
    return version


def install_bepinex(game_dir: Path | None = None, progress=None) -> str:
    return install_loader("bepinex", game_dir, progress)


def install_recommended(game_dir: Path | None = None, progress=None) -> list[str]:
    """Alles Empfohlene installieren, was noch fehlt. Gibt 'Titel Version' je Installation zurück."""
    gd = ensure_game_dir(game_dir)
    done = []
    for key, info in LOADERS.items():
        if info["recommended"] and not loader_installed(key, gd):
            done.append(f"{info['title']} {install_loader(key, gd, progress)}")
    return done


# BepInEx-Grundgerüst: bleibt stehen, wenn eine Mod geht, auch wenn es danach leer ist.
KEEP_DIRS = {"BepInEx", "BepInEx/plugins", "BepInEx/config", "BepInEx/patchers", "BepInEx/core"}


def _prune_empty_dirs(game_dir: Path, files: list[str], keep: set[str] = frozenset()) -> None:
    """Leer gewordene Ordner aufräumen (tiefste zuerst). Spielordner und keep bleiben."""
    keep_paths = {game_dir / k for k in keep}
    dirs = {(game_dir / rel).parent for rel in files}
    for d in sorted(dirs, key=lambda d: len(d.parts), reverse=True):
        while d != game_dir and d not in keep_paths and d.is_dir() and not any(d.iterdir()):
            d.rmdir()
            d = d.parent


def _remove_files(game_dir: Path, files: list[str], keep: set[str] = frozenset()) -> None:
    for rel in files:
        p = game_dir / rel
        if p.is_file() or p.is_symlink():
            p.unlink()
    _prune_empty_dirs(game_dir, files, keep)


@traced("Loader entfernen", "key")
def uninstall_loader(key: str, game_dir: Path | None = None) -> None:
    """Nur die Dateien löschen, die der Loader selbst mitgebracht hat. Plugins/Configs bleiben."""
    gd = ensure_game_dir(game_dir)
    state = load_state()
    meta = state["loaders"].pop(key, None)
    if not meta:
        raise ParamodError(t("{key} wurde nicht über paramod installiert. Ich lösche nichts auf Verdacht.", key=key))
    _remove_files(gd, meta.get("files", []))
    save_state(state)


def loader_status(game_dir: Path | None = None) -> list[dict]:
    gd = Path(game_dir) if game_dir else find_game_dir()
    state = load_state()
    out = []
    for key, info in LOADERS.items():
        meta = state["loaders"].get(key, {})
        out.append({"key": key, "title": info["title"], "installed": loader_installed(key, gd),
                    "managed": bool(meta), "version": meta.get("version"),
                    "about": info["about"], "license": info["license"],
                    "url": f"https://github.com/{info['repo']}"})
    return out


def launch_option_set() -> bool | None:
    """Prüft (nur lesend), ob in Steams localconfig.vdf die winhttp-Startoption für Paralives steht.
    None = konnte es nicht herausfinden."""
    found_any = False
    for root in steam_roots():
        for cfg in (root / "userdata").glob("*/config/localconfig.vdf"):
            text = cfg.read_text(errors="ignore")
            m = re.search(r'"%s"\s*\{' % APP_ID, text)
            if not m:
                continue
            found_any = True
            depth, i = 1, m.end()
            while i < len(text) and depth:
                depth += {"{": 1, "}": -1}.get(text[i], 0)
                i += 1
            block = text[m.end():i]
            lo = re.search(r'"LaunchOptions"\s+"((?:[^"\\]|\\.)*)"', block)
            if lo and "winhttp=n,b" in lo.group(1).replace('\\"', '"'):
                return True
    return False if found_any else None


def open_url(url: str) -> None:
    """Link im Standardbrowser bzw. steam:// im Steam-Client öffnen."""
    import subprocess
    try:
        subprocess.Popen(["xdg-open", url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        print(t("Bitte selbst öffnen: {url}", url=url))


# --------------------------------------------------------------------------- Draht zur laufenden GUI

def gui_socket() -> Path:
    """Unix-Socket, auf dem eine laufende GUI lauscht (eine pro Nutzer)."""
    run = os.environ.get("XDG_RUNTIME_DIR")
    base = Path(run) if run and Path(run).is_dir() else STATE_DIR
    return base / "paramod-gui.sock"


def send_to_gui(command: str, timeout: float = 5.0) -> bool:
    """Eine Zeile an die laufende GUI schicken (z. B. 'nxm nxm://…' oder 'show').
    True, wenn sie es angenommen hat; False, wenn keine GUI läuft oder sie nicht antwortet."""
    return gui_request(command, timeout) == "ok"


def gui_request(command: str, timeout: float = 5.0) -> str | None:
    """Wie send_to_gui, gibt aber die Antwortzeile zurück (None = keine GUI erreichbar)."""
    import socket
    path = gui_socket()
    if not path.exists():
        return None
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
            sock.settimeout(timeout)
            sock.connect(str(path))
            sock.sendall(command.strip().encode() + b"\n")
            reply = b""
            while not reply.endswith(b"\n"):
                chunk = sock.recv(256)
                if not chunk:
                    break
                reply += chunk
    except OSError:
        return None
    return reply.decode("utf-8", "replace").strip()


def _nexus():
    try:
        import paramod_nexus
    except ImportError as e:  # Datei fehlt neben paramod.py
        raise ParamodError(t("Nexus-Modul fehlt ({e}). install.sh nochmal laufen lassen.", e=e))
    return paramod_nexus


# --------------------------------------------------------------------------- CLI

def _cli_progress(done: int, total: int) -> None:
    if total:
        print(f"\r  {done * 100 // total:3d} %", end="", flush=True)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="paramod", description=t("Paralives Mod Manager (Linux/Proton)"))
    ap.add_argument("--mods-dir", help=t("Mods-Ordner manuell setzen (überschreibt Auto-Erkennung)"))
    ap.add_argument("--game-dir", help=t("Spielordner manuell setzen (für BepInEx/Script-Mods)"))
    ap.add_argument("--version", action="version", version=f"paramod {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("install", help=t("Mod aus .zip, Ordner, .paralives oder .dll installieren"))
    p.add_argument("source")
    p.add_argument("--name", help=t("Ordnername im Ziel"))
    p.add_argument("--mod-version", dest="mod_version")
    p.add_argument("--update-url", help=t("Für spätere Auto-Updates (noch ohne Funktion)"))
    p.add_argument("--force", action="store_true")
    p.add_argument("--keep-name", action="store_true", help=t("Kein .mod an Ordnernamen anhängen"))
    p.add_argument("--kind", choices=["mod", "plugin", "framework"], help=t("Erkennung überstimmen"))
    p.add_argument("--no-deps", action="store_true", help=t("BepInEx nicht automatisch mitinstallieren"))
    p.add_argument("--allow-suspicious", action="store_true",
                   help=t("Trotz Warnungen der Prüfung installieren (Programme, Skripte …). "
                          "Kaputte Archive (../, Symlinks, Zip-Bomben) bleiben gesperrt."))
    sp = sub.add_parser("scan", help=t("Mod-Archiv/Ordner grob prüfen, ohne zu installieren (kein Virenscanner)"))
    sp.add_argument("sources", nargs="+")

    for cmd, h in (("enable", t("Mod(s) aktivieren")), ("disable", t("Mod(s) deaktivieren")),
                   ("remove", t("Mod(s) löschen"))):
        sub.add_parser(cmd, help=h).add_argument("names", nargs="+")

    sub.add_parser("list", help=t("Mods anzeigen"))
    rp = sub.add_parser("rename", help=t("Anzeigenamen setzen (Ordner und Updates bleiben unberührt)"))
    rp.add_argument("name")
    rp.add_argument("label", nargs="?", help=t("leer = zurücksetzen"))
    ckp = sub.add_parser("check", help=t("Konflikte und kaputte Mods suchen"))
    ckp.add_argument("--all", action="store_true", help=t("auch ignorierte Probleme zeigen"))
    ckp.add_argument("--unignore-all", action="store_true", help=t("alle ignorierten Probleme wieder einblenden"))
    bp = sub.add_parser("backup", help=t("Alle Mods samt Namen und Quellen sichern/einspielen"))
    bsub = bp.add_subparsers(dest="bcmd", required=True)
    bsub.add_parser("export").add_argument("target", nargs="?", help=t("Zieldatei (.zip)"))
    bi = bsub.add_parser("import")
    bi.add_argument("source")
    bi.add_argument("--overwrite", action="store_true", help=t("vorhandene Mods überschreiben"))
    pp = sub.add_parser("profile", help=t("Profile: mehrere Mod-Sets anlegen und umschalten"))
    psub = pp.add_subparsers(dest="pcmd", required=True)
    psub.add_parser("list", help=t("Profile anzeigen"))
    pc = psub.add_parser("create", help=t("Neues Profil (leer, alle Mods aus)"))
    pc.add_argument("name")
    pc.add_argument("--copy", action="store_true", help=t("Mod-Set des aktiven Profils übernehmen"))
    pc.add_argument("--switch", action="store_true", help=t("gleich zum neuen Profil wechseln"))
    psub.add_parser("switch", help=t("Zu einem Profil wechseln")).add_argument("profile")
    prn = psub.add_parser("rename", help=t("Profil umbenennen"))
    prn.add_argument("profile")
    prn.add_argument("name")
    pdu = psub.add_parser("duplicate", help=t("Profil kopieren"))
    pdu.add_argument("profile")
    pdu.add_argument("name", nargs="?")
    psub.add_parser("delete", help=t("Profil löschen (Mods bleiben)")).add_argument("profile")
    sub.add_parser("nxm", help=t("nxm://-Link von Nexus verarbeiten (ruft der Browser auf)")
                   ).add_argument("url")

    np_ = sub.add_parser("nexus", help=t("Nexus Mods: API-Key, Updates, Verknüpfungen"))
    nsub = np_.add_subparsers(dest="ncmd", required=True)
    nk = nsub.add_parser("key", help=t("API-Key setzen/prüfen (ohne Argument: Status)"))
    nk.add_argument("key", nargs="?")
    nk.add_argument("--remove", action="store_true", help=t("gespeicherten Key löschen"))
    nsub.add_parser("check", help=t("Nach Updates suchen")).add_argument(
        "--all", action="store_true", help=t("jede Mod einzeln fragen statt updated.json"))
    nl = nsub.add_parser("link", help=t("Mod mit Nexus-Seite verknüpfen"))
    nl.add_argument("name")
    nl.add_argument("ref", help=t("Mod-ID oder https://www.nexusmods.com/paralives/mods/<ID>"))
    nsub.add_parser("identify", help=t("Mods per MD5 der Original-Zip bei Nexus erkennen")
                    ).add_argument("names", nargs="*", help=t("leer = alle unverknüpften"))
    nsub.add_parser("update", help=t("Update holen (ohne Premium: öffnet die Dateiseite)")
                    ).add_argument("name")
    nsub.add_parser("register", help=t("paramod als nxm://-Handler eintragen"))

    sp = sub.add_parser("search", help=t("Mods auf Nexus/CurseForge suchen"))
    sp.add_argument("term", nargs="*")
    sp.add_argument("--source", choices=["nexus", "curseforge"], default="nexus")
    sp.add_argument("--sort", default="popular", type=str.lower, choices=list(SORT_ALIASES),
                    help="popular, downloads, new, updated, name")
    sp.add_argument("--page", type=int, default=1)

    cp = sub.add_parser("curseforge", help=t("CurseForge: API-Key, Installieren, Updates"))
    csub = cp.add_subparsers(dest="ccmd", required=True)
    ck = csub.add_parser("key", help=t("API-Key setzen/prüfen (ohne Argument: Status)"))
    ck.add_argument("key", nargs="?")
    ck.add_argument("--remove", action="store_true")
    csub.add_parser("install", help=t("Mod per CurseForge-ID installieren")).add_argument("mod_id", type=int)
    csub.add_parser("check", help=t("Updates suchen"))
    csub.add_parser("update", help=t("Update holen")).add_argument("name")

    wp = sub.add_parser("workshop", help=t("Steam-Workshop-Abos anzeigen/öffnen"))
    wsub = wp.add_subparsers(dest="wcmd", required=True)
    wsub.add_parser("list")
    for cmd, h in (("open", t("Workshop-Seite im Steam-Client öffnen")),
                   ("unsubscribe", t("Workshop-Seite öffnen, dort „Abonniert“ anklicken = kündigen"))):
        wsub.add_parser(cmd, help=h).add_argument("id")
    rsp = sub.add_parser("reset", help=t("Alles löschen (Mods, Script-Mods, Loader, Caches), Spielstände bleiben"))
    rsp.add_argument("--only", nargs="+", choices=["mods", "scripts", "cache"],
                     help=t("nur diese Gruppen (Standard: alle)"))
    rsp.add_argument("--yes", action="store_true", help=t("wirklich löschen (ohne: nur anzeigen)"))
    rsp.add_argument("--backup", help=t("vorher alle Mods in diese Zip sichern"))
    sub.add_parser("where", help=t("Erkannte Pfade anzeigen"))
    lgp = sub.add_parser("log", help=t("Logdatei anzeigen, öffnen oder als Bug-Report ausgeben"))
    lgp.add_argument("-n", "--lines", type=int, default=40, help=t("so viele Zeilen vom Ende zeigen"))
    lgp.add_argument("--report", action="store_true",
                     help=t("Bericht für Bug-Reports ausgeben (System, Version, Log-Ende, Keys geschwärzt)"))
    lgp.add_argument("--open", action="store_true", help=t("Logdatei im Standard-Editor öffnen"))
    lgp.add_argument("--path", action="store_true", help=t("nur den Pfad der Logdatei ausgeben"))
    gp = sub.add_parser("gui", help=t("Grafische Oberfläche starten"))
    gp.add_argument("--tk", action="store_true", help=t("schlichte Tkinter-Oberfläche statt Qt erzwingen"))

    lp = sub.add_parser("loader", help=t("BepInEx & Abhängigkeiten verwalten"))
    lsub = lp.add_subparsers(dest="lcmd", required=True)
    lsub.add_parser("status")
    li = lsub.add_parser("install", help=t("Von GitHub laden ('all' = alles Empfohlene)"))
    li.add_argument("key", choices=list(LOADERS) + ["all"])
    li.add_argument("--zip", help=t("Loader aus lokaler Zip-Datei installieren"))
    lsub.add_parser("uninstall").add_argument("key", choices=list(LOADERS))

    args = ap.parse_args(argv)
    md = Path(args.mods_dir).expanduser() if args.mods_dir else None
    gd = Path(args.game_dir).expanduser() if args.game_dir else None
    if args.cmd != "log":  # „paramod log“ soll das Log lesen, nicht selbst vollschreiben
        plog.setup(args.cmd, __version__)
        # Nur Befehl + Unterbefehl, nie die Argumente: „paramod nexus key <KEY>“ gehört nicht ins Log.
        subcmd = next((getattr(args, a) for a in ("bcmd", "pcmd", "ncmd", "ccmd", "wcmd", "lcmd")
                       if getattr(args, a, None)), "")
        log.info("Befehl: paramod %s", f"{args.cmd} {subcmd}".strip())
    global confirm_suspicious
    if args.cmd != "nxm" and sys.stdin.isatty() and sys.stdout.isatty():
        confirm_suspicious = _cli_confirm  # ohne Terminal (Browser, Skript) wird nicht gefragt
    try:
        _run(args, md, gd)
    except ParamodError as e:
        plog.log_error(e, f"paramod {args.cmd}")
        sys.exit(t("Fehler: {e}", e=e))
    except KeyboardInterrupt:
        log.info("Abgebrochen (Strg+C)")
        sys.exit(130)
    except Exception as e:  # noqa: BLE001 – echter Bug: Traceback ins Log UND aufs Terminal
        plog.log_error(e, f"paramod {args.cmd}")
        import traceback
        traceback.print_exc()
        sys.exit(t("\nDas war ein Bug, kein Feature. Details stehen im Log: {path}\n"
                   "Für einen Bug-Report: paramod log --report", path=plog.LOG_FILE))


def _cli_confirm(err: SuspiciousContent) -> bool:
    print(t("Achtung: „{name}“ enthält Dateien, die in einer Paralives-Mod ungewöhnlich sind:",
            name=err.source.name))
    print(scan.summary(err.findings))
    print("\n" + scan.disclaimer())
    try:
        answer = input(t("Trotzdem installieren? [j/N] ")).strip().lower()
    except EOFError:
        return False
    return answer in ("j", "ja", "y", "yes")


def _run_scan(args) -> None:
    for src in args.sources:
        p = Path(src).expanduser()
        if not p.exists():
            print(t("{src} existiert nicht.", src=p))
            continue
        found = scan.scan_path(p)
        bad, warn = scan.blocking(found), scan.warnings(found)
        if bad:
            print(t("{name}: GESPERRT, würde nicht installiert:", name=p.name))
            print(scan.summary(bad, limit=50))
        if warn:
            print(t("{name}: {n} Warnung(en), Installation nur nach Rückfrage:", name=p.name, n=len(warn)))
            print(scan.summary(warn, limit=50))
        if not found:
            print(t("{name}: nichts gemeldet. Das heißt nicht, dass die Datei sicher ist.", name=p.name))
    print("\n" + scan.disclaimer())


def _run(args, md, gd) -> None:
    if args.cmd == "scan":
        _run_scan(args)
    elif args.cmd == "install":
        name = install_mod(args.source, md, gd, args.name, args.mod_version, args.update_url,
                           args.force, args.keep_name, args.kind, auto_deps=not args.no_deps,
                           allow_suspicious=args.allow_suspicious)
        print(t("Installiert: {name}", name=name))
        nx = _nexus()
        if nx.get_key() and Path(args.source).expanduser().is_file():
            try:
                hit = nx.identify(name)
                if hit:
                    print(t("Bei Nexus erkannt: {x0} – Updates werden geprüft.", x0=hit['mod'].get('name')))
            except ParamodError as e:
                print(t("(Nexus-Erkennung übersprungen: {e})", e=e))
    elif args.cmd in ("enable", "disable"):
        for n in args.names:
            try:
                set_enabled(n, args.cmd == "enable", md, gd)
                print(t("Aktiviert: {n}", n=n) if args.cmd == "enable" else t("Deaktiviert: {n}", n=n))
            except ParamodError as e:
                print(e)
    elif args.cmd == "remove":
        for n in args.names:
            try:
                remove_mod(n, md, gd)
                print(t("Entfernt: {n}", n=n))
            except ParamodError as e:
                print(e)
    elif args.cmd == "rename":
        if args.name not in {m["name"] for m in list_mods(md, gd)}:
            raise ParamodError(t("'{name}' kenne ich nicht.", name=args.name))
        new = set_label(args.name, args.label)
        print(t("„{name}“ heißt jetzt „{label}“.", name=args.name, label=new) if new
              else t("„{name}“ heißt wieder wie sein Ordner.", name=args.name))
    elif args.cmd == "check":
        import paramod_check
        if args.unignore_all:
            print(t("{n} ignorierte(s) Problem(e) wieder eingeblendet.", n=paramod_check.unignore_all()))
        res = paramod_check.check(mods_dir=md, game_dir=gd)
        shown = [pr for pr in res["problems"] if args.all or not pr["ignored"]]
        if not shown:
            print(t("Nichts gefunden. Was nicht heißt, dass nichts ist."))
        for pr in shown:
            tag = "IGN" if pr["ignored"] else pr["level"].upper()
            print(f"[{tag:5}] {pr['title']}\n        " + pr["detail"].replace("\n", "\n        "))
        if res["ignored"] and not args.all:
            print("\n" + t("{n} ignoriert (paramod check --all zeigt sie).", n=res["ignored"]))
        print("\n" + t("Nicht erkennbar:"))
        for b in paramod_check.BLIND_SPOTS:
            print("  - " + t(b))
    elif args.cmd == "profile":
        _run_profile(args, md, gd)
    elif args.cmd == "backup":
        import paramod_backup as bk
        if args.bcmd == "export":
            res = bk.export_backup(Path(args.target or bk.default_name()), md, gd, progress=_cli_progress)
            print(t("\nGesichert: {n} Mods in {path}", n=res["mods"], path=res["path"]))
        else:
            res = bk.import_backup(args.source, overwrite=args.overwrite, mods_dir=md, game_dir=gd)
            print(t("Eingespielt: {n} Mods.", n=len(res["restored"])))
            if res.get("profiles"):
                print(t("{n} Profil(e) dazu.", n=res["profiles"]))
            for n, why in res["skipped"]:
                print(t("  übersprungen: {n} ({why})", n=n, why=why))
    elif args.cmd == "reset":
        import paramod_reset as rs
        items = rs.plan(args.only or rs.GROUPS, md, gd)
        for it in items:
            print(f"  [{it['group']}] {it['path']}  ({rs.human_size(it['bytes'])}, {it['what']})")
        total = rs.human_size(sum(i["bytes"] for i in items))
        print(t("{n} Einträge, zusammen {size}", n=len(items), size=total))
        if not items or not args.yes:
            if items:
                print(t("Nur angezeigt. Mit --yes wird wirklich gelöscht. Spielstände bleiben immer."))
            return
        if rs.game_running():
            raise ParamodError(t("Paralives läuft noch. Erst das Spiel beenden, dann zurücksetzen."))
        if args.backup:
            import paramod_backup as bk
            res = bk.export_backup(Path(args.backup), md, gd, progress=_cli_progress)
            print(t("\nGesichert: {n} Mods in {path}", n=res["mods"], path=res["path"]))
        res = rs.execute(items, md, gd)
        print(t("Zurückgesetzt: {n} Einträge gelöscht, {size} frei.", n=res["removed"],
                size=rs.human_size(res["bytes"])))
        for p, e in res["errors"]:
            print(t("  nicht gelöscht: {p} ({e})", p=p, e=e))
    elif args.cmd == "list":
        mods = list_mods(md, gd)
        if not mods:
            print(t("Keine Mods. Ein Spiel, so rein wie dein Browserverlauf. Vermutlich."))
        for m in mods:
            status = t("AN ") if m["enabled"] else t("AUS")
            if m["workshop"]:
                status = "WS "
            ver = f"  v{m['version']}" if m["version"] else ""
            tag = "" if m["managed"] or m["workshop"] else "  (extern/manuell)"
            if m["workshop"] and m["title"]:
                tag = f"  „{m['title']}“"
            if m["nexus"]:
                tag += f"  [Nexus {m['nexus']['mod_id']}]"
                if m["nexus"].get("latest"):
                    tag += t("  UPDATE: {x0}", x0=m['nexus']['latest'].get('version') or t('neue Datei'))
            if m["label"]:
                tag = f"  „{m['label']}“" + ("" if m["workshop"] else tag)
            print(f"[{status}] {m['name']}  <{m['kind']}>{ver}{tag}")
    elif args.cmd == "where":
        print(t("Steam-Bibliotheken:"))
        for lib in steam_libraries():
            print(f"  {lib}")
        print(t("Mods-Ordner:  {x0}", x0=md or find_mods_dir() or t('(nicht gefunden)')))
        print(t("Spielordner:  {x0}", x0=gd or find_game_dir() or t('(nicht gefunden)')))
        print(t("Deaktiviert:  {DISABLED_DIR}", DISABLED_DIR=DISABLED_DIR))
        print(t("State-Datei:  {STATE_FILE}", STATE_FILE=STATE_FILE))
        print(t("Logdatei:     {path}", path=plog.LOG_FILE))
    elif args.cmd == "log":
        _run_log(args)
    elif args.cmd == "gui":
        # Erst die Qt-Oberfläche (Glas-Look, Vorschaubilder). Ohne PySide6 die alte Tkinter-GUI.
        if not args.tk and os.environ.get("PARAMOD_GUI", "").lower() != "tk":
            try:
                import paramod_qt
            except ImportError as e:
                print(t("Hinweis: Qt-Oberfläche nicht verfügbar ({e}). Nehme die schlichte Tkinter-GUI.\n  Für den Glas-Look: ./install.sh erneut ausführen oder PySide6 installieren (python3-pyside6 bzw. pyside6).", e=e), file=sys.stderr)
            else:
                paramod_qt.main()
                return
        try:
            import paramod_gui
        except ImportError as e:
            raise ParamodError(t("GUI geht nicht ({e}). Weder PySide6 noch Tkinter da: python3-tk (Debian/Ubuntu), python3-tkinter (Fedora), tk (Arch).", e=e))
        paramod_gui.main()
    elif args.cmd == "nxm":
        # Läuft die GUI schon, macht sie das (mit Fortschritt, Warteschlange, Fehlern im Fenster).
        # Sonst wie früher selbst installieren und per Desktop-Benachrichtigung melden.
        if send_to_gui(f"nxm {args.url.strip()}"):
            return
        nx = _nexus()
        nx.log(t("Link erhalten (ohne GUI)"), args.url.strip().split("?")[0])
        try:
            name = nx.handle_nxm(args.url)
            nx.notify(t("Mod installiert"), t("{name} ist drin. Gern geschehen.", name=name))
        except Exception as e:  # auch urllib-/OS-Fehler, nicht nur unsere eigenen
            nx.notify(t("Nexus-Download fehlgeschlagen"),
                      str(e) if isinstance(e, ParamodError) else f"{type(e).__name__}: {e}", error=True)
            raise
    elif args.cmd == "nexus":
        _run_nexus(args)
    elif args.cmd == "search":
        _run_search(args)
    elif args.cmd == "curseforge":
        _run_curseforge(args)
    elif args.cmd == "workshop":
        items = workshop_items()
        if args.wcmd == "list":
            titles = workshop_titles([i.name for i in items])
            if not items:
                print(t("Keine Workshop-Abos gefunden."))
            for i in items:
                print(f"{i.name}  {titles.get(i.name, '(Titel unbekannt)')}\n    {i}")
            print(t("\nAn/Aus: im Spiel unter Hauptmenü → Mods. Kündigen: paramod workshop unsubscribe <ID>"))
        else:
            if not args.id.isdigit():
                raise ParamodError(t("Workshop-IDs sind Zahlen. Siehe 'paramod workshop list'."))
            open_url(workshop_page(args.id))
            if args.wcmd == "unsubscribe":
                print(t("Steam öffnet die Workshop-Seite. Dort auf „Abonniert“ klicken, dann löscht Steam die Mod selbst. Alternativ im Spiel: Hauptmenü → Mods → Mülleimer."))
    elif args.cmd == "loader":
        if args.lcmd == "status":
            for l in loader_status(gd):
                v = f" v{l['version']}" if l["version"] else ""
                print(f"{l['title']}: " + (t("installiert") + v if l["installed"] else t("nicht installiert")))
            lo = launch_option_set()
            print(t("Steam-Startoption: ") + t({True: "gesetzt", False: "FEHLT", None: "unbekannt"}[lo]))
            if lo is not True:
                print(t("  In Steam → Paralives → Eigenschaften → Startoptionen:\n  {PROTON_LAUNCH_OPTION}", PROTON_LAUNCH_OPTION=PROTON_LAUNCH_OPTION))
        elif args.lcmd == "install":
            if args.key == "all":
                done = install_recommended(gd, progress=_cli_progress)
                print(t("\nInstalliert: ") + (", ".join(done) if done else t("nichts, war schon alles da.")))
            elif args.zip:
                install_loader_zip(args.key, Path(args.zip).expanduser(), gd)
                print(t("{x0} aus {zip} installiert.", x0=LOADERS[args.key]['title'], zip=args.zip))
            else:
                print(t("Lade {x0} von GitHub …", x0=LOADERS[args.key]['title']))
                v = install_loader(args.key, gd, progress=_cli_progress)
                print(t("\n{x0} {v} installiert.", x0=LOADERS[args.key]['title'], v=v))
            if launch_option_set() is not True:
                print(t("Jetzt noch die Steam-Startoption setzen:\n  {PROTON_LAUNCH_OPTION}", PROTON_LAUNCH_OPTION=PROTON_LAUNCH_OPTION))
        elif args.lcmd == "uninstall":
            uninstall_loader(args.key, gd)
            print(t("{x0} entfernt (Plugins und Configs bleiben liegen).", x0=LOADERS[args.key]['title']))


def _run_log(args) -> None:
    if args.path:
        print(plog.LOG_FILE)
    elif args.report:
        print(plog.report())
    elif not plog.LOG_FILE.exists():
        print(t("Noch kein Log da ({path}). Glückwunsch, offenbar ist noch nichts passiert.", path=plog.LOG_FILE))
    elif args.open:
        open_url(str(plog.LOG_FILE))
    else:
        print(t("Logdatei: {path}", path=plog.LOG_FILE))
        print("\n".join(plog.tail(max(1, args.lines))))
        print(t("\nFür einen Bug-Report: paramod log --report (Keys und Home-Pfad sind geschwärzt)."))


def _run_profile(args, md, gd) -> None:
    import paramod_profiles as pr

    def find(ref: str) -> str:
        profs = pr.list_profiles(md, gd)
        for p in profs:
            if ref == p["id"] or ref.casefold() == p["name"].casefold():
                return p["id"]
        raise ParamodError(t("Profil „{name}“ kenne ich nicht.", name=ref))

    def report(res: dict | None) -> None:
        if not res:
            return
        print()
        print(t("{on} Mod(s) aktiviert, {off} deaktiviert.", on=res["enabled"], off=res["disabled"]))
        for n, e in res["errors"]:
            print(f"  ! {n}: {e}")

    if args.pcmd == "list":
        for p in pr.list_profiles(md, gd):
            mark = "*" if p["active"] else " "
            print(f"{mark} {p['name']}  " + t("({n} von {total} Mods an)", n=p["count"], total=p["total"]))
        print(t("Workshop-Mods und BepInEx gelten für alle Profile."))
    elif args.pcmd == "create":
        pid = pr.create(args.name, copy_from=pr.active_id() if args.copy else None, mods_dir=md, game_dir=gd)
        print(t("Profil „{name}“ angelegt.", name=args.name))
        if args.switch:
            report(pr.switch(pid, md, gd, progress=_cli_progress))
            print(t("Aktiv: {name}", name=args.name))
    elif args.pcmd == "switch":
        pid = find(args.profile)
        res = pr.switch(pid, md, gd, progress=_cli_progress)
        if res.get("same"):
            print(t("Ist schon aktiv."))
        else:
            report(res)
            print(t("Aktiv: {name}", name=next(p["name"] for p in pr.list_profiles(md, gd) if p["id"] == pid)))
    elif args.pcmd == "rename":
        print(t("Heißt jetzt „{x}“.", x=pr.rename(find(args.profile), args.name)))
    elif args.pcmd == "duplicate":
        pid = pr.duplicate(find(args.profile), args.name, md, gd)
        print(t("Profil „{name}“ angelegt.", name=next(p["name"] for p in pr.list_profiles(md, gd)
                                                      if p["id"] == pid)))
    elif args.pcmd == "delete":
        report(pr.delete(find(args.profile), md, gd, progress=_cli_progress))
        print(t("Profil gelöscht. Die Mods sind noch da."))


def _run_nexus(args) -> None:
    nx = _nexus()
    if args.ncmd == "key":
        if args.remove:
            nx.set_key(None)
            print(t("Nexus-Key gelöscht."))
            return
        key = args.key or nx.get_key()
        if not key:
            print(t("Kein Key gesetzt. Kostenlos holen (ohne Premium): {key_page}\nDann: paramod nexus key <DEIN-KEY>", key_page=nx.KEY_PAGE))
            return
        user = nx.validate_key(key)
        if args.key:
            nx.set_key(key, user)
            print(t("Key gespeichert in {key_file} (nur für dich lesbar).", key_file=nx.KEY_FILE))
        print(t("Angemeldet als {x0}, Premium: {x1}.", x0=user.get('name'), x1=t('ja') if user.get('is_premium') else t('nein')))
        h = nx.nxm_handler()
        print(t("nxm://-Handler: {x0}", x0=h or t('keiner'))
              + ("" if h == nx.NXM_DESKTOP else t("  →  'paramod nexus register' für Ein-Klick-Downloads")))
    elif args.ncmd == "check":
        res = nx.check_updates(force_all=args.all)
        if not res:
            print(t("Keine Mod ist mit Nexus verknüpft. Über nxm:// installieren, 'paramod nexus identify' oder 'paramod nexus link'."))
        for r in res:
            mark = "UPDATE" if r["update"] else t("aktuell")
            ver = f"{r['installed'] or '?'} → {r['latest'] or t('neue Datei')}" if r["update"] else (r["installed"] or "")
            print(f"[{mark:7}] {r['name']}  {ver}")
        if any(r["update"] for r in res):
            print(t("Holen: paramod nexus update <Name>"))
        if nx.rate_limits:
            print(t("(Nexus-Kontingent heute noch: {x0})", x0=nx.rate_limits.get('X-RL-Daily-Remaining', '?')))
    elif args.ncmd == "link":
        info = nx.link_mod(args.name, args.ref)
        print(t("Verknüpft mit „{x0}“ (v{x1}). Nächste Prüfung zeigt, ob deine Version veraltet ist.", x0=info.get('name'), x1=info.get('version')))
    elif args.ncmd == "identify":
        names = args.names or [n for n, m in load_state()["mods"].items() if not m.get("nexus")]
        for n in names:
            hit = nx.identify(n)
            print(f"{n}: " + (t("erkannt als „{x0}“", x0=hit['mod'].get('name')) if hit else t("nicht erkannt")))
    elif args.ncmd == "update":
        url = nx.update_mod(args.name, progress=_cli_progress)
        if url:
            open_url(url)
            print(t("Ohne Premium lädt nur Nexus selbst. Im Browser auf „Vortex“ klicken:\n  {url}", url=url))
        else:
            print(t("\n{name} aktualisiert.", name=args.name))
    elif args.ncmd == "register":
        old = nx.nxm_handler()
        path = nx.register_nxm_handler()
        print(t("Eingetragen: {path}", path=path))
        if old and old != nx.NXM_DESKTOP:
            print(t("Vorher war {old} zuständig. Zurück: xdg-mime default {old} x-scheme-handler/nxm", old=old))


def _run_search(args) -> None:
    try:
        import paramod_browse as br
    except ImportError as e:
        raise ParamodError(t("Stöbern-Modul fehlt ({e}). install.sh nochmal laufen lassen.", e=e))
    size = 20
    items, total = br.search(args.source, " ".join(args.term), SORT_ALIASES[args.sort], None,
                             (max(args.page, 1) - 1) * size, size,
                             bool(load_state()["settings"].get("browse_adult")))
    if not items:
        print(t("Nichts gefunden."))
        return
    for it in items:
        mark = " [" + t("installiert") + "]" if it["installed"] else ""
        print(t("{x0:>8}  {x1}{mark}\n          von {x2} · {x3} Downloads · {x4}", x0=it['id'], x1=it['name'], mark=mark, x2=it['author'] or '?', x3=it['downloads'], x4=it['page_url']))
    print(t("\nSeite {page}, {x0} von {total}. Installieren: ", page=args.page, x0=len(items), total=total)
          + ("paramod curseforge install <ID>" if args.source == "curseforge"
             else t("Seite öffnen und „Vortex“ klicken")))


def _run_curseforge(args) -> None:
    try:
        import paramod_curseforge as cf
    except ImportError as e:
        raise ParamodError(t("CurseForge-Modul fehlt ({e}). install.sh nochmal laufen lassen.", e=e))
    if args.ccmd == "key":
        if args.remove:
            cf.set_key(None)
            print(t("CurseForge-Key gelöscht."))
            return
        key = args.key or cf.get_key()
        if not key:
            print(t("Kein Key gesetzt. Beantragen über CurseForge for Studios: {key_page}\nDann: paramod curseforge key <DEIN-KEY>", key_page=cf.KEY_PAGE))
            return
        gid = cf.validate_key(key)
        if args.key:
            cf.set_key(key, gid)
            print(t("Key gespeichert in {key_file} (nur für dich lesbar).", key_file=cf.KEY_FILE))
        print(t("Key passt. Paralives hat bei CurseForge die ID {gid}.", gid=gid))
    elif args.ccmd == "install":
        try:
            print(t("Installiert: {x0}", x0=cf.install(args.mod_id, progress=_cli_progress)))
        except cf.NotDistributable as e:
            open_url(e.url)
            print(f"{e}\n  {e.url}")
    elif args.ccmd == "check":
        res = cf.check_updates()
        if not res:
            print(t("Keine CurseForge-Mods installiert (oder kein Key)."))
        for r in res:
            mark = "UPDATE" if r["update"] else t("aktuell")
            print(f"[{mark:7}] {r['name']}  {r['installed'] or ''}"
                  + (f" → {r['latest']}" if r["update"] else "")
                  + t("\n          von {x0} · {x1}", x0=r.get('authors') or '?', x1=r.get('url') or ''))
    elif args.ccmd == "update":
        meta = (load_state()["mods"].get(args.name) or {}).get("curseforge")
        if not meta:
            raise ParamodError(t("„{name}“ kommt nicht von CurseForge.", name=args.name))
        try:
            print(t("\nAktualisiert: {x0}", x0=cf.install(meta['mod_id'], progress=_cli_progress)))
        except cf.NotDistributable as e:
            open_url(e.url)
            print(f"{e}\n  {e.url}")


if __name__ == "__main__":
    # Als Skript gestartet heißt das Modul "__main__". Damit paramod_nexus/paramod_gui beim
    # "import paramod" dasselbe Modul (und dieselben Fehlerklassen) bekommen, hier eintragen.
    sys.modules.setdefault("paramod", sys.modules[__name__])
    main()
