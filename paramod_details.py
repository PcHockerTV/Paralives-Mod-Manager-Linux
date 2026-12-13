#!/usr/bin/env python3
"""Detailansicht fürs Stöbern: volle Beschreibung und Dateiliste einer Mod. Nur Standardbibliothek.

Nexus: GraphQL v2 (legacyModsByDomain für Beschreibung + gameId, danach modFiles). Mit persönlichem
  Key und wenn GraphQL zickt, als Ersatz die v1-API (mods/{id}.json, files.json).
  Beschreibungen sind BBCode, gern mit <br /> dazwischen. Wird hier zu schlichtem HTML.
CurseForge: /v1/mods/{id}/description (HTML) und /v1/mods/{id}/files.

Was rauskommt, ist absichtlich langweiliges HTML (Absätze, Listen, Links, Bilder, Tabellen), das
QTextBrowser anzeigen kann. Skripte, Styles, Formulare, iframes und alle Links außer http(s)/mailto
fliegen raus. Bilder bleiben als <img src="https://…">, die Oberfläche lädt sie selbst nach.

Einheitliches Dateiformat (File):
  id, name, version, category (MAIN/OPTIONAL/UPDATE/MISCELLANEOUS/OLD_VERSION/RELEASE/BETA/ALPHA),
  size (Bytes oder None), date (YYYY-MM-DD), description, primary (bool), available (bool)
"""
from __future__ import annotations

import html
import re
import time
from html.parser import HTMLParser

import paramod as pm
import paramod_browse as br
import paramod_curseforge as cf
import paramod_nexus as nx
from paramod_i18n import t

_DETAILS = """query paramodDetails($ids: [CompositeDomainWithIdInput!]!) {
  legacyModsByDomain(ids: $ids) { nodes { modId gameId name description } }
}"""
_FILES = """query paramodFiles($gameId: ID!, $modId: ID!) {
  modFiles(gameId: $gameId, modId: $modId) {
    fileId name version category date size sizeInBytes description primary
  }
}"""

# Reihenfolge in der Dateiliste: Hauptdateien zuerst, Altlasten zuletzt
CATEGORY_ORDER = ["MAIN", "RELEASE", "UPDATE", "OPTIONAL", "BETA", "ALPHA", "MISCELLANEOUS",
                  "OLD_VERSION", "ARCHIVED"]
CATEGORY_LABEL = {"MAIN": "Hauptdatei", "UPDATE": "Update", "OPTIONAL": "Optional",
                  "MISCELLANEOUS": "Sonstiges", "OLD_VERSION": "Alte Version", "ARCHIVED": "Archiviert",
                  "RELEASE": "Release", "BETA": "Beta", "ALPHA": "Alpha"}
_V1_CATEGORY = {"MAIN": "MAIN", "UPDATE": "UPDATE", "OPTIONAL": "OPTIONAL", "MISCELLANEOUS": "MISCELLANEOUS",
                "OLD_VERSION": "OLD_VERSION", "ARCHIVED": "ARCHIVED", "DELETED": "REMOVED"}
_CF_RELEASE = {1: "RELEASE", 2: "BETA", 3: "ALPHA"}
MAX_FILES = 60


class DetailsError(pm.ParamodError):
    pass


# --------------------------------------------------------------------------- HTML aufräumen

_ALLOWED = {"p", "br", "b", "strong", "i", "em", "u", "s", "strike", "del", "a", "ul", "ol", "li",
            "h1", "h2", "h3", "h4", "h5", "h6", "blockquote", "pre", "code", "hr", "span", "div",
            "table", "thead", "tbody", "tr", "td", "th", "center", "img", "font", "sub", "sup"}
_VOID = {"br", "hr", "img"}
_DROP_CONTENT = {"script", "style", "head", "title", "noscript", "template", "svg", "math", "button",
                 "select", "textarea", "form", "object", "embed", "canvas"}
_COLOR_RE = re.compile(r"^(#[0-9a-fA-F]{3,8}|[a-zA-Z]{3,20})$")


def safe_link(url: str | None) -> str | None:
    url = (url or "").strip()
    if url.startswith("//"):
        url = "https:" + url
    return url if re.match(r"^(https?://|mailto:)", url, re.I) else None


class _Sanitizer(HTMLParser):
    """Lässt nur harmlose Tags durch. Alles andere wird zu Text (bzw. verschwindet samt Inhalt)."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.out: list[str] = []
        self.stack: list[str] = []
        self.drop = 0
        self.images: list[str] = []

    def handle_starttag(self, tag, attrs):  # noqa: C901
        tag = tag.lower()
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag in _DROP_CONTENT:
            self.drop += 1
            return
        if self.drop:
            return
        if tag == "iframe":  # meist YouTube: als Link statt eingebettet
            src = safe_link(a.get("src"))
            if src:
                yt = re.search(r"youtube(?:-nocookie)?\.com/embed/([\w-]+)", src)
                url = f"https://www.youtube.com/watch?v={yt.group(1)}" if yt else src
                self.out.append(f'<p><a href="{html.escape(url)}">▶ {html.escape(t("Video ansehen"))}</a></p>')
            return
        if tag not in _ALLOWED:
            return
        keep = []
        if tag == "a":
            href = safe_link(a.get("href"))
            if href:
                keep.append(f'href="{html.escape(href)}"')
        elif tag == "img":
            src = safe_link(a.get("src"))
            if not src or not src.startswith("https://"):
                return
            self.images.append(src)
            self.out.append(f'<img src="{html.escape(src)}">')
            return
        elif tag in ("td", "th") and a.get("colspan", "").isdigit():
            keep.append(f'colspan="{a["colspan"]}"')
        elif tag == "font" and _COLOR_RE.match(a.get("color", "")):
            keep.append(f'color="{a["color"]}"')
        if tag in ("li", "p") and self.stack and self.stack[-1] == tag:
            self.handle_endtag(tag)  # <li>a<li>b: HTML schließt implizit, wir ausdrücklich
        style = a.get("style", "")
        if a.get("align", "").lower() in ("center", "right", "left") and tag in ("p", "div", "td", "th", "h1", "h2", "h3"):
            keep.append(f'align="{a["align"].lower()}"')
        elif "text-align" in style and tag in ("p", "div", "span", "h1", "h2", "h3", "h4", "h5", "h6"):
            m = re.search(r"text-align:\s*(center|right|left)", style)
            if m:
                keep.append(f'align="{m.group(1)}"')
        self.out.append(f"<{tag}{(' ' + ' '.join(keep)) if keep else ''}>")
        if tag not in _VOID:
            self.stack.append(tag)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag.lower() not in _VOID and self.stack and self.stack[-1] == tag.lower():
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag in _DROP_CONTENT:
            self.drop = max(0, self.drop - 1)
            return
        if self.drop or tag not in self.stack:
            return
        while self.stack:
            top = self.stack.pop()
            self.out.append(f"</{top}>")
            if top == tag:
                break

    def handle_data(self, data):
        if not self.drop:
            self.out.append(html.escape(data, quote=False))

    def result(self) -> str:
        self.close()
        return "".join(self.out) + "".join(f"</{x}>" for x in reversed(self.stack))


def sanitize_html(raw: str) -> tuple[str, list[str]]:
    """(sauberes HTML, Bild-URLs)"""
    s = _Sanitizer()
    s.feed(raw or "")
    return s.result(), s.images


# --------------------------------------------------------------------------- BBCode (Nexus)

_SIZE_PT = {"1": "x-small", "2": "small", "3": "medium", "4": "large", "5": "x-large", "6": "xx-large",
            "7": "xx-large"}


def _bb_url(m: re.Match) -> str:
    target, text = m.group(1), m.group(2)
    href = safe_link(html.unescape(target or text).strip("\"' "))
    return f'<a href="{html.escape(href)}">{text}</a>' if href else text


def _bb_img(m: re.Match) -> str:
    src = safe_link(html.unescape(m.group(1)).strip())
    return f'<img src="{html.escape(src)}">' if src and src.startswith("https://") else ""


def _bb_youtube(m: re.Match) -> str:
    vid = re.sub(r"[^\w-]", "", html.unescape(m.group(1)).split("v=")[-1].split("/")[-1])
    url = f"https://www.youtube.com/watch?v={vid}"
    return f'<p><a href="{url}">▶ {html.escape(t("Video ansehen"))}</a></p>' if vid else ""


def _bb_list(m: re.Match) -> str:
    tag = "ol" if m.group(1) else "ul"
    items = [x.strip() for x in re.split(r"\[\*\]", m.group(2))]
    head, items = items[0], items[1:]
    body = "".join(f"<li>{re.sub(r'^(<br>)+|(<br>)+$', '', x)}</li>" for x in items if x)
    return f"{head}<{tag}>{body}</{tag}>"


_BB_SIMPLE = [
    (r"\[b\](.*?)\[/b\]", r"<b>\1</b>"), (r"\[i\](.*?)\[/i\]", r"<i>\1</i>"),
    (r"\[u\](.*?)\[/u\]", r"<u>\1</u>"), (r"\[s\](.*?)\[/s\]", r"<s>\1</s>"),
    (r"\[center\](.*?)\[/center\]", r'<div align="center">\1</div>'),
    (r"\[right\](.*?)\[/right\]", r'<div align="right">\1</div>'),
    (r"\[left\](.*?)\[/left\]", r"<div>\1</div>"),
    (r"\[code\](.*?)\[/code\]", r"<pre>\1</pre>"),
    (r"\[heading\](.*?)\[/heading\]", r"<h3>\1</h3>"),
    (r"\[quote(?:=[^\]]*)?\](.*?)\[/quote\]", r"<blockquote>\1</blockquote>"),
    (r"\[spoiler(?:=[^\]]*)?\](.*?)\[/spoiler\]", r"<blockquote>\1</blockquote>"),
    (r"\[font=[^\]]*\](.*?)\[/font\]", r"\1"),
    (r"\[(?:line|hr)\]", r"<hr>"),
]


def bbcode_to_html(text: str) -> str:
    """Nexus-BBCode (samt eingestreutem <br />) → einfaches HTML. Ergebnis noch durch sanitize_html."""
    s = html.unescape(text or "").replace("\r\n", "\n")
    s = re.sub(r"<br\s*/?>", "\n", s, flags=re.I)
    s = html.escape(s, quote=False)
    flags = re.I | re.S
    for _ in range(4):  # verschachtelte Tags von innen nach außen
        before = s
        for pat, rep in _BB_SIMPLE:
            s = re.sub(pat, rep, s, flags=flags)
        s = re.sub(r"\[url(?:=([^\]]*))?\](.*?)\[/url\]", _bb_url, s, flags=flags)
        s = re.sub(r"\[img(?:=[^\]]*)?\](.*?)\[/img\]", _bb_img, s, flags=flags)
        s = re.sub(r"\[youtube\](.*?)\[/youtube\]", _bb_youtube, s, flags=flags)
        s = re.sub(r"\[size=\"?(\d)\"?\](.*?)\[/size\]",
                   lambda m: f'<span style="font-size:{_SIZE_PT.get(m.group(1), "medium")}">{m.group(2)}</span>'
                   if m.group(1) in ("4", "5", "6", "7") else m.group(2), s, flags=flags)
        s = re.sub(r"\[colou?r=\"?([#\w]+)\"?\](.*?)\[/colou?r\]",
                   lambda m: f'<font color="{m.group(1)}">{m.group(2)}</font>' if _COLOR_RE.match(m.group(1))
                   else m.group(2), s, flags=flags)
        s = re.sub(r"\[list(=1|=a|=i)?\](.*?)\[/list\]", _bb_list, s, flags=flags)
        if s == before:
            break
    s = s.replace("\n", "<br>")
    # große Schrift überlebt sanitize_html nicht (style wird entfernt) → als Überschrift
    s = re.sub(r'<span style="font-size:(x-large|xx-large)">(.*?)</span>', r"<h2>\2</h2>", s, flags=flags)
    s = re.sub(r'<span style="font-size:large">(.*?)</span>', r"<h3>\1</h3>", s, flags=flags)
    s = re.sub(r"(<br>\s*){3,}", "<br><br>", s)
    return s


def render(raw: str, bbcode: bool) -> tuple[str, list[str]]:
    if not (raw or "").strip():
        return "<p><i>" + html.escape(t("Keine Beschreibung. Der Autor lässt die Mod für sich sprechen.")) + "</i></p>", []
    return sanitize_html(bbcode_to_html(raw) if bbcode else raw)


# --------------------------------------------------------------------------- Laden

def _date(v) -> str:
    if isinstance(v, (int, float)) and v > 0:
        return time.strftime("%Y-%m-%d", time.gmtime(v))
    return str(v or "")[:10]


def _sort_files(files: list[dict]) -> list[dict]:
    order = {c: i for i, c in enumerate(CATEGORY_ORDER)}
    files = [f for f in files if f.get("category") not in ("REMOVED", "DELETED")]
    files.sort(key=lambda f: f.get("date") or "", reverse=True)
    files.sort(key=lambda f: order.get(f.get("category") or "", len(order)))
    return files[:MAX_FILES]


def _nexus_graphql(mod_id: int) -> tuple[str, list[dict]]:
    data = br._graphql(_DETAILS, {"ids": [{"gameDomain": nx.GAME_DOMAIN, "modId": int(mod_id)}]})
    nodes = (data.get("legacyModsByDomain") or {}).get("nodes") or []
    if not nodes:
        raise DetailsError(t("Nexus kennt die Mod {id} nicht (mehr).", id=mod_id))
    node = nodes[0]
    rows = br._graphql(_FILES, {"gameId": str(node["gameId"]), "modId": str(mod_id)}).get("modFiles") or []
    files = [{"id": int(f["fileId"]), "name": f.get("name") or "?", "version": f.get("version") or "",
              "category": f.get("category") or "MISCELLANEOUS",
              "size": int(f.get("sizeInBytes") or 0) or (int(f.get("size") or 0) * 1024) or None,
              "date": _date(f.get("date")), "description": f.get("description") or "",
              "primary": bool(f.get("primary")), "available": True} for f in rows]
    return node.get("description") or "", files


def _nexus_v1(mod_id: int) -> tuple[str, list[dict]]:
    info = nx.mod_info(mod_id)
    rows = nx.mod_files(mod_id).get("files") or []
    files = [{"id": int(f["file_id"]), "name": f.get("name") or f.get("file_name") or "?",
              "version": f.get("version") or f.get("mod_version") or "",
              "category": _V1_CATEGORY.get(f.get("category_name") or "", "MISCELLANEOUS"),
              "size": int(f.get("size_in_bytes") or 0) or (int(f.get("size_kb") or 0) * 1024) or None,
              "date": _date(f.get("uploaded_timestamp")), "description": f.get("description") or "",
              "primary": bool(f.get("is_primary")), "available": True} for f in rows]
    return info.get("description") or "", files


def nexus_details(mod_id: int) -> dict:
    try:
        raw, files = _nexus_graphql(mod_id)
    except pm.ParamodError:
        if not nx.get_key():
            raise
        raw, files = _nexus_v1(mod_id)  # GraphQL kaputt/anders als gedacht: alte API kann das auch
    body, images = render(raw, bbcode=True)
    return {"html": body, "images": images, "files": _sort_files(files)}


def cf_details(mod_id: int) -> dict:
    if not cf.available():
        raise DetailsError(t("CurseForge braucht einen API-Key. Sobald er da ist: Einstellungen → CurseForge."))
    raw = cf.description(mod_id)
    rows = cf.mod_files(mod_id)
    files = [{"id": int(f["id"]), "name": f.get("displayName") or f.get("fileName") or "?",
              "version": "", "category": _CF_RELEASE.get(f.get("releaseType"), "RELEASE"),
              "size": int(f.get("fileLength") or 0) or None, "date": _date(f.get("fileDate")),
              "description": f.get("fileName") or "", "primary": False,
              "available": f.get("isAvailable", True) is not False} for f in rows]
    body, images = render(raw, bbcode=False)
    return {"html": body, "images": images, "files": _sort_files(files)}


def details(item: dict) -> dict:
    """{"html", "images", "files"} für ein Item aus paramod_browse. Ergebnis 5 Minuten gecacht."""
    fn = cf_details if item["source"] == "curseforge" else nexus_details
    return br._cached(f"details:{item['source']}:{item['id']}", lambda: fn(int(item["id"])))


def file_page(item: dict, file_id: int) -> str:
    """Seite, auf der man genau diese Datei laden kann."""
    if item["source"] == "curseforge":
        return f"{item['page_url'].rstrip('/')}/files/{int(file_id)}"
    return nx.mod_page(item["id"], file_id)


def install_file(item: dict, file_id: int, progress=None) -> tuple[str | None, str | None]:
    """Gewählte Datei installieren. Wie paramod_browse.install: (Name, None) oder (None, zu öffnende URL)."""
    if item["source"] == "curseforge":
        try:
            with nx._Lock():
                return cf.install(item["id"], file_id, progress=progress), None
        except cf.NotDistributable:
            return None, file_page(item, file_id)
    if not nx.is_premium():
        return None, file_page(item, file_id)
    with nx._Lock():
        return nx.install_file(int(item["id"]), int(file_id), progress=progress), None
