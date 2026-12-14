#!/usr/bin/env python3
"""Nexus-Mods-Anbindung für paramod. Nur Standardbibliothek.

Was geht ohne Premium (Stand 12/2026, öffentliche Nexus-API v1):
  * Update-Prüfung: mit dem persönlichen, kostenlosen API-Key. Er liegt nur lokal in
    ~/.local/share/paramod/nexus.json (Rechte 600) oder in PARAMOD_NEXUS_KEY. Nie im Repo.
  * Download: nur über den Knopf „Vortex“ auf der Nexus-Seite. Der Browser öffnet
    einen nxm://-Link, der einen kurzlebigen key/expires enthält. Damit darf auch ein Nicht-Premium-
    Konto genau diese eine Datei laden. paramod registriert sich dafür als nxm://-Handler.
  * Premium-Konten können direkt laden, das wird genutzt, wenn der Key Premium meldet.

Endpunkte (https://api.nexusmods.com/v1, Header "apikey"):
  users/validate.json, games/paralives/mods/updated.json, .../mods/{id}.json,
  .../mods/{id}/files.json, .../files/{fid}/download_link.json, .../mods/md5_search/{md5}.json

ANNAHMEN: Spiel-Domain auf Nexus ist "paralives". nxm-Links haben die übliche Form
  nxm://paralives/mods/<mod_id>/files/<file_id>?key=…&expires=…&user_id=…
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

import paramod as pm
import paramod_log as plog
from paramod_i18n import t
from paramod_log import traced

_log = plog.get("nexus")

GAME_DOMAIN = "paralives"
API = "https://api.nexusmods.com/v1"
SITE = "https://www.nexusmods.com"
KEY_FILE = pm.STATE_DIR / "nexus.json"
KEY_PAGE = "https://next.nexusmods.com/settings/api-keys"
NXM_DESKTOP = "paramod-nxm.desktop"
LOCK_FILE = pm.STATE_DIR / ".lock"

NXM_RE = re.compile(r"^nxm://(?P<game>[^/]+)/mods/(?P<mod>\d+)/files/(?P<file>\d+)/?(?:\?(?P<q>.*))?$",
                    re.IGNORECASE)
MOD_URL_RE = re.compile(r"nexusmods\.com/(?P<game>[^/]+)/mods/(?P<mod>\d+)", re.IGNORECASE)

# Datei-Kategorien bei Nexus. Alte/archivierte Dateien sind nie „das neueste“.
OLD_CATEGORIES = {"OLD_VERSION", "ARCHIVED", "DELETED", "REMOVED"}

# Zuletzt gesehene Rate-Limits (X-RL-*-Remaining). Nexus: 20.000/Tag, danach 500/Stunde.
rate_limits: dict[str, int] = {}
# Nach einem 429 (oder wenn beide Kontingente auf 0 stehen) bis zu diesem Zeitpunkt gar nicht mehr fragen.
_blocked_until = 0.0
# updated.json cached Nexus selbst ein paar Minuten. Um so viel tun wir so, als hätten wir früher geprüft,
# damit ein frisch hochgeladenes Update, das in der gecachten Antwort fehlt, beim nächsten Mal auffällt.
UPDATED_SLACK = 15 * 60


class NexusError(pm.ParamodError):
    pass


class NexusNotFound(NexusError):
    """404 von Nexus (eigene Klasse, damit niemand am übersetzten Text herumraten muss)."""


# --------------------------------------------------------------------------- API-Key

def get_key() -> str | None:
    env = os.environ.get("PARAMOD_NEXUS_KEY")
    if env:
        plog.add_secret(env)
        return env.strip()
    try:
        key = json.loads(KEY_FILE.read_text()).get("apikey") or None
    except (OSError, ValueError):
        return None
    plog.add_secret(key)  # bevor er irgendwo in einer Fehlermeldung landen kann
    return key


def _key_meta() -> dict:
    try:
        return json.loads(KEY_FILE.read_text())
    except (OSError, ValueError):
        return {}


def set_key(key: str | None, user: dict | None = None) -> None:
    """Key speichern (nur für dich lesbar) oder mit None/"" löschen."""
    if not key:
        KEY_FILE.unlink(missing_ok=True)
        _log.info("Nexus-API-Key gelöscht")
        return
    plog.add_secret(key)
    pm.STATE_DIR.mkdir(parents=True, exist_ok=True)
    data = {"apikey": key.strip()}
    if user:
        data.update(user=user.get("name"), is_premium=bool(user.get("is_premium")),
                    checked_at=int(time.time()))
    fd = os.open(KEY_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as fh:
        json.dump(data, fh)
    os.chmod(KEY_FILE, 0o600)  # falls die Datei vorher lockerer war
    _log.info("Nexus-API-Key gespeichert (Premium: %s)", bool(user and user.get("is_premium")))


def is_premium() -> bool:
    return bool(_key_meta().get("is_premium"))


# --------------------------------------------------------------------------- HTTP

def _reset_time(headers) -> float:
    """Wann Nexus wieder Anfragen annimmt: Retry-After, sonst X-RL-Hourly-Reset, sonst nächste volle Stunde."""
    ra = (headers.get("Retry-After") or "").strip() if headers else ""
    if ra.isdigit():
        return time.time() + int(ra)
    reset = (headers.get("X-RL-Hourly-Reset") or "").strip() if headers else ""
    if reset:
        try:
            return datetime.fromisoformat(reset.replace("Z", "+00:00")).timestamp()
        except ValueError:
            pass
    return (int(time.time()) // 3600 + 1) * 3600


def _note_limits(headers) -> None:
    global _blocked_until
    for h in ("X-RL-Daily-Remaining", "X-RL-Hourly-Remaining"):
        if (headers.get(h) or "").isdigit():
            rate_limits[h] = int(headers[h])
    if rate_limits.get("X-RL-Daily-Remaining") == 0 and rate_limits.get("X-RL-Hourly-Remaining") == 0:
        _blocked_until = _reset_time(headers)


def _api(path: str, params: dict | None = None, key: str | None = None):
    global _blocked_until
    if time.time() < _blocked_until:
        raise NexusError(t("Nexus-Rate-Limit erreicht. Später nochmal, die zählen mit."))
    key = key or get_key()
    plog.add_secret(key)
    if not key:
        raise NexusError(t("Kein Nexus-API-Key. In paramod unter „Einstellungen“ eintragen (kostenlos, ohne Premium): {KEY_PAGE}", KEY_PAGE=KEY_PAGE))
    url = f"{API}/{path.lstrip('/')}"
    if params:
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={
        "apikey": key, "Accept": "application/json", "User-Agent": pm.USER_AGENT,
        "Application-Name": "paramod", "Application-Version": pm.__version__})
    _log.debug("GET %s", url)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            _note_limits(r.headers)
            return json.load(r)
    except urllib.error.HTTPError as e:
        msg = ""
        try:
            msg = json.loads(e.read().decode(errors="ignore")).get("message", "")
        except Exception:  # noqa: BLE001
            pass
        _log.warning("Nexus-API %s → HTTP %s %s (Kontingent: %s)", url, e.code, msg or e.reason, rate_limits or "?")
        if e.code == 401:
            raise NexusError(t("Nexus sagt: API-Key ungültig. Neu kopieren, Leerzeichen sind keine Deko.")) from e
        if e.code == 403:
            raise NexusError(t("Nexus verweigert den Download. Ohne Premium geht das nur über den Knopf „Vortex“, und der Link gilt nur kurz. Nochmal klicken. {msg}", msg=msg).strip()) from e
        if e.code == 404:
            raise NexusNotFound(t("Bei Nexus nicht gefunden ({path}). {msg}", path=path, msg=msg).strip()) from e
        if e.code == 429:
            _blocked_until = _reset_time(e.headers)
            raise NexusError(t("Nexus-Rate-Limit erreicht. Später nochmal, die zählen mit.")) from e
        raise NexusError(t("Nexus-API-Fehler {code}: {x0}", code=e.code, x0=msg or e.reason)) from e
    except urllib.error.URLError as e:
        _log.warning("Nexus-API %s nicht erreichbar: %s", url, e.reason)
        raise NexusError(t("Nexus nicht erreichbar: {reason}", reason=e.reason)) from e


def validate_key(key: str | None = None) -> dict:
    """Prüft den Key. Gibt u. a. name und is_premium zurück."""
    return _api("users/validate.json", key=key)


def mod_info(mod_id: int) -> dict:
    return _api(f"games/{GAME_DOMAIN}/mods/{int(mod_id)}.json")


def mod_files(mod_id: int) -> dict:
    return _api(f"games/{GAME_DOMAIN}/mods/{int(mod_id)}/files.json")


def updated_mods(period: str = "1m") -> dict[int, int]:
    """{mod_id: latest_file_update} für alle Paralives-Mods, die sich im Zeitraum geändert haben."""
    rows = _api(f"games/{GAME_DOMAIN}/mods/updated.json", {"period": period})
    return {int(r["mod_id"]): int(r.get("latest_file_update") or 0) for r in rows}


def download_links(mod_id: int, file_id: int, nxm_key: str | None = None,
                   expires: str | None = None) -> list[dict]:
    params = {"key": nxm_key, "expires": expires} if nxm_key else None
    return _api(f"games/{GAME_DOMAIN}/mods/{int(mod_id)}/files/{int(file_id)}/download_link.json",
                params)


def md5_lookup(path: Path) -> dict | None:
    """Datei per MD5 bei Nexus wiedererkennen. None, wenn Nexus sie nicht kennt."""
    h = hashlib.md5()  # noqa: S324 – Nexus will nun mal MD5, das ist kein Passwort-Hash
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    try:
        hits = _api(f"games/{GAME_DOMAIN}/mods/md5_search/{h.hexdigest()}.json")
    except NexusNotFound:
        return None
    return hits[0] if hits else None


# --------------------------------------------------------------------------- Helfer

def mod_page(mod_id: int, file_id: int | None = None) -> str:
    url = f"{SITE}/{GAME_DOMAIN}/mods/{int(mod_id)}"
    return url + (f"?tab=files&file_id={int(file_id)}" if file_id else "?tab=files")


def parse_nxm(url: str) -> dict:
    m = NXM_RE.match(url.strip())
    if not m:
        raise NexusError(t("Das ist kein nxm-Link, den ich verstehe: {url}", url=url))
    if m["game"].lower() != GAME_DOMAIN:
        raise NexusError(t("Der Link ist für „{x0}“, nicht für Paralives. Falscher Mod Manager, falsches Spiel, falscher Tag.", x0=m['game']))
    q = urllib.parse.parse_qs(m["q"] or "")
    one = lambda k: (q.get(k) or [None])[0]  # noqa: E731
    expires = one("expires")
    plog.add_secret(one("key"))
    if expires and expires.isdigit() and int(expires) < time.time():
        raise NexusError(t("Der nxm-Link ist abgelaufen. Auf Nexus nochmal „Vortex“ klicken."))
    return {"mod_id": int(m["mod"]), "file_id": int(m["file"]), "key": one("key"),
            "expires": expires, "user_id": one("user_id")}


def parse_mod_ref(ref: str) -> int:
    """'123' oder 'https://www.nexusmods.com/paralives/mods/123' → 123"""
    ref = ref.strip()
    if ref.isdigit():
        return int(ref)
    m = MOD_URL_RE.search(ref)
    if not m:
        raise NexusError(t("Weder Mod-ID noch Nexus-Link: {ref}", ref=ref))
    if m["game"].lower() != GAME_DOMAIN:
        raise NexusError(t("Das ist eine Mod für „{x0}“, nicht für Paralives.", x0=m['game']))
    return int(m["mod"])


def _file_entry(files: dict, file_id: int) -> dict | None:
    return next((f for f in files.get("files", []) if int(f.get("file_id", -1)) == int(file_id)), None)


def newest_successor(files: dict, file_id: int | None) -> dict | None:
    """Neueste Datei, die die installierte ersetzt. Folgt der file_updates-Kette (alt → neu).
    Ohne Kette, aber installierte Datei inzwischen archiviert: neueste Hauptdatei vorschlagen."""
    entries = {int(f["file_id"]): f for f in files.get("files", [])}
    if file_id is None:
        mains = [f for f in entries.values() if f.get("category_name") == "MAIN"]
        return max(mains, key=lambda f: f.get("uploaded_timestamp") or 0, default=None)
    chain = {int(u["old_file_id"]): int(u["new_file_id"]) for u in files.get("file_updates", [])}
    cur, seen = int(file_id), set()
    while cur in chain and cur not in seen:
        seen.add(cur)
        cur = chain[cur]
    if cur != int(file_id) and cur in entries:
        return entries[cur]
    own = entries.get(int(file_id))
    if own is None or own.get("category_name") in OLD_CATEGORIES:
        mains = [f for f in entries.values()
                 if f.get("category_name") == "MAIN" and int(f["file_id"]) != int(file_id)]
        return max(mains, key=lambda f: f.get("uploaded_timestamp") or 0, default=None)
    return None


def nexus_mods() -> dict[str, dict]:
    """Alle installierten Mods mit Nexus-Verknüpfung: {name: nexus-meta}."""
    return {n: m["nexus"] for n, m in pm.load_state()["mods"].items() if m.get("nexus")}


def _set_nexus(name: str, **fields) -> None:
    state = pm.load_state()
    meta = state["mods"].setdefault(name, {"kind": "mod", "source": None, "enabled": True})
    nx = meta.setdefault("nexus", {})
    nx.update(fields)
    meta["update_url"] = mod_page(nx["mod_id"])
    if fields.get("version"):
        meta["version"] = fields["version"]
    pm.save_state(state)


class _Lock:
    """Damit zwei gleichzeitige nxm-Klicks sich nicht gegenseitig die state.json zerlegen."""
    def __enter__(self):
        import fcntl
        pm.STATE_DIR.mkdir(parents=True, exist_ok=True)
        self.fh = open(LOCK_FILE, "w")
        fcntl.flock(self.fh, fcntl.LOCK_EX)
        return self

    def __exit__(self, *exc):
        self.fh.close()


# --------------------------------------------------------------------------- Installieren

@traced("Nexus-Datei installieren", "mod_id", "file_id")
def install_file(mod_id: int, file_id: int, nxm_key: str | None = None, expires: str | None = None,
                 progress=None) -> str:
    """Eine Nexus-Datei laden und installieren. Ersetzt die Vorgängerversion derselben Mod,
    falls sie über die Update-Kette zusammenhängen. Gibt den installierten Namen zurück."""
    files = mod_files(mod_id)
    entry = _file_entry(files, file_id) or {}
    try:
        title = mod_info(mod_id).get("name")
    except NexusError:
        title = None
    links = download_links(mod_id, file_id, nxm_key, expires)
    if not links:
        raise NexusError(t("Nexus hat keinen Download-Link geliefert. Sehr hilfreich."))
    archive = pm.download(links[0]["URI"], progress=progress,
                          filename=entry.get("file_name") or f"nexus-{mod_id}-{file_id}.zip")

    # Vorgänger finden: gleiche Mod, und die neue Datei ersetzt die alte laut Nexus (oder ist dieselbe).
    predecessor = None
    for name, nx in nexus_mods().items():
        if int(nx.get("mod_id", -1)) != int(mod_id):
            continue
        old = nx.get("file_id")
        succ = newest_successor(files, old) if old else None
        if old is None or int(old) == int(file_id) or (succ and int(succ["file_id"]) == int(file_id)):
            predecessor = name
            break
    was_enabled = True
    if predecessor:
        was_enabled = next((m["enabled"] for m in pm.list_mods() if m["name"] == predecessor), True)

    nexus_meta = {"mod_id": int(mod_id), "file_id": int(file_id), "title": title,
                  "file_name": entry.get("name"), "version": entry.get("version") or entry.get("mod_version"),
                  "uploaded": entry.get("uploaded_timestamp"), "checked_at": int(time.time()),
                  "latest": None}
    # Der Nutzer hat ausdrücklich „Vortex“ geklickt: gleichnamiges wird überschrieben.
    name = pm.install_mod(archive, version=nexus_meta["version"], update_url=mod_page(mod_id),
                          force=True, progress=progress, extra={"nexus": nexus_meta})
    if predecessor and predecessor != name:
        pm.move_label(predecessor, name)  # eigener Anzeigename überlebt das Update
        pm.remove_mod(predecessor)
    if not was_enabled:
        try:
            pm.set_enabled(name, False)
        except pm.ParamodError:
            pass
    return name


def handle_nxm(url: str, progress=None) -> str:
    link = parse_nxm(url)
    with _Lock():
        return install_file(link["mod_id"], link["file_id"], link["key"], link["expires"], progress)


@traced("Mit Nexus verknüpfen", "name", "ref")
def link_mod(name: str, ref: str) -> dict:
    """Bestehende Mod von Hand mit einer Nexus-Mod verknüpfen. Datei/Version unbekannt,
    deshalb meldet die erste Prüfung im Zweifel „Update verfügbar“ – lieber einmal zu oft."""
    if name not in {m["name"] for m in pm.list_mods()}:
        raise NexusError(t("Keine Mod namens „{name}“.", name=name))
    mod_id = parse_mod_ref(ref)
    info = mod_info(mod_id)
    _set_nexus(name, mod_id=mod_id, file_id=None, title=info.get("name"), latest=None,
               checked_at=None)
    return info


@traced("Per MD5 bei Nexus erkennen", "name")
def identify(name: str) -> dict | None:
    """Mod anhand ihrer Original-Zip (MD5) bei Nexus erkennen und verknüpfen."""
    meta = pm.load_state()["mods"].get(name) or {}
    src = Path(meta.get("source") or "")
    if not src.is_file():
        return None
    hit = md5_lookup(src)
    if not hit:
        return None
    mod, fd = hit.get("mod", {}), hit.get("file_details", {})
    if str(mod.get("domain_name", GAME_DOMAIN)).lower() != GAME_DOMAIN:
        return None
    _set_nexus(name, mod_id=int(mod["mod_id"]), file_id=int(fd["file_id"]), title=mod.get("name"),
               file_name=fd.get("name"), version=fd.get("version") or None,
               uploaded=fd.get("uploaded_timestamp"), checked_at=int(time.time()), latest=None)
    return hit


# --------------------------------------------------------------------------- Updates

@traced("Nexus-Updates prüfen", "force_all")
def check_updates(force_all: bool = False, progress=None) -> list[dict]:
    """Prüft alle verknüpften Mods. Spart Anfragen: erst updated.json (1 Anfrage für das ganze Spiel),
    dann files.json nur für Mods, die sich seit der letzten Prüfung geändert haben.
    Ergebnis pro Mod: name, title, mod_id, installed, latest, latest_file_id, url, update (bool|None)."""
    linked = nexus_mods()
    if not linked:
        return []
    now = int(time.time())
    changed: dict[int, int] | None = None
    oldest = min((nx.get("checked_at") or 0) for nx in linked.values())
    age = now - oldest
    if not force_all and age < 27 * 86400:  # updated.json reicht max. einen Monat zurück
        # kleinster Zeitraum, der reicht: kleinere Antwort, gleiche Aussage
        changed = updated_mods("1d" if age < 20 * 3600 else "1w" if age < 6 * 86400 else "1m")

    results = []
    files_cache: dict[int, dict] = {}
    for i, (name, nx) in enumerate(sorted(linked.items())):
        mod_id = int(nx["mod_id"])
        needs = (changed is None or nx.get("checked_at") is None
                 or changed.get(mod_id, 0) > (nx.get("checked_at") or 0))
        latest = nx.get("latest")
        if needs:
            if mod_id not in files_cache:
                files_cache[mod_id] = mod_files(mod_id)
            succ = newest_successor(files_cache[mod_id], nx.get("file_id"))
            latest = ({"file_id": int(succ["file_id"]), "version": succ.get("version"),
                       "name": succ.get("name"), "uploaded": succ.get("uploaded_timestamp")}
                      if succ else None)
            _set_nexus(name, latest=latest, checked_at=now)
        elif changed is not None:
            # laut updated.json unverändert: als geprüft merken, sonst rutscht die Mod nach einem Monat
            # aus dem Fenster und jede Prüfung fragt wieder files.json für alles ab
            seen = max(nx.get("checked_at") or 0, now - UPDATED_SLACK)
            if seen != nx.get("checked_at"):
                _set_nexus(name, checked_at=seen)
        if progress:
            progress(i + 1, len(linked))
        results.append({"name": name, "title": nx.get("title"), "mod_id": mod_id,
                        "installed": nx.get("version"), "latest": (latest or {}).get("version"),
                        "latest_file_id": (latest or {}).get("file_id"),
                        "url": mod_page(mod_id, (latest or {}).get("file_id")),
                        "update": bool(latest)})
    return results


@traced("Nexus-Update holen", "name")
def update_mod(name: str, progress=None) -> str | None:
    """Update holen. Premium: direkt. Ohne Premium: gibt die URL der Dateiseite zurück, dort
    „Vortex“ klicken, den Rest erledigt der nxm-Handler."""
    nx = nexus_mods().get(name)
    if not nx:
        raise NexusError(t("„{name}“ ist nicht mit Nexus verknüpft.", name=name))
    latest = nx.get("latest") or {}
    if is_premium() and latest.get("file_id"):
        with _Lock():
            install_file(nx["mod_id"], latest["file_id"], progress=progress)
        return None
    return mod_page(nx["mod_id"], latest.get("file_id"))


# --------------------------------------------------------------------------- nxm://-Handler (Linux)

def _launcher() -> list[str]:
    """Wie paramod gestartet wird: installierter Wrapper, sonst python3 + dieses Verzeichnis."""
    wrapper = Path.home() / ".local/bin/paramod"
    if wrapper.is_file():
        return [str(wrapper)]
    return [shutil.which("python3") or "python3", str(Path(__file__).resolve().with_name("paramod.py"))]


def _desktop_quote(arg: str) -> str:
    if re.fullmatch(r"[\w@%+=:,./-]+", arg):
        return arg
    return '"' + re.sub(r'([\\"`$])', r"\\\1", arg) + '"'


def nxm_handler() -> str | None:
    """Aktueller Standard-Handler für nxm:// (z. B. 'paramod-nxm.desktop'), None wenn keiner."""
    if not shutil.which("xdg-mime"):
        return None
    try:
        out = subprocess.run(["xdg-mime", "query", "default", "x-scheme-handler/nxm"],
                             capture_output=True, text=True, timeout=10).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None
    return out or None


@traced("nxm://-Handler eintragen")
def register_nxm_handler() -> Path:
    """paramod als Öffner für nxm://-Links eintragen (nur für deinen Nutzer, kein root).
    Überschreibt einen anderen nxm-Handler (z. B. Vortex/MO2 unter Wine) – deshalb nur auf Wunsch."""
    apps = Path((os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")) / "applications"
    apps.mkdir(parents=True, exist_ok=True)
    exec_line = " ".join(_desktop_quote(a) for a in _launcher() + ["nxm"]) + " %u"
    desktop = apps / NXM_DESKTOP
    desktop.write_text(
        "[Desktop Entry]\nType=Application\nName=paramod (Nexus-Downloads)\n"
        "Comment=nxm://-Links von Nexus Mods an paramod übergeben\n"
        f"Exec={exec_line}\nIcon=applications-games\nTerminal=false\nNoDisplay=true\n"
        "MimeType=x-scheme-handler/nxm;\n")
    if not shutil.which("xdg-mime"):
        raise NexusError(t("{desktop} angelegt, aber xdg-mime fehlt (Paket xdg-utils). Ohne das weiß dein Browser nichts davon.", desktop=desktop))
    subprocess.run(["xdg-mime", "default", NXM_DESKTOP, "x-scheme-handler/nxm"], check=False, timeout=10)
    if shutil.which("update-desktop-database"):
        subprocess.run(["update-desktop-database", str(apps)], check=False, timeout=30,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return desktop


def log(title: str, body: str, error: bool = False) -> None:
    """Eine Zeile ins gemeinsame Log (paramod_log) – egal ob GUI oder Browser-Handler.
    Bis 0.11 war das ein eigenes nxm.log, das liegt jetzt als nxm-alt.log neben dem neuen Log."""
    plog.setup("nxm", pm.__version__)  # vom Browser gestartet ist evtl. noch nichts eingerichtet
    (_log.error if error else _log.info)("%s: %s", title, body)


def notify(title: str, body: str, error: bool = False) -> None:
    """Desktop-Benachrichtigung, weil ein vom Browser gestarteter Handler kein Terminal hat."""
    log(title, body, error)
    if shutil.which("notify-send"):
        try:  # hängt notify-send (kein Benachrichtigungsdienst), soll die Installation nicht als Fehler enden
            subprocess.run(["notify-send", "-a", "paramod", "-i",
                            "dialog-error" if error else "applications-games", title, body],
                           check=False, timeout=10, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except (OSError, subprocess.SubprocessError):
            pass
    try:  # vom Browser gestartet gibt's oft kein stdout
        print(f"{title}: {body}")
    except (OSError, ValueError):
        pass

