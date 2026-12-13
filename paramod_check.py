"""Konflikte & Probleme finden – nur das, was sich ehrlich erkennen lässt. Nur stdlib.

Erkennt:
  * doppelte Mods (gleiche Nexus-/CurseForge-ID, fast gleicher Name, identischer Inhalt)
  * Script-Mods ohne BepInEx, fehlende Steam-Startoption
  * leere/kaputte Mods (leerer Ordner, 0-Byte-Datei, doppelt verschachtelt, Plugin ohne .dll,
    verwaiste Einträge, deren Dateien weg sind)
  * gleiche Dateien in mehreren Mods (gleiche DLL in mehreren Plugins, Framework-Mods, die sich
    gegenseitig Dateien überschreiben)
  * veraltete Mods (Update bei Nexus/CurseForge bekannt)
  * Fehler aus dem BepInEx-Log des letzten Spielstarts

Erkennt NICHT (steht auch in der Oberfläche): ob eine Mod zur Spielversion passt, ob zwei normale Mods
dieselben Spielinhalte ändern (Paralives' Mod-Format ist nicht dokumentiert) und Fehler, die das Spiel
nirgends hinschreibt, wo paramod sie lesen kann.
"""
from __future__ import annotations

import hashlib
import json
import re
import time
from pathlib import Path

import paramod as pm
import paramod_i18n as i18n
from paramod_i18n import t

LEVELS = ("error", "warn", "info")

BLIND_SPOTS = (
    "Ob eine Mod zur aktuellen Spielversion passt: Paralives-Mods tragen keine Versionsangabe, die man prüfen könnte.",
    "Ob zwei normale Mods dieselben Spielinhalte ändern: Das Mod-Format ist nicht dokumentiert, paramod sieht nur Dateien.",
    "Fehler im Spiel, die nicht im BepInEx-Log landen.",
    "Ob eine Workshop-Mod im Spiel an oder aus ist.",
)

_VERSION_TAIL = re.compile(r"([\s._-]+(v|ver|version)?[\s._-]*\d+([._-]\d+)*[a-z]?)+$")
_COPY_TAIL = re.compile(r"(\s*\(\d+\)|[\s_-]*(copy|kopie))+$")


def norm_name(name: str) -> str:
    """'My_Cool-Mod v1.2 (1).mod' → 'mycoolmod'. Für „vermutlich dieselbe Mod“."""
    n = name.lower().removeprefix("workshop:")
    for ext in (".mod", ".paralives", ".dll", ".zip"):
        if n.endswith(ext):
            n = n[: -len(ext)]
    n = _COPY_TAIL.sub("", n)
    n = _VERSION_TAIL.sub("", n)
    return re.sub(r"[^a-z0-9]", "", n)


def _files(p: Path | None) -> list[tuple[str, int]]:
    """(relativer Pfad, Größe) aller Dateien unter p."""
    if p is None or not p.exists():
        return []
    if p.is_file():
        return [(p.name, p.stat().st_size)]
    out = []
    for f in p.rglob("*"):
        try:
            if f.is_file():
                out.append((f.relative_to(p).as_posix(), f.stat().st_size))
        except OSError:
            pass
    return sorted(out)


def _framework_files(m: dict, meta: dict, gd: Path | None) -> list[tuple[str, int]]:
    if not m["enabled"]:
        return _files(pm.DISABLED_FILES_DIR / m["name"])
    out = []
    for f in meta.get("files", []):
        p = gd / f if gd else None
        if p is not None and p.is_file():
            out.append((f, p.stat().st_size))
    return out


def _problem(level: str, kind: str, title: str, detail: str, mods: list[str], sid: str = "") -> dict:
    """sid = sprachunabhängige Kennung, was genau das Problem ist (z. B. welche DLL). Geht in den
    Fingerabdruck fürs Ignorieren ein, damit „gleiche DLL, aber jetzt eine andere“ wieder auftaucht."""
    return {"level": level, "kind": kind, "title": title, "detail": detail, "mods": sorted(set(mods)),
            "sid": sid}


def check(mods: list[dict] | None = None, mods_dir: Path | None = None, game_dir: Path | None = None,
          log_file: Path | None = None) -> dict:
    """Alle Prüfungen. Ergebnis: {"problems": [...], "sizes": {name: bytes}, "checked_at": ts}.
    Ein Problem: level (error/warn/info), kind, title, detail, mods (betroffene Namen)."""
    state = pm.load_state()
    mods = mods if mods is not None else pm.list_mods(mods_dir, game_dir)
    gd = game_dir or pm.find_game_dir()
    shown = {m["name"]: pm.shown_name(m) for m in mods}
    problems: list[dict] = []
    files: dict[str, list[tuple[str, int]]] = {}
    sizes: dict[str, int] = {}

    for m in mods:
        meta = state["mods"].get(m["name"]) or {}
        if m["kind"] == "framework":
            fl = _framework_files(m, meta, gd)
        else:
            fl = _files(pm.locate(m, mods_dir, game_dir))
        files[m["name"]] = fl
        sizes[m["name"]] = sum(s for _, s in fl)

    q1, q2 = ("“", "”") if i18n.lang() == "en" else ("„", "“")

    def names(ns):
        return ", ".join(f"{q1}{shown.get(n, n)}{q2}" for n in sorted(set(ns)))

    # ---------------------------------------------------------------- leer / kaputt
    for m in mods:
        if m["workshop"]:
            continue
        n, fl = m["name"], files[m["name"]]
        p = pm.locate(m, mods_dir, game_dir) if m["kind"] != "framework" else None
        if m["kind"] == "framework":
            if not fl:
                problems.append(_problem("error", "broken", t("Dateien fehlen"),
                                         t("paramod kennt {x}, aber keine ihrer Dateien ist mehr da. "
                                           "Neu installieren oder entfernen.", x=names([n])), [n], "missing-files"))
            continue
        if p is not None and p.is_file():
            if fl and fl[0][1] == 0:
                problems.append(_problem("error", "broken", t("Leere Datei"),
                                         t("{x} ist 0 Byte groß. Download kaputt? Neu installieren.",
                                           x=names([n])), [n], "empty-file"))
            continue
        if not fl:
            problems.append(_problem("error", "broken", t("Leerer Ordner"),
                                     t("In {x} liegt keine einzige Datei. Das Spiel lädt da nichts.",
                                       x=names([n])), [n], "empty-dir"))
            continue
        if m["kind"] == "plugin" and not any(f.lower().endswith(".dll") for f, _ in fl):
            problems.append(_problem("warn", "broken", t("Script-Mod ohne .dll"),
                                     t("{x} liegt bei den BepInEx-Plugins, enthält aber keine .dll. "
                                       "BepInEx lädt davon nichts.", x=names([n])), [n], "no-dll"))
        if m["kind"] == "mod" and p is not None and p.is_dir():
            top = [c for c in p.iterdir() if c.name not in (".DS_Store", "__MACOSX")]
            # Nur der klassische Fall „Zip enthielt Ordner im Ordner“: Unterordner heißt wie die Mod
            # oder endet selbst auf .mod. Ein einzelner Unterordner allein kann auch Absicht sein.
            if len(top) == 1 and top[0].is_dir() and (
                    top[0].name.lower().endswith(".mod") or norm_name(top[0].name) == norm_name(n)):
                problems.append(_problem("warn", "broken", t("Doppelt verschachtelt"),
                                         t("{x} enthält nur den Unterordner „{sub}“. Vermutlich wurde ein "
                                           "Ordner zu viel ausgepackt, dann findet das Spiel die Mod nicht.",
                                           x=names([n]), sub=top[0].name), [n], "nested:" + top[0].name))
        if m["kind"] in ("mod", "plugin"):
            active, parked = pm._locations(n, m["kind"], mods_dir, game_dir)
            if active is not None and active.exists() and parked.exists():
                problems.append(_problem("warn", "duplicate", t("Gleichzeitig an und aus"),
                                         t("{x} liegt einmal aktiv im Spiel und einmal geparkt bei paramod. "
                                           "Vermutlich von Hand zurückkopiert. Eine Kopie löschen.",
                                           x=names([n])), [n], "on-and-off"))
    listed = {m["name"] for m in mods}
    for n, meta in state["mods"].items():
        if n not in listed and meta.get("kind") in ("mod", "plugin") and meta.get("source"):
            problems.append(_problem("info", "orphan", t("Verwaister Eintrag"),
                                     t("„{n}“ steht noch in paramods Liste, die Dateien sind aber weg "
                                       "(von Hand gelöscht?). Stört nicht, nur Karteileiche.", n=n), [], "orphan:" + n))

    # ---------------------------------------------------------------- doppelt
    seen: list[set[str]] = []

    def dup(group: list[str], title: str, detail: str, level: str = "warn", sid: str = ""):
        g = set(group)
        if len(g) < 2 or any(g <= s for s in seen):
            return
        seen.append(g)
        problems.append(_problem(level, "duplicate", title, detail, list(g), sid))

    by_src: dict[tuple, list[str]] = {}
    for m in mods:
        for src in ("nexus", "curseforge"):
            mid = (m.get(src) or {}).get("mod_id")
            if mid:
                by_src.setdefault((src, int(mid)), []).append(m["name"])
    for (src, mid), group in by_src.items():
        dup(group, t("Doppelt installiert"),
            t("{x} sind dieselbe Mod ({src} {id}). Eine davon reicht, sonst gewinnt eine zufällig.",
              x=names(group), src="Nexus" if src == "nexus" else "CurseForge", id=mid), "error", f"same-id:{src}:{mid}")

    by_sig: dict[tuple, list[str]] = {}
    for m in mods:
        fl = files[m["name"]]
        if fl and sum(s for _, s in fl) > 0:
            by_sig.setdefault(tuple(fl), []).append(m["name"])
    for group in by_sig.values():
        dup(group, t("Identischer Inhalt"),
            t("{x} enthalten exakt dieselben Dateien. Das ist dieselbe Mod zweimal.", x=names(group)), "error", "same-content")

    by_norm: dict[str, list[str]] = {}
    for m in mods:
        key = norm_name(m["title"] or m["name"]) if m["workshop"] else norm_name(m["name"])
        if len(key) >= 3:
            by_norm.setdefault(key, []).append(m["name"])
    for group in by_norm.values():
        dup(group, t("Vermutlich doppelt"),
            t("{x} heißen fast gleich (anderes Versionsanhängsel, „(1)“ o. Ä.). Vielleicht alte und neue "
              "Version nebeneinander?", x=names(group)), sid="similar-name")

    # ---------------------------------------------------------------- BepInEx
    scripts = [m["name"] for m in mods if m["enabled"] and m["kind"] in ("plugin", "framework")]
    if scripts:
        if not pm.bepinex_installed(gd):
            problems.append(_problem("error", "bepinex", t("BepInEx fehlt"),
                                     t("{x} sind Script-Mods und tun ohne BepInEx gar nichts. "
                                       "Loader-Tab → BepInEx installieren.", x=names(scripts)), scripts, "bepinex-missing"))
        elif pm.launch_option_set() is False:
            problems.append(_problem("warn", "bepinex", t("Steam-Startoption fehlt"),
                                     t("Unter Proton lädt BepInEx nur mit der Startoption {opt}. Ohne sie "
                                       "laufen {x} nicht.", opt=pm.PROTON_LAUNCH_OPTION, x=names(scripts)),
                                     scripts, "launch-option"))

    # ---------------------------------------------------------------- gleiche Dateien
    owners: dict[str, list[str]] = {}
    spelled: dict[str, str] = {}  # klein → wie im Dateinamen
    for m in mods:
        if not m["enabled"] or m["kind"] not in ("plugin", "framework"):
            continue
        for f, _ in files[m["name"]]:
            if f.lower().endswith(".dll"):
                owners.setdefault(Path(f).name.lower(), []).append(m["name"])
                spelled.setdefault(Path(f).name.lower(), Path(f).name)
    loader_dlls: dict[str, str] = {}
    for key, meta in state["loaders"].items():
        title = pm.LOADERS.get(key, {}).get("title", key)
        for f in meta.get("files", []):
            if f.lower().endswith(".dll") and "/plugins/" in f.lower():
                loader_dlls[Path(f).name.lower()] = title
    for dll, group in sorted(owners.items()):
        g = sorted(set(group))
        if len(g) > 1:
            problems.append(_problem("warn", "files", t("Gleiche DLL mehrfach"),
                                     t("„{dll}“ steckt in {x}. BepInEx lädt dieselbe Assembly nur einmal, "
                                       "welche gewinnt, ist Glückssache.", dll=spelled[dll], x=names(g)), g, "dll:" + dll))
        elif dll in loader_dlls:
            problems.append(_problem("warn", "files", t("Bringt eigene Loader-Datei mit"),
                                     t("{x} enthält „{dll}“, das schon {loader} mitbringt. Doppelt geladen "
                                       "gibt's gern Fehler.", x=names(g), dll=spelled[dll], loader=loader_dlls[dll]), g, "loader-dll:" + dll))

    claimed: dict[str, list[str]] = {}
    for m in mods:
        if m["kind"] == "framework" and m["enabled"]:
            for f in (state["mods"].get(m["name"]) or {}).get("files", []):
                claimed.setdefault(f, []).append(m["name"])
    over: dict[tuple, list[str]] = {}
    for f, group in claimed.items():
        g = tuple(sorted(set(group)))
        if len(g) > 1:
            over.setdefault(g, []).append(f)
    for g, fl in over.items():
        if all(f.lower().endswith(".dll") for f in fl):
            continue  # schon oben gemeldet
        ex = ", ".join(fl[:3]) + (" …" if len(fl) > 3 else "")
        problems.append(_problem("warn", "files", t("Mods überschreiben sich"),
                                 t("{x} legen {n} gleiche Datei(en) in den Spielordner ({ex}). Die zuletzt "
                                   "installierte gewinnt.", x=names(g), n=len(fl), ex=ex), list(g),
                                 "overwrite:" + "|".join(sorted(fl))))

    # ---------------------------------------------------------------- veraltet
    for m in mods:
        for src, label in (("nexus", "Nexus"), ("curseforge", "CurseForge")):
            latest = (m.get(src) or {}).get("latest")
            if latest:
                problems.append(_problem("info", "update", t("Update verfügbar"),
                                         t("{x}: {src} hat {v}.", x=names([m["name"]]), src=label,
                                           v=latest.get("version") or latest.get("name") or t("eine neue Datei")),
                                         [m["name"]], f"update:{src}:{latest.get('file_id') or latest.get('version') or latest.get('name')}"))

    # ---------------------------------------------------------------- BepInEx-Log
    problems += log_problems(mods, gd, log_file, shown)

    # ---------------------------------------------------------------- Fingerabdruck & Ignorieren
    sigs = {m["name"]: _mod_sig(files.get(m["name"], []), m) for m in mods}
    ignored = state.get(IGNORED) or {}
    for pr in problems:
        pr["key"] = problem_key(pr, sigs)
        pr["ignored"] = pr["key"] in ignored
    _prune_ignored(state, {m["name"] for m in mods} | set(state["mods"]))

    order = {lvl: i for i, lvl in enumerate(LEVELS)}
    problems.sort(key=lambda p: (order[p["level"]], p["title"]))
    return {"problems": problems, "sizes": sizes, "checked_at": int(time.time()),
            "ignored": sum(1 for pr in problems if pr["ignored"])}


# --------------------------------------------------------------------------- Ignorieren
# Liegt in state.json (~/.local/share/paramod) unter "ignored_problems": {Fingerabdruck: Info}.
# Der Fingerabdruck hängt an Art + Kennung des Problems + Inhalt der beteiligten Mods (Dateinamen,
# Größen, Version). Ändert sich davon irgendwas (Update, andere Datei betroffen, neue Log-Fehler),
# gibt's einen neuen Abdruck und das Problem taucht wieder auf. Absicht, nicht Vergesslichkeit.
IGNORED = "ignored_problems"


def _mod_sig(fl: list[tuple[str, int]], m: dict) -> str:
    raw = json.dumps([fl, m.get("version") or ""], ensure_ascii=False)
    return hashlib.sha1(raw.encode()).hexdigest()[:12]


def problem_key(pr: dict, sigs: dict[str, str]) -> str:
    raw = json.dumps([pr["kind"], pr.get("sid", ""), [[n, sigs.get(n, "")] for n in sorted(pr["mods"])]],
                     ensure_ascii=False)
    return hashlib.sha1(raw.encode()).hexdigest()[:16]


def ignore(pr: dict) -> None:
    """Problem dauerhaft ausblenden (bis es sich ändert)."""
    state = pm.load_state()
    state.setdefault(IGNORED, {})[pr["key"]] = {
        "kind": pr["kind"], "title": pr["title"], "mods": pr["mods"], "at": int(time.time())}
    pm.save_state(state)


def unignore(key: str) -> None:
    state = pm.load_state()
    if (state.get(IGNORED) or {}).pop(key, None) is not None:
        pm.save_state(state)


def unignore_all() -> int:
    state = pm.load_state()
    n = len(state.get(IGNORED) or {})
    if n:
        state[IGNORED] = {}
        pm.save_state(state)
    return n


def _prune_ignored(state: dict, known: set[str]) -> None:
    """Einträge wegräumen, deren Mods alle nicht mehr existieren. Sonst wächst die Liste ewig."""
    ign = state.get(IGNORED)
    if not ign:
        return
    dead = [k for k, v in ign.items() if v.get("mods") and not any(n in known for n in v["mods"])]
    if dead:
        fresh = pm.load_state()  # frisch laden, check() läuft im Hintergrund
        for k in dead:
            (fresh.get(IGNORED) or {}).pop(k, None)
        pm.save_state(fresh)


_LOG_LINE = re.compile(r"^\[(Error|Fatal)\s*:\s*([^\]]*)\]\s*(.*)$")


def log_problems(mods: list[dict], gd: Path | None, log_file: Path | None = None,
                 shown: dict | None = None) -> list[dict]:
    """Fehler/Fatal-Zeilen aus BepInEx/LogOutput.log (vom letzten Spielstart), wenn möglich einer Mod
    zugeordnet. Nur Script-Mods schreiben dahin; normale Paralives-Mods tauchen da nicht auf."""
    log = log_file or (gd / "BepInEx" / "LogOutput.log" if gd else None)
    if not log or not log.is_file():
        return []
    try:
        lines = log.read_text(errors="replace").splitlines()
        when = time.strftime("%Y-%m-%d %H:%M", time.localtime(log.stat().st_mtime))
    except OSError:
        return []
    shown = shown or {}
    keys: dict[str, str] = {}  # Suchwort → Mod-Name
    for m in mods:
        if m["kind"] in ("plugin", "framework"):
            for k in {norm_name(m["name"]), norm_name(pm.shown_name(m))}:
                if len(k) >= 4:
                    keys[k] = m["name"]
    hits: dict[str, list[str]] = {}
    for line in lines:
        mt = _LOG_LINE.match(line.strip())
        if not mt:
            continue
        msg = f"{mt.group(2).strip()}: {mt.group(3).strip()}"[:240]
        squashed = re.sub(r"[^a-z0-9]", "", line.lower())
        owner = next((n for k, n in keys.items() if k in squashed), "")
        bucket = hits.setdefault(owner, [])
        if msg not in bucket:
            bucket.append(msg)
    out = []
    for owner, msgs in hits.items():
        ex = "\n".join("• " + x for x in msgs[:4]) + ("\n…" if len(msgs) > 4 else "")
        if owner:
            title = t("Fehler im BepInEx-Log")
            detail = t("Beim letzten Spielstart ({when}) hat „{x}“ Fehler gemeldet:\n{ex}",
                       when=when, x=shown.get(owner, owner), ex=ex)
        else:
            title = t("BepInEx-Log meldet Fehler")
            detail = t("Beim letzten Spielstart ({when}), keiner Mod sicher zuzuordnen:\n{ex}", when=when, ex=ex)
        out.append(_problem("warn", "log", title, detail, [owner] if owner else [], "log:" + "\n".join(sorted(msgs))))
    return out
