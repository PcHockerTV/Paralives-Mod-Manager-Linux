"""Backups: alle Mods samt Zusatzinfos in eine Zip packen und wieder einspielen. Nur stdlib.

Aufbau der Zip:
  paramod-backup.json   Manifest: pro Mod Name, Art, an/aus, eigener Anzeigename und die Metadaten aus
                        state.json (Nexus-/CurseForge-IDs, Version, Quelle …), damit Updates nach dem
                        Einspielen weiter funktionieren. Dazu "ignored_problems": ignorierte Konflikte
                        (Fingerabdrücke, siehe paramod_check), damit sie nach dem Einspielen ignoriert bleiben.
                        Und "profiles": die Profile mit ihren Mod-Sets (siehe paramod_profiles). Beim
                        Einspielen kommen nur Profile dazu, die es hier noch nicht gibt.
  data/<Name>/…         Die Dateien der Mod. Bei Framework-Mods: data/<Name>/game/… (Spielordner) und
                        data/<Name>/mods/… (Einträge im Mods-Ordner).

Nicht drin: Workshop-Mods (gehören Steam, nur ihre Anzeigenamen kommen mit), Spielstände (Local.mod,
My*.mod) und BepInEx selbst (holt der Loader-Tab bzw. das Einspielen bei Bedarf neu).
"""
from __future__ import annotations

import json
import shutil
import tempfile
import time
import zipfile
from pathlib import Path

import paramod as pm
import paramod_log as plog
from paramod_i18n import t
from paramod_log import traced

_log = plog.get("backup")

MANIFEST = "paramod-backup.json"
FORMAT = 1


class BackupError(pm.ParamodError):
    pass


def default_name() -> str:
    return time.strftime("paramod-backup-%Y-%m-%d_%H-%M.zip")


def _framework_sources(name: str, meta: dict, enabled: bool, mods_dir: Path | None,
                       game_dir: Path | None, state: dict) -> list[tuple[Path, str]]:
    """(Datei auf Platte, Pfad in der Zip) für eine Framework-Mod."""
    out = []
    if enabled:
        gd = game_dir or pm.find_game_dir()
        shared = pm._claimed_by_others(state, name)  # BepInEx-Kern & Co. gehören nicht der Mod
        if gd:
            for f in meta.get("files", []):
                if f not in shared and (gd / f).is_file():
                    out.append((gd / f, f"game/{f}"))
        md = mods_dir or pm.find_mods_dir()
        for e in meta.get("mod_entries", []):
            if md and (md / e).exists():
                out += _tree(md / e, f"mods/{e}")
    else:
        park = pm.DISABLED_FILES_DIR / name
        if park.is_dir():
            out += _tree(park, "")
    return out


def _tree(p: Path, prefix: str) -> list[tuple[Path, str]]:
    if p.is_file():
        return [(p, prefix or p.name)]
    out = []
    for f in sorted(p.rglob("*")):
        if f.is_file() and not f.is_symlink():
            rel = f.relative_to(p).as_posix()
            out.append((f, f"{prefix}/{rel}" if prefix else rel))
    return out


@traced("Backup exportieren", "target")
def export_backup(target: str | Path, mods_dir: Path | None = None, game_dir: Path | None = None,
                  progress=None) -> dict:
    """Alle Mods (an und aus) nach target (.zip) sichern. Gibt {"mods": n, "files": n, "bytes": n} zurück."""
    target = Path(target).expanduser()
    if target.suffix.lower() != ".zip":
        target = target.with_name(target.name + ".zip")
    import paramod_profiles as prof
    profiles = prof.export_data(mods_dir, game_dir)  # vorher: aktuelles An/Aus ins aktive Profil
    state = pm.load_state()
    mods = pm.list_mods(mods_dir, game_dir)
    entries, plan = [], []
    for m in mods:
        name = m["name"]
        entry = {"name": name, "kind": m["kind"], "enabled": m["enabled"],
                 "label": state["labels"].get(name), "meta": state["mods"].get(name)}
        if m["workshop"]:
            entry.update(kind="workshop", workshop_id=m["workshop_id"], title=m["title"])
            if entry["label"]:  # sonst gibt's nichts zu sichern, Steam hat die Dateien
                entries.append(entry)
            continue
        if m["kind"] == "framework":
            files = _framework_sources(name, entry["meta"] or {}, m["enabled"], mods_dir, game_dir, state)
        else:
            p = pm.locate(m, mods_dir, game_dir)
            if p is None or not p.exists():
                continue
            entry["is_dir"] = p.is_dir()
            files = _tree(p, "")
        entry["data"] = f"data/{name}"
        entries.append(entry)
        plan += [(src, f"data/{name}/{rel}") for src, rel in files]

    total = sum(src.stat().st_size for src, _ in plan) or 1
    manifest = {"app": "paramod", "format": FORMAT, "version": pm.__version__,
                "created": time.strftime("%Y-%m-%dT%H:%M:%S"), "mods": entries,
                "ignored_problems": state.get("ignored_problems") or {}, "profiles": profiles}
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_name(target.name + ".part")
    done = 0
    with zipfile.ZipFile(part, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(MANIFEST, json.dumps(manifest, indent=2, ensure_ascii=False))
        for e in entries:  # leere Ordner-Mods: wenigstens den Ordner selbst sichern
            if e.get("is_dir") and not any(arc.startswith(e["data"] + "/") for _, arc in plan):
                zf.writestr(e["data"] + "/", "")
        for src, arc in plan:
            zf.write(src, arc)
            done += src.stat().st_size
            if progress:
                progress(done, total)
    part.replace(target)
    return {"mods": sum(1 for e in entries if e["kind"] != "workshop"), "files": len(plan),
            "bytes": done, "path": str(target)}


def read_manifest(source: str | Path) -> dict:
    """Manifest lesen, ohne etwas zu entpacken (für die Vorschau „X Mods, Y schon da“)."""
    src = Path(source).expanduser()
    try:
        with zipfile.ZipFile(src) as zf:
            man = json.loads(zf.read(MANIFEST))
    except (zipfile.BadZipFile, KeyError, json.JSONDecodeError, OSError) as e:
        raise BackupError(t("Kein paramod-Backup: {src} ({e})", src=src.name, e=e)) from e
    if man.get("app") != "paramod" or not isinstance(man.get("mods"), list):
        raise BackupError(t("Kein paramod-Backup: {src} ({e})", src=src.name, e="manifest"))
    if int(man.get("format", 0)) > FORMAT:
        raise BackupError(t("Das Backup stammt aus einer neueren paramod-Version ({v}). Erst paramod aktualisieren.",
                            v=man.get("version")))
    return man


def clashes(manifest: dict, mods_dir: Path | None = None, game_dir: Path | None = None) -> list[str]:
    """Welche Mods aus dem Backup gibt es hier schon?"""
    have = {m["name"] for m in pm.list_mods(mods_dir, game_dir)}
    return [e["name"] for e in manifest["mods"] if e["kind"] != "workshop" and e["name"] in have]


def _copy(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if src.is_dir():
        shutil.copytree(src, dst, dirs_exist_ok=True)
    else:
        shutil.copy2(src, dst)


@traced("Backup einspielen", "source", "overwrite")
def import_backup(source: str | Path, overwrite: bool = False, mods_dir: Path | None = None,
                  game_dir: Path | None = None, auto_deps: bool = True, progress=None) -> dict:
    """Backup einspielen. Vorhandene Mods bleiben, außer overwrite=True.
    Ergebnis: {"restored": [...], "skipped": [(name, grund), ...], "labels": n}."""
    src = Path(source).expanduser()
    manifest = read_manifest(src)
    restored, skipped, labels = [], [], 0
    have = {m["name"] for m in pm.list_mods(mods_dir, game_dir)}

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        with zipfile.ZipFile(src) as zf:
            pm._safe_extract(zf, tmp)  # prüft jeden Pfad, bevor irgendwas ausgepackt wird
        entries = manifest["mods"]
        needs_bepinex = any(e["kind"] in ("plugin", "framework") for e in entries)
        if needs_bepinex and auto_deps:
            gd = game_dir or pm.find_game_dir()
            if gd and not pm.bepinex_installed(gd):
                try:
                    pm.install_loader("bepinex", gd, progress)
                except Exception as e:  # noqa: BLE001 – offline? Dann eben später im Loader-Tab
                    plog.log_error(e, "BepInEx beim Backup-Einspielen", _log)
                    skipped.append(("BepInEx", t("nicht installiert ({e}), Script-Mods brauchen es", e=e)))

        for i, e in enumerate(entries):
            name, kind, enabled = e.get("name") or "", e.get("kind"), bool(e.get("enabled", True))
            if progress:
                progress(i, len(entries))
            if not name or "/" in name or "\\" in name or name in (".", ".."):
                skipped.append((name or "?", t("ungültiger Name")))
                continue
            if kind == "workshop":
                if e.get("label"):
                    pm.set_label(name, e["label"])
                    labels += 1
                continue
            if pm.is_game_data(name):
                skipped.append((name, t("Spielstand, fasse ich nicht an")))
                continue
            data = tmp / "data" / name  # nie den Pfad aus dem Manifest nehmen (könnte aus tmp hinauszeigen)
            if not data.exists():  # vor dem Überschreiben prüfen, sonst ist die alte weg und die neue fehlt
                skipped.append((name, t("Dateien fehlen im Backup")))
                continue
            if name in have:
                if not overwrite:
                    skipped.append((name, t("schon da")))
                    continue
                try:
                    pm.remove_mod(name, mods_dir, game_dir, kind=kind)
                except (pm.ParamodError, OSError) as err:
                    skipped.append((name, str(err)))
                    continue
            try:
                _restore(name, kind, enabled, e, data, mods_dir, game_dir)
            except (pm.ParamodError, OSError) as err:
                skipped.append((name, str(err)))
                continue
            state = pm.load_state()
            meta = e.get("meta")
            if isinstance(meta, dict):
                meta = dict(meta, enabled=enabled)
                state["mods"][name] = meta
            elif not enabled:  # war unverwaltet und aus: merken, wie set_enabled es auch täte
                state["mods"][name] = {"kind": kind, "source": None, "enabled": False}
            if e.get("label"):
                state["labels"][name] = e["label"]
                labels += 1
            pm.save_state(state)
            restored.append(name)
    ignored = manifest.get("ignored_problems")
    if isinstance(ignored, dict) and ignored:  # ignorierte Konflikte mitnehmen, vorhandene nicht überschreiben
        state = pm.load_state()
        mine = state.setdefault("ignored_problems", {})
        for k, v in ignored.items():
            if isinstance(k, str) and isinstance(v, dict):
                mine.setdefault(k, v)
        pm.save_state(state)
    import paramod_profiles as prof
    profiles = prof.import_data(manifest.get("profiles"))
    if progress:
        progress(1, 1)
    return {"restored": restored, "skipped": skipped, "labels": labels, "profiles": profiles}


def _restore(name: str, kind: str, enabled: bool, e: dict, data: Path,
             mods_dir: Path | None, game_dir: Path | None) -> None:
    if not data.exists():
        raise BackupError(t("Dateien fehlen im Backup"))
    if kind == "framework":
        if not enabled:
            _copy(data, pm.DISABLED_FILES_DIR / name)
            return
        if (data / "game").is_dir():
            gd = pm.ensure_game_dir(game_dir)
            _copy(data / "game", gd)
        if (data / "mods").is_dir():
            md = pm.ensure_mods_dir(mods_dir)
            for entry in (data / "mods").iterdir():
                _copy(entry, md / entry.name)
        return
    if kind == "plugin":
        if enabled:
            gd = pm.ensure_game_dir(game_dir)
            base = pm._plugins_dir(gd)
            if not base.parent.is_dir():
                raise BackupError(t("Script-Mod, aber BepInEx fehlt. Erst im Loader-Tab installieren."))
            base.mkdir(exist_ok=True)
        else:
            base = pm.DISABLED_PLUGINS_DIR
    else:
        base = pm.ensure_mods_dir(mods_dir) if enabled else pm.DISABLED_DIR
    dest = base / name
    if e.get("is_dir", True):
        dest.mkdir(parents=True, exist_ok=True)
        _copy(data, dest)
    else:
        files = [f for f in data.iterdir() if f.is_file()]
        if not files:
            raise BackupError(t("Dateien fehlen im Backup"))
        _copy(files[0], dest)
