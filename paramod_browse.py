#!/usr/bin/env python3
"""Mods direkt in paramod durchstöbern: Nexus Mods und CurseForge, über die offiziellen APIs.
Nur Standardbibliothek. Kein eingebetteter Browser, kein Auslesen von Webseiten.

Nexus: GraphQL-API v2 (https://api.nexusmods.com/v2/graphql). Suche, Sortierung, Kategorien,
  Bilder. Der persönliche API-Key wird mitgeschickt, wenn er da ist; öffentliche Mod-Daten sollte
  Nexus auch ohne liefern. Herunterladen ohne Premium geht weiterhin nur über „Vortex“ bzw.
  „Mod Manager Download“ auf der Nexus-Seite (nxm://), mit Premium direkt.
CurseForge: siehe paramod_curseforge.py. Ohne Key ist die Quelle schlicht nicht verfügbar.

Alle Treffer werden auf dasselbe Format gebracht (Item), damit die Oberfläche nicht wissen muss,
woher sie kommen:
  source, id, name, summary, author, version, downloads, likes, updated, category,
  thumb_url, image_url, page_url, installed (Name der installierten Mod oder None), adult
"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.request

import paramod as pm
import paramod_log as plog
import paramod_curseforge as cf
import paramod_nexus as nx
from paramod_i18n import t

_log = plog.get("browse")

GRAPHQL = "https://api.nexusmods.com/v2/graphql"
PAGE_SIZE = 24

# Anzeigename → (Nexus-Sortierung, CurseForge-Sortierung)
SORTS = {
    "Beliebt": ("endorsements", "popularity"),
    "Downloads": ("downloads", "downloads"),
    "Neu": ("createdAt", "released"),
    "Zuletzt aktualisiert": ("updatedAt", "updated"),
    "Name": ("name", "name"),
}
SOURCES = {"nexus": "Nexus Mods", "curseforge": "CurseForge"}

_MOD_FIELDS = """modId name summary version author category downloads endorsements adultContent
  updatedAt createdAt pictureUrl thumbnailUrl thumbnailLargeUrl uploader { name }"""

_SEARCH = """query paramodBrowse($filter: ModsFilter, $facets: ModsFacet, $sort: [ModsSort!], $offset: Int,
                     $count: Int) {
  mods(filter: $filter, facets: $facets, sort: $sort, offset: $offset, count: $count) {
    totalCount
    nodes { %s }
  }
}""" % _MOD_FIELDS

# Kategorien als Facette über die Paralives-Mods selbst: liefert genau die Namen, nach denen der
# categoryName-Filter sucht, samt Anzahl. (Die Abfrage categories(gameId) liefert dagegen die globalen
# Collection-Kategorien wie „Essentials“ oder „Vanilla Plus“, mit denen keine Mod etwas anfangen kann.)
_CATEGORIES = """query paramodCategories($filter: ModsFilter, $facets: ModsFacet) {
  mods(filter: $filter, facets: $facets, count: 1) {
    facetsData
    nodesFacets { facet value count }
  }
}"""
_CATEGORY_SAMPLE = """query paramodCategorySample($filter: ModsFilter, $offset: Int) {
  mods(filter: $filter, sort: [{downloads: {direction: DESC}}], offset: $offset, count: 100) {
    totalCount
    nodes { category }
  }
}"""

_cache: dict[str, tuple[float, object]] = {}
_category_mode: dict[str, str] = {}  # Kategorie → "filter", falls die Facette bei Nexus nichts findet
CACHE_SECONDS = 300  # gleiche Suche innerhalb von 5 Minuten kostet keine neue Anfrage


class BrowseError(pm.ParamodError):
    pass


def _cached(key: str, fn):
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < CACHE_SECONDS:
        return hit[1]
    val = fn()
    _cache[key] = (time.time(), val)
    return val


def clear_cache() -> None:
    _cache.clear()


# --------------------------------------------------------------------------- Nexus (GraphQL v2)

def _graphql(query: str, variables: dict) -> dict:
    headers = {"Content-Type": "application/json", "Accept": "application/json",
               "User-Agent": pm.USER_AGENT, "Application-Name": "paramod",
               "Application-Version": pm.__version__}
    key = nx.get_key()
    if key:
        headers["apikey"] = key
    req = urllib.request.Request(GRAPHQL, data=json.dumps({"query": query, "variables": variables}).encode(),
                                 headers=headers)
    _log.debug("Nexus-GraphQL %s", variables)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            res = json.load(r)
    except urllib.error.HTTPError as e:
        _log.warning("Nexus-GraphQL → HTTP %s %s", e.code, e.reason)
        if e.code == 401:
            raise BrowseError(t("Nexus lehnt den API-Key ab. In den Einstellungen neu eintragen.")) from e
        if e.code == 429:
            raise BrowseError(t("Nexus-Rate-Limit erreicht. Etwas weniger enthusiastisch suchen.")) from e
        raise BrowseError(t("Nexus-Suche fehlgeschlagen ({code}: {reason}).", code=e.code, reason=e.reason)) from e
    except urllib.error.URLError as e:
        _log.warning("Nexus-GraphQL nicht erreichbar: %s", e.reason)
        raise BrowseError(t("Nexus nicht erreichbar: {reason}", reason=e.reason)) from e
    if res.get("errors") and not res.get("data"):
        msg = "; ".join(err.get("message", "?") for err in res["errors"][:3])
        _log.warning("Nexus-GraphQL meldet Fehler: %s", msg)
        raise BrowseError(t("Nexus-Suche: {msg}", msg=msg))
    return res.get("data") or {}


def _nexus_item(n: dict, have: dict[int, str]) -> dict:
    mid = int(n["modId"])
    return {"source": "nexus", "id": mid, "name": n.get("name") or f"Mod {mid}",
            "summary": n.get("summary") or "", "author": n.get("author") or (n.get("uploader") or {}).get("name"),
            "version": n.get("version"), "downloads": n.get("downloads") or 0,
            "likes": n.get("endorsements") or 0, "likes_label": "Endorsements",
            "updated": (n.get("updatedAt") or "")[:10], "category": n.get("category"),
            "thumb_url": n.get("thumbnailLargeUrl") or n.get("thumbnailUrl") or n.get("pictureUrl"),
            "image_url": n.get("pictureUrl") or n.get("thumbnailLargeUrl"),
            "page_url": nx.mod_page(mid).split("?")[0], "installed": have.get(mid),
            "adult": bool(n.get("adultContent"))}


def nexus_search(term: str = "", sort: str = "Beliebt", category: str | None = None,
                 offset: int = 0, count: int = PAGE_SIZE, adult: bool = False) -> tuple[list[dict], int]:
    flt: dict = {"gameDomainName": [{"value": nx.GAME_DOMAIN, "op": "EQUALS"}]}
    term = term.strip()
    if term:
        # Name enthält den Begriff ODER Wortstamm passt („kitchen“ findet „Kitchens“)
        flt["filter"] = [{"op": "OR",
                          "name": [{"value": f"*{term}*", "op": "WILDCARD"}],
                          "nameStemmed": [{"value": term, "op": "MATCHES"}]}]
    if not adult:
        flt["adultContent"] = [{"value": False, "op": "EQUALS"}]
    field = SORTS.get(sort, SORTS["Beliebt"])[0]
    order = [{"relevance": {"direction": "DESC"}}] if term and sort == "Beliebt" else []
    order.append({field: {"direction": "ASC" if field == "name" else "DESC"}})
    variables = {"filter": flt, "sort": order, "offset": int(offset), "count": int(count)}
    as_filter = dict(variables, filter=dict(flt, categoryName=[{"value": category, "op": "EQUALS"}]))
    if category:
        # Kategorie wie auf der Nexus-Seite als Facette auswählen. Findet Nexus damit nichts, noch
        # einmal klassisch über den Filter, bevor wir „nichts gefunden“ behaupten. Was geklappt hat,
        # wird für die nächsten Seiten gemerkt.
        variables["facets"] = {"categoryName": [category]}
        if _category_mode.get(category) == "filter":
            variables = as_filter

    def fetch(v):
        return _cached("nx:" + json.dumps(v, sort_keys=True), lambda: _graphql(_SEARCH, v))
    page = fetch(variables).get("mods") or {}
    if category and not page.get("nodes") and variables is not as_filter:
        alt = fetch(as_filter).get("mods") or {}
        if alt.get("nodes"):
            _category_mode[category] = "filter"
            page = alt
    have = {int(meta["mod_id"]): name for name, meta in nx.nexus_mods().items() if meta.get("mod_id")}
    return [_nexus_item(n, have) for n in page.get("nodes") or []], int(page.get("totalCount") or 0)


def _facet_counts(page: dict) -> dict[str, int]:
    """Kategorie → Anzahl aus nodesFacets oder facetsData ({"categoryName": {"Gameplay": 76}})."""
    out: dict[str, int] = {}
    for f in page.get("nodesFacets") or []:
        if f.get("facet") == "categoryName" and f.get("value"):
            out[f["value"]] = int(f.get("count") or 0)
    if out:
        return out
    data = page.get("facetsData")
    if isinstance(data, str):
        try:
            data = json.loads(data)
        except ValueError:
            data = None
    if isinstance(data, dict):
        cats = data.get("categoryName") or {}
        if isinstance(cats, dict):
            out = {k: int(v or 0) for k, v in cats.items() if k}
        elif isinstance(cats, list):  # falls Nexus mal Listen liefert: [{"value":…, "count":…}]
            out = {c.get("value") or c.get("name"): int(c.get("count") or 0) for c in cats
                   if isinstance(c, dict) and (c.get("value") or c.get("name"))}
    return out


def nexus_categories(adult: bool = False) -> list[tuple[str, int | None]]:
    """[(Kategorie, Anzahl Mods)] für Paralives, so wie Nexus sie im Filter erwartet.
    Erst die Facette (eine Anfrage), sonst v1 games/paralives.json (braucht Key), sonst aus den
    meistgeladenen Mods zusammengesammelt."""
    flt: dict = {"gameDomainName": [{"value": nx.GAME_DOMAIN, "op": "EQUALS"}]}
    if not adult:
        flt["adultContent"] = [{"value": False, "op": "EQUALS"}]

    def from_facets():
        page = _graphql(_CATEGORIES, {"filter": flt, "facets": {"categoryName": []}}).get("mods") or {}
        return _facet_counts(page)

    def from_v1():
        if not nx.get_key():
            return {}
        game = nx._api(f"games/{nx.GAME_DOMAIN}.json")
        root = {c.get("category_id") for c in game.get("categories") or [] if c.get("parent_category") is False}
        return {c["name"]: None for c in game.get("categories") or []
                if c.get("name") and c.get("category_id") not in root}

    def from_sample():
        names: dict[str, int] = {}
        for offset in (0, 100, 200):
            page = _graphql(_CATEGORY_SAMPLE, {"filter": flt, "offset": offset}).get("mods") or {}
            for n in page.get("nodes") or []:
                if n.get("category"):
                    names[n["category"]] = names.get(n["category"], 0) + 1
            if offset + 100 >= int(page.get("totalCount") or 0):
                return names
        return {k: None for k in names}  # nur Stichprobe, Zahlen wären gelogen

    def load():
        for source in (from_facets, from_v1, from_sample):
            try:
                cats = source()
            except pm.ParamodError:
                cats = {}
            if cats:
                return sorted(cats.items(), key=lambda kv: kv[0].lower())
        return []
    return _cached(f"nx:categories:{adult}", load)


def nexus_install(mod_id: int, progress=None) -> str | None:
    """Premium: neueste Hauptdatei direkt installieren, gibt Namen zurück.
    Ohne Premium: None. Dann muss die Dateiseite geöffnet werden (nxm://-Weg)."""
    if not nx.is_premium():
        return None
    files = nx.mod_files(mod_id)
    best = nx.newest_successor(files, None)
    if not best:
        raise BrowseError(t("Die Mod hat keine Hauptdatei. Ich öffne die Seite, such dir was aus."))
    with nx._Lock():
        return nx.install_file(mod_id, int(best["file_id"]), progress=progress)


# --------------------------------------------------------------------------- CurseForge

def _cf_item(m: dict, have: dict[int, str]) -> dict:
    mid = int(m["id"])
    logo = m.get("logo") or {}
    shots = m.get("screenshots") or []
    cats = [c.get("name") for c in m.get("categories") or [] if c.get("name")]
    return {"source": "curseforge", "id": mid, "name": m.get("name") or f"Mod {mid}",
            "summary": m.get("summary") or "",
            "author": cf.authors(m),
            "version": (cf.newest_file(m.get("latestFiles") or []) or {}).get("displayName"),
            "downloads": int(m.get("downloadCount") or 0), "likes": m.get("thumbsUpCount") or 0,
            "likes_label": "Daumen hoch", "updated": (m.get("dateModified") or "")[:10],
            "category": cats[0] if cats else None,
            "thumb_url": logo.get("thumbnailUrl") or logo.get("url"),
            "image_url": (shots[0].get("url") if shots else None) or logo.get("url"),
            "page_url": cf.page_url(m), "installed": have.get(mid),
            "distributable": m.get("allowModDistribution") is not False, "adult": False}


def cf_search(term: str = "", sort: str = "Beliebt", category: int | None = None,
              offset: int = 0, count: int = PAGE_SIZE) -> tuple[list[dict], int]:
    key = f"cf:{term}|{sort}|{category}|{offset}|{count}"
    rows, total = _cached(key, lambda: cf.search(term, SORTS.get(sort, SORTS["Beliebt"])[1],
                                                 category, offset, count))
    have = {int(meta["mod_id"]): name for name, meta in cf.installed().items()}
    return [_cf_item(m, have) for m in rows], total


def cf_categories() -> list[dict]:
    return _cached("cf:categories", cf.categories)


# --------------------------------------------------------------------------- gemeinsam

def search(source: str, term: str = "", sort: str = "Beliebt", category=None,
           offset: int = 0, count: int = PAGE_SIZE, adult: bool = False) -> tuple[list[dict], int]:
    if source == "curseforge":
        if not cf.available():
            raise BrowseError(t("CurseForge braucht einen API-Key. Sobald er da ist: Einstellungen → CurseForge."))
        return cf_search(term, sort, category, offset, count)
    return nexus_search(term, sort, category, offset, count, adult)


def categories(source: str) -> list[tuple[str, object]]:
    """[(Anzeigename, Wert für search(category=…))]"""
    try:
        if source == "curseforge":
            return [(c["name"], c["id"]) for c in cf_categories()] if cf.available() else []
        adult = bool(pm.load_state()["settings"].get("browse_adult"))
        return [(f"{name} ({n})" if n is not None else name, name) for name, n in nexus_categories(adult)]
    except pm.ParamodError:
        return []  # ohne Kategorien geht's auch


def install(item: dict, progress=None) -> tuple[str | None, str | None]:
    """Installieren, so gut die Quelle es erlaubt. Gibt (installierter Name, zu öffnende URL) zurück;
    genau eins davon ist gesetzt."""
    if item["source"] == "curseforge":
        try:
            with nx._Lock():
                return cf.install(item["id"], progress=progress), None
        except cf.NotDistributable as e:
            return None, e.url
    name = nexus_install(item["id"], progress)
    return (name, None) if name else (None, nx.mod_page(item["id"]))
