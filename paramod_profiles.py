"""Profile: mehrere Mod-Sets, zwischen denen man umschaltet. Nur stdlib.

Idee: Es gibt nur EINEN Vorrat an installierten Mods. Ein Profil merkt sich bloß, welche davon an sind.
Umschalten = Mods, die im Zielprofil aus sind, auf den Parkplatz schieben (genau wie „Deaktivieren“) und
die, die dort an sind, zurückholen. Dadurch geht nie etwas verloren, Updates gelten für alle Profile und
der Mods-Ordner des Spiels enthält nach dem Wechsel genau das Mod-Set des Profils.

state.json:
  "profiles": {"active": "<id>",
               "list": {"main": {"name": null, "enabled": [...], "created": "..."},
                        "p-…":  {"name": "Test", "enabled": [...], "created": "..."}}}

- "main" ist das Hauptprofil. name=null heißt: übersetzter Standardname („Hauptprofil“/„Main profile“).
- "enabled" des AKTIVEN Profils ist nur ein Schnappschuss. Die Wahrheit ist, was gerade wirklich an ist;
  vor jedem Wechsel wird der Schnappschuss aufgefrischt (sync), damit Klicks im Mods-Tab mitkommen.
- Mods, die ein Profil nicht kennt (z. B. neu installiert, während ein anderes Profil aktiv war), sind
  in diesem Profil aus. So bleiben neue Mods im Test-Profil und landen nicht ungefragt im Hauptprofil.
- Workshop-Mods schaltet Steam bzw. das Spiel, nicht paramod. Die bleiben in jedem Profil, wie sie sind.
  BepInEx & Co. (Loader-Tab) gelten ebenfalls für alle Profile.
"""
from __future__ import annotations

import time
from pathlib import Path

import paramod as pm
import paramod_log as plog
from paramod_i18n import t
from paramod_log import traced

_log = plog.get("profiles")

MAIN = "main"
MAX_NAME = 60


class ProfileError(pm.ParamodError):
    pass


# --------------------------------------------------------------------------- State-Helfer

def _data(state: dict) -> dict:
    """profiles-Block aus dem State, bei Bedarf mit Hauptprofil angelegt und repariert."""
    p = state.get("profiles")
    if not isinstance(p, dict):
        p = state["profiles"] = {}
    lst = p.get("list")
    if not isinstance(lst, dict):
        lst = p["list"] = {}
    if MAIN not in lst or not isinstance(lst[MAIN], dict):
        lst[MAIN] = {"name": None, "enabled": None, "created": time.strftime("%Y-%m-%dT%H:%M:%S")}
    for meta in lst.values():
        if not isinstance(meta, dict):
            continue
        if meta.get("enabled") is not None and not isinstance(meta["enabled"], list):
            meta["enabled"] = []
    if p.get("active") not in lst:
        p["active"] = MAIN
    return p


def display_name(pid: str, meta: dict) -> str:
    return (meta or {}).get("name") or (t("Hauptprofil") if pid == MAIN else pid)


def _switchable(m: dict) -> bool:
    """Kann paramod diese Mod an-/ausschalten? Workshop nicht (Steam), Spielstände tauchen gar nicht auf."""
    return not m.get("workshop") and m.get("kind") != "workshop"


def live_enabled(mods: list[dict]) -> list[str]:
    return sorted(m["name"] for m in mods if _switchable(m) and m["enabled"])


def _clean_name(name: str | None) -> str:
    name = " ".join((name or "").split())[:MAX_NAME]
    if not name:
        raise ProfileError(t("Ein Profil braucht einen Namen. Auch wenn's nur „Test“ ist."))
    return name


def _check_unique(p: dict, name: str, skip: str | None = None) -> None:
    for pid, meta in p["list"].items():
        if pid != skip and display_name(pid, meta).casefold() == name.casefold():
            raise ProfileError(t("Ein Profil „{name}“ gibt's schon.", name=name))


def _new_id(p: dict) -> str:
    base = "p-" + time.strftime("%Y%m%d%H%M%S")
    pid, n = base, 1
    while pid in p["list"]:
        n += 1
        pid = f"{base}-{n}"
    return pid


def _get(p: dict, pid: str) -> dict:
    meta = p["list"].get(pid)
    if not isinstance(meta, dict):
        raise ProfileError(t("Profil „{name}“ kenne ich nicht.", name=pid))
    return meta


# --------------------------------------------------------------------------- Lesen

def sync(mods_dir: Path | None = None, game_dir: Path | None = None, mods: list[dict] | None = None) -> dict:
    """Was gerade wirklich an ist, ins aktive Profil schreiben. Gibt den State zurück."""
    mods = pm.list_mods(mods_dir, game_dir) if mods is None else mods
    state = pm.load_state()
    p = _data(state)
    _get(p, p["active"])["enabled"] = live_enabled(mods)
    pm.save_state(state)
    return state


def active_id() -> str:
    state = pm.load_state()
    return _data(state)["active"]


def list_profiles(mods_dir: Path | None = None, game_dir: Path | None = None,
                  mods: list[dict] | None = None) -> list[dict]:
    """Alle Profile: id, name, active, count (an), main. Hauptprofil zuerst, Rest nach Name.
    Zählt nur Mods, die es noch gibt."""
    mods = pm.list_mods(mods_dir, game_dir) if mods is None else mods
    state = pm.load_state()
    p = _data(state)
    have = {m["name"] for m in mods if _switchable(m)}
    live = set(live_enabled(mods))
    out = []
    for pid, meta in p["list"].items():
        if not isinstance(meta, dict):
            continue
        active = pid == p["active"]
        en = live if active or meta.get("enabled") is None else set(meta["enabled"]) & have
        out.append({"id": pid, "name": display_name(pid, meta), "active": active, "main": pid == MAIN,
                    "count": len(en), "total": len(have), "created": meta.get("created")})
    out.sort(key=lambda x: (not x["main"], x["name"].casefold()))
    return out


def preview_switch(pid: str, mods_dir: Path | None = None, game_dir: Path | None = None) -> dict:
    """Was ein Wechsel täte: {"enable": [...], "disable": [...]} (Mod-Dicts aus list_mods)."""
    mods = pm.list_mods(mods_dir, game_dir)
    state = pm.load_state()
    p = _data(state)
    target = _get(p, pid)
    want = set(live_enabled(mods) if target.get("enabled") is None else target["enabled"])
    plan = {"enable": [], "disable": []}
    for m in mods:
        if not _switchable(m):
            continue
        should = m["name"] in want
        if should != m["enabled"]:
            plan["enable" if should else "disable"].append(m)
    return plan


# --------------------------------------------------------------------------- Ändern

@traced("Profil anlegen", "name", "copy_from")
def create(name: str, copy_from: str | None = None, mods_dir: Path | None = None,
           game_dir: Path | None = None) -> str:
    """Neues Profil. copy_from=None: leer (alle Mods aus), sonst Mod-Set dieses Profils übernehmen.
    Wechselt NICHT. Gibt die ID zurück."""
    name = _clean_name(name)
    state = sync(mods_dir, game_dir) if copy_from else pm.load_state()
    p = _data(state)
    _check_unique(p, name)
    enabled: list[str] = []
    if copy_from:
        src = _get(p, copy_from)
        enabled = list(src.get("enabled") or [])
    pid = _new_id(p)
    p["list"][pid] = {"name": name, "enabled": enabled, "created": time.strftime("%Y-%m-%dT%H:%M:%S")}
    pm.save_state(state)
    return pid


@traced("Profil duplizieren", "pid", "name")
def duplicate(pid: str, name: str | None = None, mods_dir: Path | None = None,
              game_dir: Path | None = None) -> str:
    state = pm.load_state()
    p = _data(state)
    base = display_name(pid, _get(p, pid))
    if not name:
        name = t("{name} (Kopie)", name=base)
        n = 2
        taken = {display_name(i, m).casefold() for i, m in p["list"].items()}
        while name.casefold() in taken:
            name = t("{name} (Kopie {n})", name=base, n=n)
            n += 1
    return create(name, copy_from=pid, mods_dir=mods_dir, game_dir=game_dir)


@traced("Profil umbenennen", "pid", "name")
def rename(pid: str, name: str) -> str:
    name = _clean_name(name)
    state = pm.load_state()
    p = _data(state)
    meta = _get(p, pid)
    _check_unique(p, name, skip=pid)
    # Hauptprofil wieder auf den Standardnamen = übersetzbar lassen
    meta["name"] = None if pid == MAIN and name in (t("Hauptprofil"), "Hauptprofil", "Main profile") else name
    pm.save_state(state)
    return name


@traced("Profil löschen", "pid")
def delete(pid: str, mods_dir: Path | None = None, game_dir: Path | None = None, progress=None) -> dict | None:
    """Profil löschen. Die Mods selbst bleiben (gehören allen Profilen). Hauptprofil geht nicht.
    Ist es gerade aktiv, wird vorher zum Hauptprofil gewechselt; dann kommt dessen Ergebnis zurück."""
    if pid == MAIN:
        raise ProfileError(t("Das Hauptprofil bleibt. Irgendwo muss man ja nach Hause kommen."))
    state = pm.load_state()
    p = _data(state)
    _get(p, pid)
    result = None
    if p["active"] == pid:
        result = switch(MAIN, mods_dir, game_dir, progress)
        state = pm.load_state()
        p = _data(state)
    p["list"].pop(pid, None)
    pm.save_state(state)
    return result


@traced("Profil wechseln", "pid")
def switch(pid: str, mods_dir: Path | None = None, game_dir: Path | None = None, progress=None) -> dict:
    """Zu Profil pid wechseln. Ergebnis: {"enabled": n, "disabled": n, "errors": [(name, fehler)]}.
    Erst wird alles ausgeschaltet, was weg soll, dann eingeschaltet, was rein soll. Fehler halten den
    Wechsel nicht auf; die betroffenen Mods bleiben, wie sie waren (nichts wird gelöscht)."""
    from paramod_reset import game_running  # erst hier: paramod_reset zieht sonst beim Import mit
    if game_running():
        raise ProfileError(t("Paralives läuft noch. Erst das Spiel beenden, dann das Profil wechseln."))
    state = pm.load_state()
    p = _data(state)
    _get(p, pid)
    mods = pm.list_mods(mods_dir, game_dir)
    state = sync(mods_dir, game_dir, mods)
    p = _data(state)
    if p["active"] == pid:
        return {"enabled": 0, "disabled": 0, "errors": [], "same": True}
    plan = preview_switch(pid, mods_dir, game_dir)
    steps = [(m, False) for m in plan["disable"]] + [(m, True) for m in plan["enable"]]
    errors: list[tuple[str, str]] = []
    done = {True: 0, False: 0}
    for i, (m, on) in enumerate(steps):
        if progress:
            progress(i, len(steps))
        try:
            pm.set_enabled(m["name"], on, mods_dir, game_dir, kind=m["kind"])
            done[on] += 1
        except (pm.ParamodError, OSError) as e:
            errors.append((pm.shown_name(m), str(e)))
    state = pm.load_state()
    p = _data(state)
    target = _get(p, pid)
    if target.get("enabled") is None:
        target["enabled"] = live_enabled(pm.list_mods(mods_dir, game_dir))
    p["active"] = pid
    pm.save_state(state)
    if progress:
        progress(1, 1)
    return {"enabled": done[True], "disabled": done[False], "errors": errors}


# --------------------------------------------------------------------------- Für Backups

def export_data(mods_dir: Path | None = None, game_dir: Path | None = None) -> list[dict]:
    """Profile fürs Backup-Manifest (frisch synchronisiert)."""
    state = sync(mods_dir, game_dir)
    p = _data(state)
    return [{"id": pid, "name": meta.get("name"), "enabled": list(meta.get("enabled") or []),
             "active": pid == p["active"]}
            for pid, meta in p["list"].items() if isinstance(meta, dict)]


def import_data(entries: list) -> int:
    """Profile aus einem Backup übernehmen, die es hier noch nicht gibt (nach Name). Hauptprofil und
    aktives Profil bleiben, wie sie sind. Gibt die Zahl neuer Profile zurück."""
    if not isinstance(entries, list):
        return 0
    state = pm.load_state()
    p = _data(state)
    added = 0
    for e in entries:
        if not isinstance(e, dict) or e.get("id") == MAIN or not isinstance(e.get("name"), str):
            continue
        try:
            name = _clean_name(e["name"])
            _check_unique(p, name)
        except ProfileError:
            continue
        en = [n for n in e.get("enabled") or [] if isinstance(n, str)]
        p["list"][_new_id(p)] = {"name": name, "enabled": en, "created": time.strftime("%Y-%m-%dT%H:%M:%S")}
        added += 1
    if added:
        pm.save_state(state)
    return added
