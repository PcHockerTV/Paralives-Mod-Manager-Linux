"""Logging für paramod: eine Logdatei für alles, damit Fehler bei Nutzern nachvollziehbar sind. Nur stdlib.

Wo:       $XDG_STATE_HOME/paramod/paramod.log (meist ~/.local/state/paramod/paramod.log)
Rotation: 1 MB pro Datei, dazu 3 alte (paramod.log.1 … .3). Mehr will beim Bug-Report eh keiner lesen.
Abstürze: Unbehandelte Ausnahmen (Hauptthread und Threads) landen samt Traceback im Log. Harte Abstürze
          (Segfault in Qt & Co.) schreibt faulthandler nach crash.log daneben.
Secrets:  Alles, was ins Log geht, läuft durch redact(): bekannte API-Keys (Nexus, CurseForge, nxm-Key),
          alles, was nach key=/apikey/token aussieht, Query-Strings von Links (signierte CDN-Links,
          nxm://…?key=…) und das Home-Verzeichnis (→ ~). Der Bericht für Bug-Reports geht nochmal durch.
Lauter:   PARAMOD_DEBUG=1 schreibt auch jede API-Anfrage mit und spiegelt das Log auf stderr.

Absichtlich ohne `import paramod` auf Modulebene, weil paramod dieses Modul selbst importiert.
"""
from __future__ import annotations

import faulthandler
import functools
import inspect
import logging
import logging.handlers
import os
import platform
import re
import sys
import threading
import time
from pathlib import Path

LOG_DIR = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "paramod"
LOG_FILE = LOG_DIR / "paramod.log"
CRASH_FILE = LOG_DIR / "crash.log"
MAX_BYTES = 1_000_000
BACKUPS = 3
ISSUES_URL = "https://github.com/PcHockerTV/Paralives-Mod-Manager-Linux/issues/new"

log = logging.getLogger("paramod")

_secrets: set[str] = set()
_setup_done = False
_crash_fh = None  # muss offen bleiben, solange faulthandler darauf schreibt


def get(name: str) -> logging.Logger:
    """Logger für ein Teilmodul, z. B. get("nexus") → "paramod.nexus"."""
    return log.getChild(name)


# --------------------------------------------------------------------------- Secrets schwärzen

def add_secret(value: str | None) -> None:
    """Diesen Wert nie im Klartext ins Log lassen (API-Keys, nxm-Keys). Kurze Werte ignorieren,
    sonst wird jedes „1“ im Log zu ***."""
    if value and len(value.strip()) >= 8:
        _secrets.add(value.strip())


_MASK = "***"
# Links: Query-Werte schwärzen, Parameternamen behalten (?key=***&expires=***). Trifft nxm://, CDN-Links usw.
_URL_RE = re.compile(r"\b((?:https?|nxm)://[^\s?#\"'<>]+)\?([^\s#\"'<>]*)")
_PARAM_RE = re.compile(r"([^&=]+)=([^&]*)")
# key=… / "apikey": "…" / x-api-key: … / Authorization: Bearer …
_KV_RE = re.compile(r"(?i)(\b(?:x-api-key|api[-_]?key|apikey|access[-_]?token|token|secret|password)"
                    r"[\"']?\s*[:=]\s*[\"']?)(?:bearer\s+)?([^\s\"',;&}]{4,})")
_AUTH_RE = re.compile(r"(?i)(authorization[\"']?\s*[:=]\s*[\"']?)([^\"'\n]+)")


def _mask_query(m: re.Match) -> str:
    return m.group(1) + "?" + _PARAM_RE.sub(lambda p: f"{p.group(1)}={_MASK}", m.group(2))


def redact(text: str) -> str:
    """Keys, Tokens, Link-Parameter und das Home-Verzeichnis aus einem Text entfernen."""
    if not text:
        return text
    for s in sorted(_secrets, key=len, reverse=True):
        text = text.replace(s, _MASK)
    text = _URL_RE.sub(_mask_query, text)
    text = _KV_RE.sub(lambda m: m.group(1) + _MASK, text)
    text = _AUTH_RE.sub(lambda m: m.group(1) + _MASK, text)
    home = str(Path.home())
    if len(home) > 1:
        text = text.replace(home, "~")
    return text


class _PrivateRotatingHandler(logging.handlers.RotatingFileHandler):
    """Wie RotatingFileHandler, aber jede (auch neu rotierte) Datei nur für dich lesbar (0600)."""
    def _open(self):
        fd = os.open(self.baseFilename, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        try:
            os.chmod(self.baseFilename, 0o600)  # falls sie schon lockerer existierte
        except OSError:
            pass
        return os.fdopen(fd, self.mode if "a" in self.mode else "a", encoding=self.encoding,
                         errors=self.errors)


class RedactingFormatter(logging.Formatter):
    """Formatiert wie gewohnt (inkl. Traceback) und schwärzt danach die komplette Zeile."""
    def format(self, record: logging.LogRecord) -> str:
        return redact(super().format(record))


# --------------------------------------------------------------------------- Einrichten

def _migrate_old_nxm_log() -> None:
    """Bis 0.11 gab's nur ~/.local/share/paramod/nxm.log. Einmal neben das neue Log schieben."""
    old = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "paramod" / "nxm.log"
    target = LOG_DIR / "nxm-alt.log"
    try:
        if old.is_file() and not target.exists():
            old.replace(target)
    except OSError:
        pass  # anderes Dateisystem o. Ä.: dann bleibt es eben liegen


def setup(component: str = "cli", version: str | None = None) -> Path | None:
    """Logdatei einrichten (mehrfach aufrufbar). Gibt den Pfad zurück, None wenn nicht schreibbar.
    Schlägt nie fehl: Ohne Logdatei läuft paramod trotzdem, nur eben blind."""
    global _setup_done, _crash_fh
    if _setup_done:
        return LOG_FILE if any(isinstance(h, logging.FileHandler) for h in log.handlers) else None
    _setup_done = True
    debug = os.environ.get("PARAMOD_DEBUG", "").lower() not in ("", "0", "false", "no")
    log.setLevel(logging.DEBUG if debug else logging.INFO)
    log.propagate = False
    fmt = RedactingFormatter("%(asctime)s %(levelname)-7s [%(process)d %(threadName)s] %(name)s: %(message)s",
                             "%Y-%m-%d %H:%M:%S")
    path = None
    try:
        LOG_DIR.mkdir(parents=True, exist_ok=True, mode=0o700)
        _migrate_old_nxm_log()
        fh = _PrivateRotatingHandler(LOG_FILE, maxBytes=MAX_BYTES, backupCount=BACKUPS, encoding="utf-8")
        fh.setFormatter(fmt)
        log.addHandler(fh)
        path = LOG_FILE
    except OSError:
        log.addHandler(logging.NullHandler())
    if debug:
        sh = logging.StreamHandler(sys.stderr)
        sh.setFormatter(fmt)
        log.addHandler(sh)
    if path:
        try:  # Segfaults (Qt!) schreibt kein Python-Hook mehr mit, faulthandler schon
            _crash_fh = open(CRASH_FILE, "a", encoding="utf-8")  # noqa: SIM115
            os.chmod(CRASH_FILE, 0o600)
            faulthandler.enable(file=_crash_fh, all_threads=True)
        except (OSError, RuntimeError, ValueError):
            _crash_fh = None
    install_hooks()
    log.info("── paramod %s gestartet (%s) · Python %s · %s", version or "?", component,
             platform.python_version(), _system_line())
    return path


def install_hooks() -> None:
    """Unbehandelte Ausnahmen ins Log, im Hauptthread und in allen threading-Threads."""
    if getattr(sys.excepthook, "_paramod", False):
        return
    prev = sys.excepthook

    def hook(exc_type, exc, tb):
        if not issubclass(exc_type, KeyboardInterrupt):
            log.critical("Unbehandelter Fehler: %s", exc_type.__name__, exc_info=(exc_type, exc, tb))
        prev(exc_type, exc, tb)
    hook._paramod = True  # type: ignore[attr-defined]
    sys.excepthook = hook

    prev_thread = threading.excepthook

    def thread_hook(args):
        if args.exc_type is not SystemExit:
            name = args.thread.name if args.thread else "?"
            log.critical("Unbehandelter Fehler im Thread %s", name,
                         exc_info=(args.exc_type, args.exc_value, args.exc_traceback))
        prev_thread(args)
    threading.excepthook = thread_hook


def log_error(exc: BaseException, what: str = "", logger: logging.Logger | None = None) -> None:
    """Einen gefangenen Fehler loggen. Erwartbare (ParamodError & Co.) als WARNING, alles andere als ERROR,
    beide mit Traceback, weil genau der beim Bug-Report fehlt."""
    lg = logger or log
    prefix = f"{what} – " if what else ""
    if is_unexpected(exc) or lg.isEnabledFor(logging.DEBUG):
        lg.log(logging.WARNING if not is_unexpected(exc) else logging.ERROR, "%s%s: %s", prefix,
               type(exc).__name__, exc, exc_info=(type(exc), exc, exc.__traceback__))
        return
    # Erwartbar (kein Netz, falscher Key, Datei fehlt): eine Zeile plus Fundstelle reicht, sonst ertrinkt
    # das Log bei jeder Update-Prüfung ohne Internet in Tracebacks. PARAMOD_DEBUG=1 zeigt sie trotzdem.
    tb, where = exc.__traceback__, ""
    while tb is not None and tb.tb_next is not None:
        tb = tb.tb_next
    if tb is not None:
        where = f" [{Path(tb.tb_frame.f_code.co_filename).name}:{tb.tb_lineno} {tb.tb_frame.f_code.co_name}]"
    cause = exc.__cause__ or exc.__context__
    lg.warning("%s%s: %s%s%s", prefix, type(exc).__name__, exc, where,
               f" ← {type(cause).__name__}: {cause}" if cause else "")


def is_unexpected(exc: BaseException) -> bool:
    """True für echte Bugs (alles, was kein ParamodError ist)."""
    return not any(c.__name__ == "ParamodError" for c in type(exc).__mro__)


def traced(action: str, *argnames: str):
    """Decorator für Aktionen, die etwas an der Platte ändern: Start (mit den genannten Argumenten),
    Ergebnis und Dauer ins Log. Fehler loggt der, der sie fängt (GUI-Job, CLI), mit Traceback."""
    def deco(fn):
        sig = inspect.signature(fn)
        lg = log.getChild(fn.__module__.replace("paramod_", "").replace("paramod", "core").replace("__main__", "core"))

        @functools.wraps(fn)
        def wrapper(*a, **kw):
            try:
                bound = sig.bind_partial(*a, **kw)
                details = ", ".join(f"{n}={_fmt(bound.arguments[n])}" for n in argnames
                                    if bound.arguments.get(n) not in (None, ""))
            except TypeError:
                details = ""
            lg.info("%s%s", action, f" ({details})" if details else "")
            t0 = time.monotonic()
            res = fn(*a, **kw)
            lg.info("%s fertig in %.1f s%s", action, time.monotonic() - t0,
                    f": {_short(res)}" if res not in (None, "", [], {}) else "")
            return res
        return wrapper
    return deco


def _fmt(v) -> str:
    return repr(str(v)) if isinstance(v, Path) else repr(v)


def _short(obj, limit: int = 200) -> str:
    s = obj if isinstance(obj, str) else repr(obj)
    return s if len(s) <= limit else s[:limit] + "…"


# --------------------------------------------------------------------------- Bericht für Bug-Reports

def _system_line() -> str:
    distro = ""
    try:
        for line in Path("/etc/os-release").read_text().splitlines():
            if line.startswith("PRETTY_NAME="):
                distro = line.split("=", 1)[1].strip().strip('"')
    except OSError:
        pass
    return f"{distro or platform.system()} · Kernel {platform.release()} · {platform.machine()}"


def tail(lines: int = 400) -> list[str]:
    """Die letzten Zeilen des Logs, bei Bedarf aus der rotierten Vorgängerdatei aufgefüllt."""
    out: list[str] = []
    for p in (LOG_FILE, LOG_FILE.with_name(LOG_FILE.name + ".1")):
        if len(out) >= lines:
            break
        try:
            chunk = p.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        out = chunk[-(lines - len(out)):] + out
    return out


def report(lines: int = 400) -> str:
    """Text zum Reinkopieren in einen Bug-Report: Version, System, Einstellungen (ohne Keys), Log-Ende."""
    import paramod as pm  # spät, sonst Zirkel
    info = [f"paramod {pm.__version__} · Bericht vom {time.strftime('%Y-%m-%d %H:%M:%S %z')}",
            f"System: {_system_line()}",
            f"Desktop: {os.environ.get('XDG_CURRENT_DESKTOP') or '?'} "
            f"({os.environ.get('XDG_SESSION_TYPE') or '?'})",
            f"Python: {platform.python_version()}"]
    qt = sys.modules.get("PySide6")
    if qt:
        try:
            from PySide6 import QtCore
            info.append(f"PySide6 {qt.__version__} · Qt {QtCore.qVersion()}")
        except Exception:  # noqa: BLE001
            info.append(f"PySide6 {getattr(qt, '__version__', '?')}")
    if os.environ.get("FLATPAK_ID") or Path("/.flatpak-info").exists():
        info.append("Läuft in Flatpak")
    try:
        md, gd = pm.find_mods_dir(), pm.find_game_dir()
        info.append(f"Mods-Ordner: {md or 'nicht gefunden'}")
        info.append(f"Spielordner: {gd or 'nicht gefunden'}")
        info.append("BepInEx: " + ("installiert" if pm.bepinex_installed(gd) else "nein"))
        info.append(f"Mods verwaltet: {len(pm.load_state().get('mods', {}))}")
    except Exception as e:  # noqa: BLE001
        info.append(f"Pfade: Fehler beim Ermitteln ({type(e).__name__}: {e})")
    try:
        import paramod_nexus as nx
        import paramod_curseforge as cf
        info.append(f"Nexus-Key: {'gesetzt' if nx.get_key() else 'nein'} · "
                    f"CurseForge-Key: {'gesetzt' if cf.get_key() else 'nein'}")
    except Exception:  # noqa: BLE001
        pass
    body = tail(lines)
    crash = ""
    try:
        if CRASH_FILE.is_file() and CRASH_FILE.stat().st_size:
            crash = "\n".join(CRASH_FILE.read_text(errors="replace").splitlines()[-60:])
    except OSError:
        pass
    text = "\n".join(info) + f"\n\n--- Log (letzte {len(body)} Zeilen, {LOG_FILE}) ---\n" + "\n".join(body)
    if crash:
        text += f"\n\n--- crash.log (Ende) ---\n{crash}"
    return redact(text)
