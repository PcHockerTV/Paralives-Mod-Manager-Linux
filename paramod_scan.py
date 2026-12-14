"""Grobe Prüfung von Mod-Archiven und -Ordnern vor dem Installieren. Nur stdlib.

Zwei Stufen:
  * "block": Archiv-Hygiene. Pfade, die aus dem Zielordner ausbrechen (../, absolute Pfade,
    Laufwerksbuchstaben), Symlinks, Sonderdateien und Zip-Bomben. Das wird nie installiert,
    auch nicht auf Nachfrage, weil es nichts Legitimes gibt, das so aussehen muss.
  * "warn": Dinge, die in einer Paralives-Mod nichts zu suchen haben (Programme, Skripte,
    getarnte Programme, native DLLs, DLLs ohne BepInEx-Bezug). Der Nutzer entscheidet.

WICHTIG: Das ist KEIN Virenscanner. Nichts gefunden heißt nicht sicher, und eine Warnung heißt nicht
schädlich. Texte dürfen nirgends „sicher“ behaupten (Nutzer-Vorgabe).
"""
from __future__ import annotations

import os
import re
import shutil
import stat
import zipfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

import paramod_log as plog
from paramod_i18n import t

log = plog.get("scan")

# Zip-Bomben-Grenzen. Großzügig, Paralives-Mods mit Texturen haben gern ein paar hundert MB.
MAX_FILES = 50_000
MAX_TOTAL = 8 * 1024**3          # entpackt insgesamt
MAX_RATIO = 250                  # Kompressionsfaktor einer Datei …
RATIO_MIN_SIZE = 16 * 1024**2    # … ab dieser entpackten Größe (kleine Textdateien dürfen gut packen)
DLL_READ_MAX = 32 * 1024**2      # so viel einer DLL lesen wir höchstens zum Nachsehen
HEAD = 8                          # Bytes für die Dateityp-Erkennung

# Programme und Skripte, die in einer Paralives-Mod (Unity, Proton) nichts verloren haben.
EXEC_EXT = {
    ".exe", ".com", ".scr", ".pif", ".msi", ".msp", ".cpl", ".bat", ".cmd", ".ps1", ".psm1", ".psd1",
    ".vbs", ".vbe", ".js", ".jse", ".wsf", ".wsh", ".hta", ".lnk", ".reg", ".scf", ".jar",
    ".sh", ".bash", ".zsh", ".command", ".run", ".appimage", ".desktop", ".py", ".pyw", ".pl",
    ".so", ".dylib", ".elf",
}
# Native DLLs, die BepInEx selbst mitbringt (Doorstop). Alles andere Native ist auffällig.
NATIVE_OK = {"winhttp.dll"}
# Dateien, bei denen ein Windows-Programm-Kopf (MZ) normal ist.
PE_EXT = {".dll", ".exe", ".com", ".scr", ".cpl", ".msi", ".sys", ".ocx", ".mui", ".pyd", ".ax"}


@dataclass
class Finding:
    level: str   # "block" oder "warn"
    sid: str     # sprachunabhängige Kennung (für Log, Tests, state.json)
    path: str    # betroffener Pfad im Archiv/Ordner ("" = ganzes Archiv)
    text: str    # übersetzte Beschreibung

    def as_dict(self) -> dict:
        return {"level": self.level, "sid": self.sid, "path": self.path}


def disclaimer() -> str:
    return t("paramod prüft nur grob: Pfade, Dateitypen und ob sich Programme als etwas anderes ausgeben. "
             "Das ist kein Virenscanner. Wenn nichts gemeldet wird, heißt das nicht, dass die Mod sicher ist. "
             "Und eine Warnung heißt nicht, dass sie schädlich ist.")


def human(n: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024
    return str(n)


# --------------------------------------------------------------------------- Pfade

_DRIVE = re.compile(r"^[A-Za-z]:")


def bad_path(name: str) -> str | None:
    """sid, wenn der Name aus dem Zielordner ausbrechen könnte, sonst None.
    Backslashes zählen als Trenner, weil Windows-Zips die gern benutzen."""
    if "\x00" in name:
        return "bad_name"
    n = name.replace("\\", "/")
    if n.startswith("/") or _DRIVE.match(n):
        return "abs_path"
    if ".." in PurePosixPath(n).parts:
        return "parent_path"
    return None


def _path_finding(sid: str, path: str) -> Finding:
    texts = {
        "bad_name": t("Kaputter Dateiname (Nullbyte): {path}", path=path.replace("\x00", "\\0")),
        "abs_path": t("Absoluter Pfad, würde irgendwo auf der Platte landen: {path}", path=path),
        "parent_path": t("Pfad zeigt aus dem Ordner heraus (../): {path}", path=path),
    }
    return Finding("block", sid, path, texts[sid])


# --------------------------------------------------------------------------- Hygiene (block)

def zip_hygiene(zf: zipfile.ZipFile) -> list[Finding]:
    """Alles, was nie entpackt werden darf. Schnell, liest nur das Inhaltsverzeichnis."""
    out: list[Finding] = []
    infos = zf.infolist()
    total = 0
    for i in infos:
        sid = bad_path(i.filename)
        if sid:
            out.append(_path_finding(sid, i.filename))
        mode = i.external_attr >> 16
        if stat.S_ISLNK(mode):
            out.append(Finding("block", "symlink", i.filename,
                               t("Symlink im Archiv, könnte auf Dateien außerhalb zeigen: {path}", path=i.filename)))
        elif mode and stat.S_IFMT(mode) and not (stat.S_ISREG(mode) or stat.S_ISDIR(mode)):
            out.append(Finding("block", "special", i.filename,
                               t("Sonderdatei (Gerät, FIFO o. ä.): {path}", path=i.filename)))
        total += i.file_size
        if i.file_size >= RATIO_MIN_SIZE and i.file_size > MAX_RATIO * max(i.compress_size, 1):
            out.append(Finding("block", "ratio", i.filename,
                               t("{path} bläht sich beim Entpacken über {ratio}-fach auf ({size}). "
                                 "Riecht nach Zip-Bombe.", path=i.filename, ratio=MAX_RATIO,
                                 size=human(i.file_size))))
    if len(infos) > MAX_FILES:
        out.append(Finding("block", "too_many", "",
                           t("Zu viele Dateien im Archiv ({n}, Grenze {max}). Riecht nach Zip-Bombe.",
                             n=len(infos), max=MAX_FILES)))
    if total > MAX_TOTAL:
        out.append(Finding("block", "too_big", "",
                           t("Entpackt wären das {size}, Grenze ist {max}. Riecht nach Zip-Bombe.",
                             size=human(total), max=human(MAX_TOTAL))))
    return out


def space_check(zf: zipfile.ZipFile, dest: Path) -> list[Finding]:
    """Passt das Entpackte überhaupt hin? Lieber vorher meckern als mit halbem Ordner abbrechen."""
    need = sum(i.file_size for i in zf.infolist())
    probe = dest
    while not probe.exists() and probe != probe.parent:
        probe = probe.parent
    try:
        free = shutil.disk_usage(probe).free
    except OSError:
        return []
    if need > free:
        return [Finding("block", "no_space", "",
                        t("Zum Entpacken braucht's {size}, frei sind nur {free}.",
                          size=human(need), free=human(free)))]
    return []


def tree_hygiene(root: Path) -> list[Finding]:
    """Für lokale Ordner (Drag & Drop): Symlinks und Sonderdateien. copytree würde Symlinks
    sonst einfach folgen und die Dateien kopieren, auf die sie zeigen."""
    out: list[Finding] = []
    if not root.is_dir():
        return out
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        for n in dirnames + filenames:
            p = Path(dirpath) / n
            rel = p.relative_to(root).as_posix()
            try:
                mode = p.lstat().st_mode
            except OSError:
                continue
            if stat.S_ISLNK(mode):
                out.append(Finding("block", "symlink", rel,
                                   t("Symlink im Ordner, könnte auf Dateien außerhalb zeigen: {path}", path=rel)))
            elif not (stat.S_ISREG(mode) or stat.S_ISDIR(mode)):
                out.append(Finding("block", "special", rel,
                                   t("Sonderdatei (Gerät, FIFO o. ä.): {path}", path=rel)))
    return out


# --------------------------------------------------------------------------- Inhalt (warn)

def _content(entries) -> list[Finding]:
    """entries: (relpfad, öffnen()) – öffnen liefert ein Datei-Objekt zum Lesen."""
    out: list[Finding] = []
    dlls: list[tuple[str, bool, bool]] = []  # (pfad, ist .NET, erwähnt BepInEx)
    for rel, opener in entries:
        name = PurePosixPath(rel.replace("\\", "/")).name
        low = name.lower()
        ext = os.path.splitext(low)[1]
        if ext in EXEC_EXT:
            out.append(Finding("warn", "exec", rel,
                               t("Programm oder Skript ({ext}): {path}", ext=ext, path=rel)))
            continue
        try:
            with opener() as fh:
                head = fh.read(HEAD)
                data = head + fh.read(DLL_READ_MAX - HEAD) if ext == ".dll" and head[:2] == b"MZ" else head
        except Exception as e:  # noqa: BLE001 – kaputter Eintrag: der Entpacker meckert später selbst
            log.debug("Konnte %s nicht lesen: %s", rel, e)
            continue
        if head.startswith(b"\x7fELF"):
            out.append(Finding("warn", "disguised", rel,
                               t("{path} ist ein Linux-Programm (ELF). In einer Paralives-Mod sehr seltsam.",
                                 path=rel)))
        elif head[:2] == b"MZ" and ext not in PE_EXT:
            out.append(Finding("warn", "disguised", rel,
                               t("{path} heißt wie eine harmlose Datei, ist aber ein Windows-Programm.",
                                 path=rel)))
        elif head[:2] == b"#!" and ext not in (".txt", ".md"):
            out.append(Finding("warn", "disguised", rel,
                               t("{path} ist ein ausführbares Skript (#!), auch wenn die Endung anders aussieht.",
                                 path=rel)))
        elif ext == ".dll" and head[:2] == b"MZ":
            dlls.append((rel, b"BSJB" in data, b"BepInEx" in data))

    for rel, dotnet, _ in dlls:
        if not dotnet and PurePosixPath(rel.replace("\\", "/")).name.lower() not in NATIVE_OK:
            out.append(Finding("warn", "native_dll", rel,
                               t("{path} ist eine native Windows-DLL, kein .NET-Plugin. Für Paralives-Mods "
                                 "ungewöhnlich.", path=rel)))
    managed = [d for d in dlls if d[1]]
    if managed and not any(d[2] for d in managed):
        for rel, _, _ in managed:
            out.append(Finding("warn", "dll_no_bepinex", rel,
                               t("{path}: DLL ohne erkennbaren BepInEx-Bezug. paramod würde sie trotzdem "
                                 "nach BepInEx/plugins legen.", path=rel)))
    return out


def scan_zip(zf: zipfile.ZipFile) -> list[Finding]:
    found = zip_hygiene(zf)
    if any(f.level == "block" for f in found):
        return found  # Inhalt eines Archivs, das eh nicht entpackt wird, interessiert nicht mehr
    entries = [(i.filename, lambda i=i: zf.open(i)) for i in zf.infolist() if not i.is_dir()]
    return found + _content(entries)


def scan_path(src: Path) -> list[Finding]:
    """Lokale Datei oder lokaler Ordner. Zips werden als Zip geprüft."""
    if src.is_file() and zipfile.is_zipfile(src):
        with zipfile.ZipFile(src) as zf:
            return scan_zip(zf)
    if src.is_dir():
        found = tree_hygiene(src)
        if any(f.level == "block" for f in found):
            return found
        entries = [(p.relative_to(src).as_posix(), lambda p=p: open(p, "rb"))
                   for p in sorted(src.rglob("*")) if p.is_file() and not p.is_symlink()]
        return found + _content(entries)
    return _content([(src.name, lambda: open(src, "rb"))])


# --------------------------------------------------------------------------- Ausgabe

def blocking(found: list[Finding]) -> list[Finding]:
    return [f for f in found if f.level == "block"]


def warnings(found: list[Finding]) -> list[Finding]:
    return [f for f in found if f.level == "warn"]


def summary(found: list[Finding], limit: int = 10) -> str:
    lines = ["• " + f.text for f in found[:limit]]
    if len(found) > limit:
        lines.append(t("… und {n} weitere.", n=len(found) - limit))
    return "\n".join(lines)


def log_findings(found: list[Finding], what: str) -> None:
    for f in found:
        log.warning("%s: [%s/%s] %s", what, f.level, f.sid, f.path or "-")
