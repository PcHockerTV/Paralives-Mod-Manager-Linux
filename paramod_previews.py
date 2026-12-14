#!/usr/bin/env python3
"""Vorschaubilder für Mods. Unabhängig von der Oberfläche, nur Standardbibliothek.

Woher die Bilder kommen, in dieser Reihenfolge:
  1. Lokal: ein Bild im Mod-Ordner (preview.png, thumbnail.jpg, icon.png, cover…, sonst das
     größte Bild in den obersten zwei Ebenen). Kostet nichts, braucht kein Netz.
  2. Nexus: picture_url aus der Mod-Info (braucht den API-Key, wird einmal geholt und gemerkt).
  3. Steam Workshop: preview_url aus GetPublishedFileDetails (öffentlich, ohne Key).
  4. CurseForge: Logo-URL, die beim Installieren gemerkt wurde.

Heruntergeladene Bilder landen in ~/.cache/paramod/previews. Für die Anzeige baut thumbnail()
ein PNG in passender Größe. Tk 8.6 kann von sich aus nur PNG/GIF; JPG/WebP wandelt Pillow um,
falls installiert, sonst ImageMagick. Gibt's beides nicht, gibt's bei JPG eben kein Bild.
"""
from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import urllib.request
from pathlib import Path

import paramod as pm
import paramod_log as plog

_log = plog.get("previews")

CACHE_DIR = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "paramod" / "previews"
IMAGE_EXT = (".png", ".jpg", ".jpeg", ".gif", ".webp")
PREFERRED = ("preview", "thumbnail", "thumb", "icon", "cover", "banner", "logo", "screenshot")
MAX_BYTES = 15 * 1024 * 1024  # Wer ein 200-MB-„Vorschaubild“ mitliefert, bekommt keins angezeigt.


# --------------------------------------------------------------------------- lokale Bilder

def mod_path(m: dict) -> Path | None:
    """Wo die Mod auf der Platte liegt (an oder aus)."""
    if m.get("path"):
        return Path(m["path"])
    name = m["name"]
    if m["kind"] == "mod":
        base = pm.find_mods_dir() if m["enabled"] else pm.DISABLED_DIR
    elif m["kind"] == "plugin":
        gd = pm.find_game_dir()
        base = (pm._plugins_dir(gd) if gd else None) if m["enabled"] else pm.DISABLED_PLUGINS_DIR
    else:
        return None
    return (base / name) if base else None


def _score(p: Path) -> tuple:
    stem = p.stem.lower()
    pref = next((i for i, w in enumerate(PREFERRED) if w in stem), len(PREFERRED))
    try:
        size = p.stat().st_size
    except OSError:
        size = 0
    return (pref, len(p.parts), -size)


def local_image(folder: Path | None) -> Path | None:
    """Bestes Bild im Mod-Ordner, höchstens zwei Ebenen tief."""
    if not folder or not folder.is_dir():
        return None
    found = []
    for depth_glob in ("*", "*/*"):
        for p in folder.glob(depth_glob):
            if p.suffix.lower() in IMAGE_EXT and p.is_file():
                try:
                    if 0 < p.stat().st_size <= MAX_BYTES:
                        found.append(p)
                except OSError:
                    pass
    return min(found, key=_score) if found else None


# --------------------------------------------------------------------------- Netz

def _cached_download(url: str) -> Path | None:
    if not url.startswith("https://"):
        return None
    ext = Path(url.split("?")[0]).suffix.lower()
    ext = ext if ext in IMAGE_EXT else ".img"
    dest = CACHE_DIR / (hashlib.sha1(url.encode()).hexdigest()[:20] + ext)
    if dest.is_file() and dest.stat().st_size:
        return dest
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(pm.safe_url(url), headers={"User-Agent": pm.USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            data = r.read(MAX_BYTES + 1)
    except Exception as e:  # noqa: BLE001 - kein Bild ist kein Weltuntergang
        _log.debug("Vorschaubild nicht geladen (%s): %s: %s", url, type(e).__name__, e)
        return None
    if not data or len(data) > MAX_BYTES:
        return None
    tmp = dest.with_suffix(dest.suffix + ".part")
    tmp.write_bytes(data)
    tmp.replace(dest)
    return dest


def nexus_picture_url(m: dict) -> str | None:
    nxm = m.get("nexus") or {}
    if not nxm.get("mod_id"):
        return None
    if "picture_url" in nxm:  # auch "" merken, damit wir nicht bei jedem Start nachfragen
        return nxm["picture_url"] or None
    import paramod_nexus as nx
    if not nx.get_key():
        return None
    try:
        url = nx.mod_info(int(nxm["mod_id"])).get("picture_url") or ""
    except Exception as e:  # noqa: BLE001
        _log.debug("Nexus-Bild-URL für %s nicht geholt: %s: %s", m.get("name"), type(e).__name__, e)
        return None
    nx._set_nexus(m["name"], picture_url=url)
    return url or None


def workshop_preview_url(m: dict) -> str | None:
    wid = m.get("workshop_id")
    if not wid:
        return None
    urls = pm.load_state().get("workshop_previews", {})
    if wid not in urls:
        pm.workshop_titles([wid])  # holt Titel und Vorschau-URL in einem Rutsch
        urls = pm.load_state().get("workshop_previews", {})
    return urls.get(wid) or None


def find_preview(m: dict, online: bool = True) -> Path | None:
    """Bilddatei für eine Mod (Original, beliebiges Format) oder None."""
    img = local_image(mod_path(m))
    if img or not online:
        return img
    if m.get("workshop"):
        url = workshop_preview_url(m)
    elif m.get("curseforge"):
        url = (m["curseforge"] or {}).get("logo")  # beim Installieren gemerkt, kostet keine Anfrage
    else:
        url = nexus_picture_url(m)
    return _cached_download(url) if url else None


# --------------------------------------------------------------------------- Thumbnails

def thumbnail(src: Path, size: tuple[int, int]) -> Path | None:
    """PNG, das in size passt (Seitenverhältnis bleibt). Gecacht nach Quelle+Größe+mtime.
    None, wenn das Format ohne Pillow/ImageMagick nicht lesbar ist."""
    try:
        st = src.stat()
    except OSError:
        return None
    key = hashlib.sha1(f"{src}|{st.st_mtime_ns}|{size}".encode()).hexdigest()[:20]
    dest = CACHE_DIR / "thumbs" / f"{key}.png"
    if dest.is_file():
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        from PIL import Image
        with Image.open(src) as im:
            im = im.convert("RGBA")
            im.thumbnail(size, Image.LANCZOS)
            im.save(dest, "PNG")
        return dest
    except ImportError:
        pass
    except Exception:  # noqa: BLE001 - kaputtes Bild
        return None
    magick = shutil.which("magick") or shutil.which("convert")
    if magick:
        try:
            subprocess.run([magick, f"{src}[0]", "-thumbnail", f"{size[0]}x{size[1]}>", str(dest)],
                           check=True, timeout=20, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return dest
        except Exception:  # noqa: BLE001
            return None
    # Notnagel: PNG/GIF kann Tk selbst, verkleinert wird dann grob in der GUI.
    return src if src.suffix.lower() in (".png", ".gif") else None


def can_convert() -> bool:
    try:
        import PIL  # noqa: F401
        return True
    except ImportError:
        return bool(shutil.which("magick") or shutil.which("convert"))
