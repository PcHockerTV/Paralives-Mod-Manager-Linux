#!/usr/bin/env python3
"""CurseForge-Anbindung für paramod. Nur Standardbibliothek.

Stand 12/2026 (offizielle CurseForge-API, https://docs.curseforge.com/rest-api):
  * ALLES braucht einen API-Key (Header x-api-key). Den gibt es per Antrag bei CurseForge for
    Studios. Er liegt nur lokal in ~/.local/share/paramod/curseforge.json (Rechte 600) oder in
    PARAMOD_CURSEFORGE_KEY. Ohne Key ist dieses Modul einfach still und tut nichts.
  * Seit 16.07.2026 will auch der Download-Server (edge.forgecdn.net) den Key sehen.
  * Webseite auslesen („Scraping“) ist bei CurseForge ausdrücklich verboten. paramod tut das nicht.
  * Autoren können Downloads außerhalb von CurseForge verbieten (allowModDistribution = false,
    downloadUrl = null). Dann öffnet paramod nur die Mod-Seite, statt drumherum zu tricksen
    (kein /download-url-Umweg, keine selbst gebauten CDN-Links).
  * paramod re-hostet und spiegelt nichts: Dateien kommen nur direkt von CurseForge-Servern
    (api.curseforge.com / *.forgecdn.net), damit sie in die Download-Statistik der Autoren zählen.
  * Zu jeder Mod zeigt paramod Autor und Link zur Original-Seite auf CurseForge.

Die Paralives-Spiel-ID wird einmal per /v1/games anhand des Slugs „paralives“ gesucht und gemerkt.
Wer sie schon kennt, kann sie mit PARAMOD_CURSEFORGE_GAME_ID erzwingen.
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

import paramod as pm
import paramod_log as plog
from paramod_i18n import t
from paramod_log import traced

_log = plog.get("curseforge")

API = "https://api.curseforge.com"
GAME_SLUG = "paralives"
KEY_FILE = pm.STATE_DIR / "curseforge.json"
KEY_PAGE = "https://console.curseforge.com/"
SITE = "https://www.curseforge.com"
KEY_HOSTS = ("api.curseforge.com", "edge.forgecdn.net", "mediafilez.forgecdn.net")

# ModsSearchSortField laut API-Doku
SORT = {"featured": 1, "popularity": 2, "updated": 3, "name": 4, "author": 5, "downloads": 6,
        "released": 11, "rating": 12}
RELEASE = {1: "Release", 2: "Beta", 3: "Alpha"}


class CurseForgeError(pm.ParamodError):
    pass


class NotDistributable(CurseForgeError):
    """Autor erlaubt keine Downloads außerhalb von CurseForge. url = Mod-Seite."""
    def __init__(self, msg: str, url: str) -> None:
        super().__init__(msg)
        self.url = url


# --------------------------------------------------------------------------- Key

def get_key() -> str | None:
    env = os.environ.get("PARAMOD_CURSEFORGE_KEY")
    if env:
        plog.add_secret(env)
        return env.strip()
    try:
        key = json.loads(KEY_FILE.read_text()).get("apikey") or None
    except (OSError, ValueError):
        return None
    plog.add_secret(key)
    return key


def _meta() -> dict:
    try:
        return json.loads(KEY_FILE.read_text())
    except (OSError, ValueError):
        return {}


def set_key(key: str | None, game_id: int | None = None) -> None:
    if not key:
        KEY_FILE.unlink(missing_ok=True)
        _log.info("CurseForge-API-Key gelöscht")
        return
    plog.add_secret(key)
    pm.STATE_DIR.mkdir(parents=True, exist_ok=True)
    data = {"apikey": key.strip(), "checked_at": int(time.time())}
    if game_id:
        data["game_id"] = int(game_id)
    fd = os.open(KEY_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as fh:
        json.dump(data, fh)
    os.chmod(KEY_FILE, 0o600)
    _log.info("CurseForge-API-Key gespeichert")


def available() -> bool:
    return bool(get_key())


# --------------------------------------------------------------------------- HTTP

def _api(path: str, params: dict | None = None, body: dict | None = None, key: str | None = None):
    key = key or get_key()
    plog.add_secret(key)
    if not key:
        raise CurseForgeError(t("Kein CurseForge-API-Key. Sobald er da ist: Einstellungen → CurseForge."))
    url = f"{API}/{path.lstrip('/')}"
    if params:
        url += "?" + urllib.parse.urlencode({k: v for k, v in params.items() if v not in (None, "")})
    headers = {"x-api-key": key, "Accept": "application/json", "User-Agent": pm.USER_AGENT}
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers)
    _log.debug("%s %s", "POST" if data else "GET", url)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        _log.warning("CurseForge-API %s → HTTP %s %s", url, e.code, e.reason)
        if e.code in (401, 403):
            raise CurseForgeError(t("CurseForge lehnt den API-Key ab. Neu kopieren oder Antrag noch nicht durch.")) from e
        if e.code == 404:
            raise CurseForgeError(t("Bei CurseForge nicht gefunden ({path}).", path=path)) from e
        if e.code == 429:
            raise CurseForgeError(t("CurseForge-Rate-Limit erreicht. Kurz durchatmen, dann nochmal.")) from e
        raise CurseForgeError(t("CurseForge-API-Fehler {code}: {reason}", code=e.code, reason=e.reason)) from e
    except urllib.error.URLError as e:
        _log.warning("CurseForge-API %s nicht erreichbar: %s", url, e.reason)
        raise CurseForgeError(t("CurseForge nicht erreichbar: {reason}", reason=e.reason)) from e


def game_id(key: str | None = None) -> int:
    """Paralives-ID bei CurseForge. Einmal suchen, dann merken."""
    env = os.environ.get("PARAMOD_CURSEFORGE_GAME_ID")
    if env and env.isdigit():
        return int(env)
    meta = _meta()
    if meta.get("game_id") and not key:
        return int(meta["game_id"])
    index = 0
    while True:
        page = _api("v1/games", {"index": index, "pageSize": 50}, key=key)
        for g in page.get("data", []):
            if str(g.get("slug", "")).lower() == GAME_SLUG:
                gid = int(g["id"])
                if not key and get_key():
                    set_key(get_key(), gid)
                return gid
        pag = page.get("pagination") or {}
        index += int(pag.get("resultCount") or 0)
        if not pag.get("resultCount") or index >= int(pag.get("totalCount") or 0):
            break
    raise CurseForgeError(t("Paralives steht (noch) nicht in der Spieleliste deines CurseForge-Keys."))


def validate_key(key: str) -> int:
    """Prüft den Key, indem es Paralives sucht. Gibt die Spiel-ID zurück."""
    return game_id(key=key)


# --------------------------------------------------------------------------- Lesen

def page_url(mod: dict) -> str:
    return (mod.get("links") or {}).get("websiteUrl") or f"{SITE}/{GAME_SLUG}/search?search={mod.get('slug', '')}"


def categories() -> list[dict]:
    """[{id, name}] der Paralives-Kategorien (nur echte Kategorien, keine Klassen)."""
    rows = _api("v1/categories", {"gameId": game_id()}).get("data", [])
    return sorted(({"id": int(c["id"]), "name": c["name"]} for c in rows if not c.get("isClass")),
                  key=lambda c: c["name"].lower())


def search(term: str = "", sort: str = "popularity", category: int | None = None,
           index: int = 0, page_size: int = 30) -> tuple[list[dict], int]:
    """Mods suchen. Gibt (mods, gesamt) zurück. CurseForge erlaubt max. index+pageSize <= 10.000."""
    page_size = max(1, min(50, page_size))
    if index + page_size > 10_000:
        return [], 10_000
    params = {"gameId": game_id(), "searchFilter": term.strip() or None,
              "sortField": SORT.get(sort, 2), "sortOrder": "asc" if sort == "name" else "desc",
              "categoryId": category, "index": index, "pageSize": page_size}
    res = _api("v1/mods/search", params)
    total = int((res.get("pagination") or {}).get("totalCount") or 0)
    return res.get("data", []), min(total, 10_000)


def mod_info(mod_id: int) -> dict:
    return _api(f"v1/mods/{int(mod_id)}").get("data", {})


def mod_files(mod_id: int) -> list[dict]:
    return _api(f"v1/mods/{int(mod_id)}/files", {"pageSize": 50}).get("data", [])


def mods_bulk(ids: list[int]) -> list[dict]:
    if not ids:
        return []
    return _api("v1/mods", body={"modIds": [int(i) for i in ids]}).get("data", [])


def newest_file(files: list[dict], allow_beta: bool = False) -> dict | None:
    ok = [f for f in files if f.get("isAvailable", True)]
    rel = [f for f in ok if f.get("releaseType") == 1]
    pool = rel if rel and not allow_beta else ok
    return max(pool, key=lambda f: f.get("fileDate") or "", default=None)


def description(mod_id: int) -> str:
    """Beschreibung als HTML (CurseForge liefert HTML)."""
    return _api(f"v1/mods/{int(mod_id)}/description").get("data", "") or ""


# --------------------------------------------------------------------------- Installieren

def is_curseforge_host(url: str) -> bool:
    """Nur https und nur CurseForge-eigene Server (API bzw. forgecdn.net). paramod spiegelt nichts."""
    parts = urllib.parse.urlsplit(url)
    host = (parts.hostname or "").lower()
    return parts.scheme == "https" and (host in KEY_HOSTS or host.endswith(".forgecdn.net"))


def authors(mod: dict) -> str | None:
    return ", ".join(a.get("name", "") for a in (mod.get("authors") or []) if a.get("name")) or None


def _download(url: str, filename: str, progress=None):
    if not is_curseforge_host(url):
        raise CurseForgeError(t("Downloads kommen nur direkt von CurseForge-Servern."))
    # Key nur an CurseForge-eigene Hosts schicken, nirgendwo sonst hin (oben geprüft).
    return pm.download(url, progress=progress, filename=filename, headers={"x-api-key": get_key()})


def installed() -> dict[str, dict]:
    """{name: curseforge-meta} aller über CurseForge installierten Mods."""
    return {n: m["curseforge"] for n, m in pm.load_state()["mods"].items() if m.get("curseforge")}


@traced("CurseForge-Mod installieren", "mod_id", "file_id")
def install(mod_id: int, file_id: int | None = None, progress=None) -> str:
    """Neueste (oder angegebene) Datei einer CurseForge-Mod laden und installieren.
    Ersetzt eine ältere Version derselben Mod. Wirft NotDistributable, wenn der Autor
    Fremd-Downloads verbietet."""
    mod = mod_info(mod_id)
    url = page_url(mod)
    if mod.get("allowModDistribution") is False:
        raise NotDistributable(t("Der Autor von „{x0}“ erlaubt Downloads nur über CurseForge selbst. Ich öffne die Seite.", x0=mod.get('name')), url)
    files = mod_files(mod_id)
    f = (next((x for x in files if int(x["id"]) == int(file_id)), None) if file_id
         else newest_file(files))
    if not f:
        raise CurseForgeError(t("„{x0}“ hat keine ladbare Datei.", x0=mod.get('name')))
    # downloadUrl = null heißt bei CurseForge: Autor will keine Fremd-Downloads. Kein Umweg über
    # /download-url oder selbst gebaute CDN-Links, sondern Seite öffnen. Punkt.
    dl = f.get("downloadUrl")
    if not dl:
        raise NotDistributable(t("CurseForge gibt für „{x0}“ keinen Download-Link raus. Ich öffne die Seite.", x0=mod.get('name')), url)
    if not is_curseforge_host(dl):
        raise NotDistributable(t("Der Download-Link für „{x0}“ zeigt nicht auf CurseForge. Sicherheitshalber öffne ich nur die Seite.", x0=mod.get('name')), url)
    archive = _download(dl, f.get("fileName") or f"curseforge-{mod_id}-{f['id']}.zip", progress)

    predecessor = next((n for n, cf in installed().items() if int(cf.get("mod_id", -1)) == int(mod_id)),
                       None)
    was_enabled = True
    if predecessor:
        was_enabled = next((m["enabled"] for m in pm.list_mods() if m["name"] == predecessor), True)
    meta = {"mod_id": int(mod_id), "file_id": int(f["id"]), "title": mod.get("name"),
            "file_name": f.get("displayName") or f.get("fileName"), "file_date": f.get("fileDate"),
            "logo": (mod.get("logo") or {}).get("url"), "url": url, "authors": authors(mod),
            "checked_at": int(time.time()), "latest": None}
    name = pm.install_mod(archive, version=f.get("displayName"), update_url=url, force=True,
                          progress=progress, extra={"curseforge": meta})
    if predecessor and predecessor != name:
        pm.move_label(predecessor, name)  # eigener Anzeigename überlebt das Update
        pm.remove_mod(predecessor)
    if not was_enabled:
        try:
            pm.set_enabled(name, False)
        except pm.ParamodError:
            pass
    return name


@traced("CurseForge-Updates prüfen")
def check_updates() -> list[dict]:
    """Alle CurseForge-Mods mit EINER Anfrage prüfen. Merkt sich die neueste Datei in state.json."""
    have = installed()
    if not have or not available():
        return []
    by_id = {int(m["id"]): m for m in mods_bulk([cf["mod_id"] for cf in have.values()])}
    state = pm.load_state()
    now = int(time.time())
    out = []
    for name, cf in sorted(have.items()):
        mod = by_id.get(int(cf["mod_id"])) or {}
        best = newest_file(mod.get("latestFiles") or [])
        newer = bool(best and int(best["id"]) != int(cf.get("file_id") or 0)
                     and (best.get("fileDate") or "") > (cf.get("file_date") or ""))
        latest = ({"file_id": int(best["id"]), "version": best.get("displayName"),
                   "date": best.get("fileDate")} if newer else None)
        meta = state["mods"].get(name, {}).get("curseforge")
        if meta is not None:
            meta.update(latest=latest, checked_at=now)
            if mod:  # Autor und Seite frisch halten (ältere Installationen hatten keinen Autor)
                meta["authors"] = authors(mod) or meta.get("authors")
                meta["url"] = page_url(mod)
                meta["distributable"] = mod.get("allowModDistribution") is not False
        out.append({"name": name, "title": cf.get("title"), "mod_id": cf["mod_id"],
                    "authors": (meta or cf).get("authors"),
                    "installed": cf.get("file_name"), "latest": (latest or {}).get("version"),
                    "update": newer, "url": (meta or cf).get("url")})
    pm.save_state(state)
    return out
