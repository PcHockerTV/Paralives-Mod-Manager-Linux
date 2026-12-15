"""Übersetzungen für die Oberfläche (Deutsch / Englisch). Nur stdlib.

Der deutsche Text im Code ist der Schlüssel: `t("Installiert: {name}", name=x)`. Auf Deutsch kommt er
so zurück, auf Englisch die passende Zeile aus `EN`. Fehlt eine Übersetzung, bleibt es Deutsch, was
besser ist als ein leerer Knopf.

Sprache: Einstellung `language` in state.json ("auto", "de", "en"). "auto" (Standard) nimmt die
Systemsprache: alles mit de* ist Deutsch, der Rest der Welt bekommt Englisch.
"""
from __future__ import annotations

import os

LANGUAGES = {"auto": "Automatisch (System)", "de": "Deutsch", "en": "English"}

_lang: str | None = None


def system_lang() -> str:
    for var in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        val = os.environ.get(var, "").split(":")[0].strip()
        if val and val not in ("C", "POSIX") and not val.startswith("C."):
            return "de" if val.lower().startswith("de") else "en"
    return "en"


def resolve(setting: str | None) -> str:
    return setting if setting in ("de", "en") else system_lang()


def set_lang(setting: str | None) -> str:
    global _lang
    _lang = resolve(setting)
    return _lang


def lang() -> str:
    if _lang is None:
        try:
            import paramod as pm
            return set_lang(pm.load_state()["settings"].get("language"))
        except Exception:  # noqa: BLE001  (kaputte state.json soll die Sprache nicht killen)
            return set_lang(None)
    return _lang


def t(text: str, **kw) -> str:
    out = EN.get(text, text) if lang() == "en" else text
    return out.format(**kw) if kw else out


# Deutsch → Englisch. Der Ton bleibt gleich genervt, nur eben auf Englisch.
EN: dict[str, str] = {
    # Mod-Prüfung vor dem Installieren (v0.13.0)
    "paramod prüft nur grob: Pfade, Dateitypen und ob sich Programme als etwas anderes ausgeben. Das ist kein Virenscanner. Wenn nichts gemeldet wird, heißt das nicht, dass die Mod sicher ist. Und eine Warnung heißt nicht, dass sie schädlich ist.":
        "paramod only checks roughly: paths, file types and whether programs pretend to be something else. This is not a virus scanner. If nothing is reported, that does not mean the mod is safe. And a warning does not mean it is harmful.",
    "Kaputter Dateiname (Nullbyte): {path}": "Broken file name (null byte): {path}",
    "Absoluter Pfad, würde irgendwo auf der Platte landen: {path}":
        "Absolute path, would end up somewhere on your disk: {path}",
    "Pfad zeigt aus dem Ordner heraus (../): {path}": "Path points out of the folder (../): {path}",
    "… und {n} weitere.": "… and {n} more.",
    "Zu viele Dateien im Archiv ({n}, Grenze {max}). Riecht nach Zip-Bombe.":
        "Too many files in the archive ({n}, limit {max}). Smells like a zip bomb.",
    "Entpackt wären das {size}, Grenze ist {max}. Riecht nach Zip-Bombe.":
        "Unpacked that would be {size}, the limit is {max}. Smells like a zip bomb.",
    "Zum Entpacken braucht's {size}, frei sind nur {free}.": "Unpacking needs {size}, only {free} is free.",
    "Symlink im Archiv, könnte auf Dateien außerhalb zeigen: {path}":
        "Symlink in the archive, could point to files outside: {path}",
    "{path} bläht sich beim Entpacken über {ratio}-fach auf ({size}). Riecht nach Zip-Bombe.":
        "{path} inflates more than {ratio}-fold when unpacked ({size}). Smells like a zip bomb.",
    "Programm oder Skript ({ext}): {path}": "Program or script ({ext}): {path}",
    "{path} ist ein Linux-Programm (ELF). In einer Paralives-Mod sehr seltsam.":
        "{path} is a Linux program (ELF). Very odd in a Paralives mod.",
    "{path} ist eine native Windows-DLL, kein .NET-Plugin. Für Paralives-Mods ungewöhnlich.":
        "{path} is a native Windows DLL, not a .NET plugin. Unusual for Paralives mods.",
    "{path}: DLL ohne erkennbaren BepInEx-Bezug. paramod würde sie trotzdem nach BepInEx/plugins legen.":
        "{path}: DLL with no recognizable BepInEx reference. paramod would still put it into BepInEx/plugins.",
    "Sonderdatei (Gerät, FIFO o. ä.): {path}": "Special file (device, FIFO or similar): {path}",
    "Symlink im Ordner, könnte auf Dateien außerhalb zeigen: {path}":
        "Symlink in the folder, could point to files outside: {path}",
    "{path} heißt wie eine harmlose Datei, ist aber ein Windows-Programm.":
        "{path} is named like a harmless file, but is a Windows program.",
    "{path} ist ein ausführbares Skript (#!), auch wenn die Endung anders aussieht.":
        "{path} is an executable script (#!), even though the extension says otherwise.",
    "Achtung: „{name}“ enthält Dateien, die in einer Paralives-Mod ungewöhnlich sind:":
        "Heads up: “{name}” contains files that are unusual in a Paralives mod:",
    "Nicht installiert. Wenn du der Quelle vertraust: paramod install --allow-suspicious \"{path}\"":
        "Not installed. If you trust the source: paramod install --allow-suspicious \"{path}\"",
    "„{name}“ nicht installiert, du hast nach der Warnung abgebrochen.":
        "“{name}” not installed, you cancelled after the warning.",
    "Trotz Warnungen der Prüfung installieren (Programme, Skripte …). Kaputte Archive (../, Symlinks, Zip-Bomben) bleiben gesperrt.":
        "Install despite check warnings (programs, scripts …). Broken archives (../, symlinks, zip bombs) stay blocked.",
    "Mod-Archiv/Ordner grob prüfen, ohne zu installieren (kein Virenscanner)":
        "Roughly check a mod archive/folder without installing it (not a virus scanner)",
    "Nicht installiert. Das Archiv ist kaputt gebaut oder will außerhalb seines Ordners schreiben:":
        "Not installed. The archive is malformed or wants to write outside its folder:",
    "{src} existiert nicht.": "{src} doesn't exist.",
    "{name}: GESPERRT, würde nicht installiert:": "{name}: BLOCKED, would not be installed:",
    "{name}: {n} Warnung(en), Installation nur nach Rückfrage:":
        "{name}: {n} warning(s), would only install after asking:",
    "{name}: nichts gemeldet. Das heißt nicht, dass die Datei sicher ist.":
        "{name}: nothing reported. That does not mean the file is safe.",
    "Trotzdem installieren? [j/N] ": "Install anyway? [y/N] ",
    "„{name}“ enthält Dateien, die in einer Paralives-Mod ungewöhnlich sind:":
        "“{name}” contains files that are unusual in a Paralives mod:",
    "Auffällige Dateien": "Unusual files",
    "Trotzdem installieren": "Install anyway",
    "Nicht installieren": "Don't install",
    "Nur installieren, wenn du der Quelle wirklich vertraust.": "Only install if you really trust the source.",
    "Trotzdem installieren?": "Install anyway?",
    # Logging & Fehlersuche (v0.12.0)
    "\nDas war ein Bug, kein Feature. Details stehen im Log: {path}\nFür einen Bug-Report: paramod log --report":
        "\nThat was a bug, not a feature. Details are in the log: {path}\nFor a bug report: paramod log --report",
    "\nFür einen Bug-Report: paramod log --report (Keys und Home-Pfad sind geschwärzt).":
        "\nFor a bug report: paramod log --report (keys and home path are redacted).",
    "Bericht für Bug-Reports ausgeben (System, Version, Log-Ende, Keys geschwärzt)":
        "Print a bug report (system, version, end of log, keys redacted)",
    "Das sieht nach einem Bug aus. Details im Log: {path}\nFür einen Bug-Report: paramod log --report":
        "Looks like a bug. Details in the log: {path}\nFor a bug report: paramod log --report",
    "Das sieht nach einem Bug in paramod aus, nicht nach deinem Fehler. Details stehen im Log:\n{path}":
        "Looks like a bug in paramod, not your fault. Details are in the log:\n{path}",
    "Fehler melden": "Report bug",
    "Fehlerbericht ist in der Zwischenablage, GitHub öffnet sich. Einfügen, kurz beschreiben, fertig.":
        "Bug report copied, GitHub is opening. Paste it, describe what happened, done.",
    "Fehlerbericht ist in der Zwischenablage. Keys sind geschwärzt, kurz drüberschauen schadet trotzdem nicht.":
        "Bug report copied. Keys are redacted, a quick look before posting still doesn't hurt.",
    "Fehlerbericht kopieren": "Copy bug report",
    "Fehlersuche": "Troubleshooting",
    "Log-Ordner öffnen": "Open log folder",
    "Logdatei anzeigen, öffnen oder als Bug-Report ausgeben": "Show or open the log file, or print a bug report",
    "Logdatei im Standard-Editor öffnen": "Open the log file in the default editor",
    "Logdatei:     {path}": "Log file:     {path}",
    "Logdatei: {path}": "Log file: {path}",
    "Noch kein Log da ({path}). Glückwunsch, offenbar ist noch nichts passiert.":
        "No log yet ({path}). Congratulations, apparently nothing has happened.",
    "Noch kein Log da. Offenbar ist noch nichts passiert.": "No log yet. Apparently nothing has happened.",
    "nur den Pfad der Logdatei ausgeben": "only print the path of the log file",
    "so viele Zeilen vom Ende zeigen": "show this many lines from the end",
    "paramod schreibt mit, was es tut und was schiefgeht: {path} (rotiert bei 1 MB). API-Keys, Link-Schlüssel und dein Home-Pfad werden geschwärzt. Für einen Bug-Report „Fehlerbericht kopieren“ und ins GitHub-Issue einfügen. Kurz drüberschauen schadet nie.":
        "paramod writes down what it does and what goes wrong: {path} (rotates at 1 MB). API keys, link keys "
        "and your home path are redacted. For a bug report, hit “Copy bug report” and paste it into a GitHub "
        "issue. A quick look before posting never hurts.",
    # Profile (v0.11.0)
    "Hauptprofil": "Main profile",
    "Profil": "Profile",
    "Profile verwalten": "Manage profiles",
    "Profil wechseln": "Switch profile",
    "Profil löschen": "Delete profile",
    "Profil umbenennen": "Rename profile",
    "Neues Profil": "New profile",
    "Neues Profil …": "New profile …",
    "Anlegen": "Create",
    "„{name}“ duplizieren": "Duplicate “{name}”",
    "„{name}“ umbenennen …": "Rename “{name}” …",
    "„{name}“ löschen …": "Delete “{name}” …",
    "{name} (Kopie)": "{name} (copy)",
    "{name} (Kopie {n})": "{name} (copy {n})",
    "Mod-Set wechseln. Workshop-Mods und BepInEx gelten für alle Profile.":
        "Switch mod set. Workshop mods and BepInEx apply to all profiles.",
    "Workshop-Mods und BepInEx gelten für alle Profile.": "Workshop mods and BepInEx apply to all profiles.",
    "Ein Profil merkt sich, welche Mods an sind. Installiert ist jede Mod nur einmal, Updates gelten für alle Profile.":
        "A profile remembers which mods are on. Each mod is installed only once, updates apply to all profiles.",
    "Name, z. B. „Test“ oder „Nur Möbel“": "Name, e.g. “Test” or “Furniture only”",
    "Leer starten (alle Mods aus), gut zum Testen neuer Mods": "Start empty (all mods off), good for testing new mods",
    "Mods von „{name}“ übernehmen": "Take over the mods of “{name}”",
    "Gleich zu diesem Profil wechseln": "Switch to this profile right away",
    "Neuer Name für „{name}“:": "New name for “{name}”:",
    "Ein Profil braucht einen Namen. Auch wenn's nur „Test“ ist.": "A profile needs a name. Even if it's just “Test”.",
    "Ein Profil „{name}“ gibt's schon.": "A profile “{name}” already exists.",
    "Profil „{name}“ kenne ich nicht.": "Never heard of a profile “{name}”.",
    "Das Hauptprofil bleibt. Irgendwo muss man ja nach Hause kommen.":
        "The main profile stays. You need somewhere to come home to.",
    "Paralives läuft noch. Erst das Spiel beenden, dann das Profil wechseln.":
        "Paralives is still running. Quit the game first, then switch profiles.",
    "Wechsle zu „{name}“ …": "Switching to “{name}” …",
    "Profil „{name}“ aktiv.": "Profile “{name}” active.",
    "Profil „{name}“ angelegt.": "Profile “{name}” created.",
    "Profil „{name}“ gelöscht.": "Profile “{name}” deleted.",
    "Lösche Profil „{name}“ …": "Deleting profile “{name}” …",
    "{on} Mod(s) aktiviert, {off} deaktiviert.": "{on} mod(s) enabled, {off} disabled.",
    "Diese Mods ließen sich nicht umschalten und sind geblieben, wie sie waren:":
        "These mods couldn't be switched and stayed as they were:",
    "Profil „{name}“ löschen? Die Mods selbst bleiben installiert, nur diese Zusammenstellung ist weg.":
        "Delete profile “{name}”? The mods themselves stay installed, only this selection is gone.",
    "Es ist gerade aktiv, also wechsle ich vorher zum Hauptprofil.":
        "It's active right now, so I'll switch to the main profile first.",
    "Gilt für alle Profile. Nur aus diesem Profil raus = Deaktivieren.":
        "Applies to all profiles. To drop it from this profile only, disable it instead.",
    "Profile nicht lesbar: {e}": "Couldn't read profiles: {e}",
    "{n} von {total} Mods an": "{n} of {total} mods on",
    "({n} von {total} Mods an)": "({n} of {total} mods on)",
    "{n} Profil(e) dazu.": "{n} profile(s) added.",
    "Profile: mehrere Mod-Sets anlegen und umschalten": "Profiles: create several mod sets and switch between them",
    "Profile anzeigen": "List profiles",
    "Neues Profil (leer, alle Mods aus)": "New profile (empty, all mods off)",
    "Mod-Set des aktiven Profils übernehmen": "copy the mod set of the active profile",
    "gleich zum neuen Profil wechseln": "switch to the new profile right away",
    "Zu einem Profil wechseln": "Switch to a profile",
    "Profil kopieren": "Copy a profile",
    "Profil löschen (Mods bleiben)": "Delete a profile (mods stay)",
    "Aktiv: {name}": "Active: {name}",
    "Ist schon aktiv.": "Already active.",
    "Profil gelöscht. Die Mods sind noch da.": "Profile deleted. The mods are still there.",
    # Drag & Drop, Mod-Details im Stöbern (v0.9.0)
    "Loslassen zum Installieren\nZips, .paralives-Dateien und Mod-Ordner":
        "Drop to install\nZips, .paralives files and mod folders",
    "Kann ich nicht installieren: {names}. Nur Zips, .paralives, .dll und Ordner. Rar und 7z bitte vorher auspacken.":
        "Can't install: {names}. Only zips, .paralives, .dll and folders. Unpack rar and 7z first, please.",
    "Nicht installierbar": "Not installable",
    "Beschreibung und Dateien": "Description and files",
    "Mod anklicken für Details. Doppelklick zeigt Beschreibung und Dateien.":
        "Click a mod for details. Double-click shows description and files.",
    "← Zurück": "← Back",
    "Dateien": "Files",
    "Diese Datei installieren": "Install this file",
    "Lade Beschreibung …": "Loading description …",
    "Frage {src} nach den Dateien …": "Asking {src} for the files …",
    "Beschreibung ließ sich nicht laden: {e}": "Couldn't load the description: {e}",
    "Keine Dateiliste. Über „Seite öffnen“ geht's trotzdem.": "No file list. “Open page” still works.",
    "Keine Dateien gefunden. Seltsam, aber nicht mein Fehler.": "No files found. Weird, but not my fault.",
    "Keine Beschreibung. Der Autor lässt die Mod für sich sprechen.":
        "No description. The author lets the mod speak for itself.",
    "Nexus kennt die Mod {id} nicht (mehr).": "Nexus doesn't know mod {id} (anymore).",
    "Video ansehen": "Watch video",
    "Der Autor erlaubt Downloads nur über CurseForge selbst. Zip dort laden, dann aufs Fenster ziehen.":
        "The author only allows downloads through CurseForge itself. Get the zip there, then drag it onto the window.",
    "Öffnet genau diese Datei auf Nexus. Dort „Mod Manager Download“ klicken, paramod übernimmt den Rest.":
        "Opens exactly this file on Nexus. Click “Mod Manager Download” there, paramod handles the rest.",
    "„{name}“: im Browser „Mod Manager Download“ klicken, paramod übernimmt.":
        "“{name}”: click “Mod Manager Download” in the browser, paramod takes over.",
    "Hauptdatei": "Main file",
    "Update": "Update",
    "Optional": "Optional",
    "Sonstiges": "Miscellaneous",
    "Alte Version": "Old version",
    "Archiviert": "Archived",
    "Release": "Release",
    "Beta": "Beta",
    "Alpha": "Alpha",
    # Alles zurücksetzen (v0.8.0)
    "Alles zurücksetzen": "Reset everything",
    "Alles zurücksetzen …": "Reset everything …",
    "Wenn gar nichts mehr geht: alle Mods, Script-Mods, Loader (BepInEx, Configuration Manager) und Caches löschen und bei null anfangen. Spielstände bleiben. Du siehst vorher genau, was weg wäre.":
        "When nothing works anymore: delete all mods, script mods, loaders (BepInEx, Configuration Manager) "
        "and caches and start from zero. Saves stay. You'll see exactly what would go before anything does.",
    "Löscht Mods, Script-Mods, Loader und Caches, damit du bei null anfangen kannst. Das ist endgültig, es gibt keinen Papierkorb.":
        "Deletes mods, script mods, loaders and caches so you can start from zero. This is final, there is no "
        "recycle bin.",
    "Alle Mods (auch deaktivierte)": "All mods (disabled ones too)",
    "Alle Script-Mods, Plugins und Loader (BepInEx, Configuration Manager)":
        "All script mods, plugins and loaders (BepInEx, Configuration Manager)",
    "Caches des Spiels und von paramod, falls vorhanden": "Game and paramod caches, if there are any",
    "Bleibt garantiert: Spielstände und Optionen (MySavedGames, Local, MyOptions, MyPremade…), Workshop-Abos (gehören Steam), das Spiel selbst, deine API-Keys und paramod-Einstellungen.":
        "Guaranteed to stay: saves and options (MySavedGames, Local, MyOptions, MyPremade…), Workshop "
        "subscriptions (Steam's business), the game itself, your API keys and paramod settings.",
    "Vorher ein Backup aller Mods speichern (empfohlen)": "Save a backup of all mods first (recommended)",
    "LÖSCHEN": "DELETE",
    "Zum Bestätigen {word} eintippen:": "Type {word} to confirm:",
    "Endgültig löschen": "Delete for good",
    "Script-Mods & Loader": "Script mods & loaders",
    "Caches": "Caches",
    "{n} Einträge, zusammen {size}": "{n} entries, {size} in total",
    "Nichts gefunden. Hier ist schon alles sauber.": "Nothing found. Already squeaky clean.",
    "Erst fertig werden lassen, dann zurücksetzen.": "Let it finish first, then reset.",
    "Paralives läuft noch. Erst das Spiel beenden, dann zurücksetzen.":
        "Paralives is still running. Quit the game first, then reset.",
    "Zurücksetzen abgebrochen. Alles noch da.": "Reset cancelled. Everything's still there.",
    "Ohne Backup-Ziel kein Zurücksetzen. Abgebrochen, alles noch da.":
        "No backup target, no reset. Cancelled, everything's still there.",
    "Setze alles zurück …": "Resetting everything …",
    "Zurückgesetzt: {n} Einträge gelöscht, {size} frei.": "Reset done: {n} entries deleted, {size} freed.",
    "Backup: {path}": "Backup: {path}",
    "Nicht alles ließ sich löschen:": "Not everything could be deleted:",
    "Mod": "Mod",
    "deaktivierte Mod": "disabled mod",
    "deaktiviertes Plugin": "disabled plugin",
    "geparkte Dateien einer Framework-Mod": "parked files of a framework mod",
    "BepInEx-Ordner (Loader, Plugins, Configs, Logs)": "BepInEx folder (loader, plugins, configs, logs)",
    "BepInEx-Startdatei": "BepInEx startup file",
    "Datei eines Loaders/einer Framework-Mod": "file of a loader/framework mod",
    "Teil einer Framework-Mod": "part of a framework mod",
    "Unity-Cache des Spiels": "the game's Unity cache",
    "Spiel-Cache": "game cache",
    "Steam-Shader-Cache (baut Steam neu)": "Steam shader cache (Steam rebuilds it)",
    "paramod-Downloads": "paramod downloads",
    "paramod-Vorschaubilder": "paramod preview images",
    "liegt außerhalb der erlaubten Ordner, übersprungen": "outside the allowed folders, skipped",
    "Zip, .paralives oder .dll von der Platte installieren (Strg+O)":
        "Install a zip, .paralives or .dll from disk (Ctrl+O)",
    "Alles löschen (Mods, Script-Mods, Loader, Caches), Spielstände bleiben":
        "Delete everything (mods, script mods, loaders, caches), saves stay",
    "nur diese Gruppen (Standard: alle)": "only these groups (default: all)",
    "wirklich löschen (ohne: nur anzeigen)": "actually delete (without: just show)",
    "vorher alle Mods in diese Zip sichern": "back up all mods into this zip first",
    "Nur angezeigt. Mit --yes wird wirklich gelöscht. Spielstände bleiben immer.":
        "Only listed. Add --yes to actually delete. Saves always stay.",
    "  nicht gelöscht: {p} ({e})": "  not deleted: {p} ({e})",
    # Kopf, Tabs, allgemein
    "Mods": "Mods",
    "Stöbern": "Browse",
    "Downloads": "Downloads",
    "Einstellungen": "Settings",
    "＋  Mod installieren": "＋  Install mod",
    "Bereit. Leider.": "Ready. Unfortunately.",
    "Fertig.": "Done.",
    "Fehler: {e}": "Error: {e}",
    "Hat nicht geklappt": "That didn't work",
    "Hat nicht geklappt:": "That didn't work:",
    "Nicht gefunden": "Not found",
    "ja": "yes",
    "nein": "no",
    "an": "on",
    "aus": "off",
    "neu": "new",
    "lokal": "local",
    "Datei": "File",
    "Workshop-Item": "Workshop item",
    "von {who}": "by {who}",
    "Automatisch (System)": "Automatic (system)",

    # Mods-Tab
    "Noch keine Mods. Oben in der Leiste auf „＋ Mod installieren“.\nZip, Ordner, .paralives oder .dll gehen. Oder einfach aufs Fenster ziehen.":
        "No mods yet. Hit “＋ Install mod” in the bar above.\nZip, folder, .paralives or .dll all work. Or just drag them onto the window.",
    "An / Aus": "On / Off",
    "An / Aus …": "On / Off …",
    "Entfernen": "Remove",
    "Entfernen …": "Remove …",
    "Seite öffnen": "Open page",
    "Ordner": "Folder",
    "Ordner öffnen": "Open folder",
    "Update holen": "Get update",
    "Updates prüfen": "Check for updates",
    "Abo kündigen…": "Unsubscribe…",
    "Abo kündigen …": "Unsubscribe …",
    "Workshop-Seite öffnen": "Open Workshop page",
    "CurseForge-Seite öffnen": "Open CurseForge page",
    "Nexus-Seite öffnen": "Open Nexus page",
    "Nexus-Verknüpfung ändern …": "Change Nexus link …",
    "Mit Nexus verknüpfen …": "Link with Nexus …",
    "Vorschaubild neu suchen": "Look for preview image again",
    "Nexus · aktuell": "Nexus · up to date",
    "CurseForge · aktuell": "CurseForge · up to date",
    "Konnte Mods nicht lesen: {e}": "Couldn't read mods: {e}",
    "{n} Mods markiert": "{n} mods selected",
    "Nichts ausgewählt": "Nothing selected",
    "Mod anklicken für Details und Vorschaubild.": "Click a mod for details and a preview image.",
    "Steam Workshop, ID {id}. Steam hält sie aktuell.": "Steam Workshop, ID {id}. Steam keeps it up to date.",
    "Update verfügbar: {v}": "Update available: {v}",
    "? (Updates prüfen holt den Autor nach)": "? (checking for updates fetches the author)",
    "Lokal installiert, keine Quelle verknüpft.": "Installed locally, no source linked.",
    "Suche Vorschaubild …": "Looking for a preview image …",
    "Kein Vorschaubild gefunden. Leg ein preview.png in den Mod-Ordner oder verknüpfe die Mod mit Nexus.":
        "No preview image found. Put a preview.png into the mod folder or link the mod with Nexus.",
    "Kein Vorschaubild gefunden. Leg ein preview.png in den Mod-Ordner.":
        "No preview image found. Put a preview.png into the mod folder.",
    "(Für Nexus-Bilder braucht es den API-Key.)": "(Nexus images need the API key.)",
    "Mod auswählen": "Choose mod",
    "Mods (*.zip *.paralives *.dll);;Alle Dateien (*)": "Mods (*.zip *.paralives *.dll);;All files (*)",
    "Installiert: {name}": "Installed: {name}",
    "Aktualisiert: {name}": "Updated: {name}",
    "{name} (bei Nexus erkannt: {hit})": "{name} (recognized on Nexus: {hit})",
    "Schon da": "Already there",
    "Überschreiben?": "Overwrite?",
    "Workshop-Mods an/aus": "Workshop mods on/off",
    "Workshop-Mods schaltest du im Spiel um: Hauptmenü → Mods → Schalter neben der Mod.\n\n"
    "paramod kann das (noch) nicht selbst: Wo das Spiel speichert, welche Mods aus sind, ist nicht "
    "dokumentiert, und Ordner verschieben bringt nichts, weil Steam abonnierte Mods einfach wieder "
    "herunterlädt.":
        "You toggle Workshop mods in the game: main menu → Mods → switch next to the mod.\n\n"
        "paramod can't do that (yet): where the game stores which mods are off isn't documented, and "
        "moving folders is pointless because Steam just downloads subscribed mods again.",
    "Nicht-Workshop-Mods in der Auswahl schalte ich trotzdem um.":
        "I'll still toggle the non-Workshop mods in your selection.",
    "{n} Mod(s) umgeschaltet.": "{n} mod(s) toggled.",
    "Wirklich löschen?": "Really delete?",
    "Diese Mods werden gelöscht, nicht nur deaktiviert:": "These mods will be deleted, not just disabled:",
    "{n} Mod(s) entfernt. Weg ist weg.": "{n} mod(s) removed. Gone is gone.",
    "Workshop-Abo kündigen": "Unsubscribe from Workshop item",
    "Löschen geht bei Workshop-Mods nur über das Abo: Ich öffne die Workshop-Seite im Steam-Client, dort "
    "auf „Abonniert“ klicken. Steam löscht die Dateien dann selbst.\n(Oder im Spiel: Hauptmenü → Mods → "
    "Mülleimer.)":
        "Workshop mods can only be deleted by unsubscribing: I'll open the Workshop page in the Steam client, "
        "click “Subscribed” there. Steam then deletes the files itself.\n(Or in the game: main menu → Mods → "
        "trash can.)",
    "Steam öffnet die Workshop-Seite(n). Kündigen musst du dort selbst klicken.":
        "Steam is opening the Workshop page(s). You'll have to click unsubscribe yourself.",
    "Nexus-API-Key fehlt": "Nexus API key missing",
    "Für Nexus braucht paramod deinen persönlichen API-Key (kostenlos, kein Premium nötig). "
    "Zu den Einstellungen?":
        "For Nexus, paramod needs your personal API key (free, no Premium required). Go to settings?",
    "Mit Nexus verknüpfen": "Link with Nexus",
    "Nexus-Link oder Mod-ID für „{name}“:\nz. B. https://www.nexusmods.com/paralives/mods/123":
        "Nexus link or mod ID for “{name}”:\ne.g. https://www.nexusmods.com/paralives/mods/123",
    "Frage Nexus …": "Asking Nexus …",
    "Verknüpft mit „{name}“. Jetzt „Updates prüfen“.": "Linked with “{name}”. Now hit “Check for updates”.",
    "Keine Mod mit Nexus oder CurseForge verknüpft. Über „Stöbern“ oder „Vortex“ installieren, oder "
    "Rechtsklick → Mit Nexus verknüpfen.":
        "No mod is linked with Nexus or CurseForge. Install via “Browse” or “Vortex”, or right-click → "
        "Link with Nexus.",
    "{n} Update(s) gefunden.": "{n} update(s) found.",
    "Alle {n} Mods aktuell. Langweilig.": "All {n} mods up to date. Boring.",
    "(Nexus-Kontingent heute: {left})": "(Nexus quota left today: {left})",
    "Suche Updates …": "Looking for updates …",
    "Download hier nicht erlaubt, Seite geöffnet.": "Downloading here isn't allowed, opened the page.",
    "paramod ist noch nicht als Öffner für „Vortex“-Links eingetragen. Jetzt eintragen?":
        "paramod isn't registered as the handler for “Vortex” links yet. Register now?",
    "Ohne Premium lädt nur Nexus selbst: im Browser „Vortex“ klicken, paramod installiert dann automatisch.":
        "Without Premium only Nexus itself downloads: click “Vortex” in the browser, paramod installs the "
        "rest automatically.",
    "paramod öffnet jetzt nxm://-Links.": "paramod now opens nxm:// links.",
    "Vorher war {old} zuständig.": "Before that it was {old}.",
    "Mods-Ordner nicht gefunden. Unter „Einstellungen“ kannst du ihn selbst setzen.":
        "Mods folder not found. You can set it yourself under “Settings”.",

    # Stöbern
    "Mods suchen … (Enter)": "Search mods … (Enter)",
    "Beliebt": "Popular",
    "Neu": "New",
    "Zuletzt aktualisiert": "Recently updated",
    "Name": "Name",
    "Alle Kategorien": "All categories",
    "Suchen": "Search",
    "CurseForge-Key eintragen": "Enter CurseForge key",
    "Mehr laden": "Load more",
    "Installieren": "Install",
    "Neu installieren": "Reinstall",
    "CurseForge braucht einen API-Key, und den gibt's nur per Antrag. Sobald er da ist, in den "
    "Einstellungen eintragen, dann geht hier alles von allein.":
        "CurseForge needs an API key, and you only get one by applying. Once you have it, enter it in "
        "the settings and everything here works on its own.",
    "Frage {src} …": "Asking {src} …",
    "Nichts gefunden. Entweder gibt's die Mod nicht, oder du hast dich vertippt. Statistisch eher Letzteres.":
        "Nothing found. Either the mod doesn't exist or you made a typo. Statistically, the latter.",
    "{n} von {total} · {src}": "{n} of {total} · {src}",
    "Mod anklicken für Details. Doppelklick installiert.": "Click a mod for details. Double-click installs.",
    "Daumen hoch": "thumbs up",
    "aktualisiert {d}": "updated {d}",
    "installiert": "installed",
    "Installiert als {name}.": "Installed as {name}.",
    "Auf CurseForge laden": "Download on CurseForge",
    "Der Autor erlaubt Downloads nur über CurseForge selbst. Zip dort laden, dann „Mod installieren“.":
        "The author only allows downloads through CurseForge itself. Grab the zip there, then “Install mod”.",
    "Lädt direkt über die CurseForge-API.": "Downloads directly via the CurseForge API.",
    "Premium: lädt direkt.": "Premium: downloads directly.",
    "Über Nexus laden": "Download via Nexus",
    "Ohne Premium lädt nur Nexus selbst: Seite öffnet sich, dort beim Download auf „Vortex“ klicken (in "
    "der Dateiliste heißt der Knopf „Mod Manager Download“). Keine Sorge, Vortex brauchst du nicht, paramod "
    "fängt den Link ab und installiert den Rest.":
        "Without Premium only Nexus itself downloads: the page opens, click “Vortex” at the download (in the "
        "file list the button is called “Mod Manager Download”). Relax, you don't need Vortex, paramod "
        "catches the link and installs the rest.",
    "Geöffnet. Der Autor will, dass du über CurseForge lädst. Respektieren wir mal.":
        "Opened. The author wants you to download via CurseForge. Let's respect that, for once.",
    "„{name}“: im Browser „Vortex“ klicken, paramod übernimmt.":
        "“{name}”: click “Vortex” in the browser, paramod takes it from there.",

    # Downloads
    "Noch nichts geladen. Installierst du etwas (Stöbern, „Vortex“-Klick auf Nexus, Updates, eigene Zips), "
    "taucht es hier auf: was fertig ist, was gerade läuft und was noch wartet.":
        "Nothing downloaded yet. Once you install something (Browse, “Vortex” on Nexus, updates, your own "
        "zips), it shows up here: what's done, what's running and what's still waiting.",
    "Aus Warteschlange nehmen": "Remove from queue",
    "Nochmal versuchen": "Try again",
    "Erledigte ausblenden": "Clear finished",
    "„{name}“ steht in der Warteschlange (Platz {n}).": "“{name}” is queued (position {n}).",
    "Installiere „{name}“ …": "Installing “{name}” …",
    "Lade „{name}“ …": "Downloading “{name}” …",
    "({n} weitere warten)": "({n} more waiting)",
    "Fehler bei „{name}“: {e}": "Error with “{name}”: {e}",
    "{run} läuft · {q} warten · {ok} fertig · {err} Fehler":
        "{run} running · {q} waiting · {ok} done · {err} failed",
    "Aus der Warteschlange genommen.": "Removed from the queue.",
    "In Warteschlange": "Queued",
    "Lädt": "Downloading",
    "Wird installiert": "Installing",
    "Fertig": "Done",
    "Fehler": "Failed",
    "Abgebrochen": "Cancelled",
    "Platz {n} in der Warteschlange": "Position {n} in the queue",
    "Verbinde …": "Connecting …",
    "Entpacken und einsortieren …": "Unpacking and sorting …",
    "Nexus-Link unbrauchbar": "Unusable Nexus link",
    "Nexus-Mod {id}": "Nexus mod {id}",
    "„{name}“ von Nexus installiert. Nächste?": "Installed “{name}” from Nexus. Next?",

    # Loader
    "Script-Mods brauchen BepInEx im Spielordner. paramod lädt alles direkt von den offiziellen "
    "GitHub-Releases und installiert BepInEx automatisch mit, sobald du einen Script-Mod installierst. "
    "Entfernen löscht nur die Loader-Dateien, Plugins und Configs bleiben liegen.":
        "Script mods need BepInEx in the game folder. paramod downloads everything straight from the official "
        "GitHub releases and installs BepInEx automatically as soon as you install a script mod. Removing "
        "only deletes the loader files, plugins and configs stay.",
    "Alles Empfohlene installieren": "Install everything recommended",
    "Alles Empfohlene": "Everything recommended",
    "Steam-Startoption (Proton)": "Steam launch option (Proton)",
    "Ohne diese Zeile lädt Proton BepInEx einfach nicht. Steam → Paralives → Eigenschaften → Allgemein → "
    "Startoptionen. paramod ändert Steams Config absichtlich nicht selbst, das geht schief, während Steam "
    "läuft.":
        "Without this line Proton simply won't load BepInEx. Steam → Paralives → Properties → General → "
        "Launch options. paramod deliberately doesn't touch Steam's config itself, that goes wrong while "
        "Steam is running.",
    "Kopieren": "Copy",
    "nicht installiert": "not installed",
    "Aktualisieren": "Update",
    "Von Hand installiert: paramod kann aktualisieren, entfernt aber nur Eigenes.":
        "Installed by hand: paramod can update it, but only removes its own stuff.",
    "✓ gesetzt": "✓ set",
    "✗ fehlt": "✗ missing",
    "Status unbekannt": "Status unknown",
    "{title} {v} installiert. Startoption nicht vergessen.": "{title} {v} installed. Don't forget the launch option.",
    "nichts, war schon alles da.": "nothing, everything was already there.",
    "Loader entfernen?": "Remove loader?",
    "{title} entfernen? Plugins und Configs bleiben liegen.": "Remove {title}? Plugins and configs stay.",
    "Entferne …": "Removing …",
    "{title} entfernt.": "{title} removed.",
    "Startoption kopiert. Jetzt in Steam einfügen, das kann ich dir nicht abnehmen.":
        "Launch option copied. Now paste it into Steam, I can't do that part for you.",
    "Pflicht für alle Script-Mods (Unity Mono, Windows x64, läuft über Proton).":
        "Required for all script mods (Unity Mono, Windows x64, runs through Proton).",
    "Einstellungsmenü im Spiel (F1) für Script-Mods, die Optionen haben. ANNAHME: läuft mit Paralives, "
    "nicht im echten Spiel getestet.":
        "In-game settings menu (F1) for script mods that have options. ASSUMPTION: works with Paralives, "
        "not tested in the actual game.",

    # Einstellungen
    "Pfade": "Paths",
    "Leer lassen = automatisch erkennen.": "Leave empty = detect automatically.",
    "Mods-Ordner": "Mods folder",
    "Spielordner": "Game folder",
    "Speichern": "Save",
    "Persönlicher API-Key (kostenlos, ohne Premium) für Update-Prüfung und Vorschaubilder. Liegt nur lokal "
    "in {path} (nur für dich lesbar), nie im Repo. Downloads ohne Premium: auf Nexus „Vortex“ bzw. „Mod "
    "Manager Download“ klicken, paramod übernimmt den nxm://-Link (Vortex selbst brauchst du nicht).":
        "Personal API key (free, no Premium) for update checks and preview images. Stored only locally in "
        "{path} (readable only by you), never in the repo. Downloads without Premium: click “Vortex” or "
        "“Mod Manager Download” on Nexus, paramod takes over the nxm:// link (you don't need Vortex itself).",
    "Key holen": "Get key",
    "Prüfen && speichern": "Check && save",
    "Als nxm://-Handler eintragen": "Register as nxm:// handler",
    "Neu eintragen": "Register again",
    "Beim Stöbern auch Mods ab 18 zeigen": "Show adult (18+) mods when browsing",
    "Für Stöbern, Downloads und Updates von CurseForge. Den Key gibt's nur per Antrag (CurseForge for "
    "Studios). Liegt nur lokal in {path} (nur für dich lesbar). Ohne Key bleibt CurseForge einfach aus.":
        "For browsing, downloads and updates from CurseForge. You only get the key by applying (CurseForge "
        "for Studios). Stored only locally in {path} (readable only by you). Without a key CurseForge just "
        "stays off.",
    "Konsole": "Console",
    "Automatisch = Systemsprache. Wirkt nach einem Neustart von paramod.":
        "Automatic = system language. Takes effect after restarting paramod.",
    "Aussehen": "Appearance",
    "Design. Wechselt sofort und wird gespeichert.": "Design. Switches instantly and is saved.",
    "Dunkel": "Dark",
    "Standard. Dunkler Grund, getöntes Glas mit Lichtbrechung am Rand.":
        "Default. Dark background, tinted glass with refraction at the edge.",
    "Klares Glas": "Clear glass",
    "Klares Glas, der Rand verbiegt den Hintergrund wie eine Linse.":
        "Clear glass, the edge bends the background like a lens.",
    "Milchglas": "Frosted",
    "Das alte Design bis 0.13, stark weichgezeichnet.": "The old design up to 0.13, heavily blurred.",
    "Echter Durchblick: Desktop scheint durchs Fenster (braucht Neustart)":
        "Real see-through: desktop shines through the window (needs restart)",
    "Braucht einen Compositor. Unscharf wird der Desktop dahinter nur unter KDE (X11). Unter GNOME ist er "
    "dann klar zu sehen, was je nach Hintergrundbild eher Mut erfordert.":
        "Needs a compositor. The desktop behind only gets blurred on KDE (X11). On GNOME it's perfectly "
        "sharp, which takes some courage depending on your wallpaper.",
    "Mods-Ordner öffnen": "Open mods folder",
    "Spielordner öffnen": "Open game folder",
    "Gemerkt. Wirkt nach einem Neustart von paramod.": "Noted. Takes effect after restarting paramod.",
    "Nexus-Key gelöscht.": "Nexus key deleted.",
    "Key passt: {name}, Premium: {prem}.": "Key works: {name}, Premium: {prem}.",
    "Prüfe Key bei Nexus …": "Checking key with Nexus …",
    "CurseForge-Key gelöscht.": "CurseForge key deleted.",
    "CurseForge-Key passt. Paralives hat dort die ID {gid}. Ab zum Stöbern.":
        "CurseForge key works. Paralives has ID {gid} there. Off to browsing.",
    "Prüfe Key bei CurseForge …": "Checking key with CurseForge …",
    "Kein Key gesetzt. CurseForge ist aus.": "No key set. CurseForge is off.",
    "Key gesetzt und geprüft · Paralives-ID {id}": "Key set and verified · Paralives ID {id}",
    "Key gesetzt (noch nicht geprüft)": "Key set (not verified yet)",
    "Angemeldet als {user}": "Signed in as {user}",
    "ohne Premium": "no Premium",
    "Kein Key gesetzt.": "No key set.",
    "gehen an {h}": "go to {h}",
    "kein Programm eingetragen": "no program registered",
    "Ordner wählen": "Choose folder",
    "Gespeichert.": "Saved.",
    "(keine gefunden)": "(none found)",
    "Erkannt:\n  Mods-Ordner: {mods}\n  Spielordner: {game}\n  Steam-Bibliotheken:\n{libs}\n"
    "  paramod-Daten: {data}\n  Bilder-Cache: {cache}":
        "Detected:\n  Mods folder: {mods}\n  Game folder: {game}\n  Steam libraries:\n{libs}\n"
        "  paramod data: {data}\n  Image cache: {cache}",
    "nxm-Weiterleitung aus: {e}": "nxm forwarding off: {e}",
    "nxm://-Links: ": "nxm:// links: ",
    "API-Key": "API key",
}

# Kern-Fehlermeldungen, Kommandozeile und Tkinter-Oberfläche
EN.update({
    "Paralives-Prefix nicht gefunden. Spiel einmal starten oder den Mods-Ordner manuell setzen (--mods-dir / PARAMOD_MODS_DIR).":
        "Paralives prefix not found. Start the game once or set the mods folder manually (--mods-dir / PARAMOD_MODS_DIR).",
    "Paralives-Spielordner nicht gefunden. Ist das Spiel installiert? Sonst manuell setzen (--game-dir / PARAMOD_GAME_DIR).":
        "Paralives game folder not found. Is the game installed? Otherwise set it manually (--game-dir / PARAMOD_GAME_DIR).",
    "{src} existiert nicht. Tippfehler sind auch eine Art von Mod.":
        "{src} doesn't exist. Typos are a kind of mod too, I suppose.",
    "Mods-Ordner nicht gefunden.":
        "Mods folder not found.",
    "'{x0}' existiert schon. Ich überschreibe nichts ungefragt.":
        "'{x0}' already exists. I don't overwrite things without asking.",
    "Ziel-Ordner nicht gefunden.":
        "Target folder not found.",
    "'{name}' ist schon {x0} (oder existiert nicht).":
        "'{name}' is already {x0} (or doesn't exist).",
    "'{dst}' existiert schon. Ich überschreibe nichts ungefragt.":
        "'{dst}' already exists. I don't overwrite things without asking.",
    "{archive} ist kein Zip.":
        "{archive} is not a zip.",
    "{key} wurde nicht über paramod installiert. Ich lösche nichts auf Verdacht.":
        "{key} wasn't installed by paramod. I don't delete things on a hunch.",
    "Paralives Mod Manager (Linux/Proton)":
        "Paralives Mod Manager (Linux/Proton)",
    "Mods-Ordner manuell setzen (überschreibt Auto-Erkennung)":
        "Set the mods folder manually (overrides auto-detection)",
    "Spielordner manuell setzen (für BepInEx/Script-Mods)":
        "Set the game folder manually (for BepInEx/script mods)",
    "Mod aus .zip, Ordner, .paralives oder .dll installieren":
        "Install a mod from .zip, folder, .paralives or .dll",
    "Ordnername im Ziel":
        "Folder name in the target",
    "Für spätere Auto-Updates (noch ohne Funktion)":
        "For future auto-updates (doesn't do anything yet)",
    "Kein .mod an Ordnernamen anhängen":
        "Don't append .mod to the folder name",
    "Erkennung überstimmen":
        "Override detection",
    "BepInEx nicht automatisch mitinstallieren":
        "Don't install BepInEx automatically",
    "Mod(s) aktivieren":
        "Enable mod(s)",
    "Mod(s) deaktivieren":
        "Disable mod(s)",
    "Mod(s) löschen":
        "Delete mod(s)",
    "Mods anzeigen":
        "List mods",
    "Nexus Mods: API-Key, Updates, Verknüpfungen":
        "Nexus Mods: API key, updates, links",
    "API-Key setzen/prüfen (ohne Argument: Status)":
        "Set/check API key (no argument: status)",
    "gespeicherten Key löschen":
        "Delete the stored key",
    "jede Mod einzeln fragen statt updated.json":
        "Ask about every mod individually instead of updated.json",
    "Mod mit Nexus-Seite verknüpfen":
        "Link a mod with its Nexus page",
    "Mod-ID oder https://www.nexusmods.com/paralives/mods/<ID>":
        "Mod ID or https://www.nexusmods.com/paralives/mods/<ID>",
    "leer = alle unverknüpften":
        "empty = all unlinked ones",
    "paramod als nxm://-Handler eintragen":
        "Register paramod as nxm:// handler",
    "Mods auf Nexus/CurseForge suchen":
        "Search mods on Nexus/CurseForge",
    "CurseForge: API-Key, Installieren, Updates":
        "CurseForge: API key, install, updates",
    "Updates suchen":
        "Check for updates",
    "Steam-Workshop-Abos anzeigen/öffnen":
        "Show/open Steam Workshop subscriptions",
    "Workshop-Seite im Steam-Client öffnen":
        "Open the Workshop page in the Steam client",
    "Workshop-Seite öffnen, dort „Abonniert“ anklicken = kündigen":
        "Open the Workshop page, click “Subscribed” there = unsubscribe",
    "Erkannte Pfade anzeigen":
        "Show detected paths",
    "Grafische Oberfläche starten":
        "Start the graphical interface",
    "schlichte Tkinter-Oberfläche statt Qt erzwingen":
        "Force the plain Tkinter interface instead of Qt",
    "BepInEx & Abhängigkeiten verwalten":
        "Manage BepInEx & dependencies",
    "Von GitHub laden ('all' = alles Empfohlene)":
        "Download from GitHub ('all' = everything recommended)",
    "Loader aus lokaler Zip-Datei installieren":
        "Install the loader from a local zip file",
    "Angemeldet als {x0}, Premium: {x1}.":
        "Signed in as {x0}, Premium: {x1}.",
    "Nichts gefunden.":
        "Nothing found.",
    "{x0:>8}  {x1}{mark}\n          von {x2} · {x3} Downloads · {x4}":
        "{x0:>8}  {x1}{mark}\n          by {x2} · {x3} downloads · {x4}",
    "\nSeite {page}, {x0} von {total}. Installieren: ":
        "\nPage {page}, {x0} of {total}. Install: ",
    "Key passt. Paralives hat bei CurseForge die ID {gid}.":
        "Key works. Paralives has ID {gid} on CurseForge.",
    "Böses Zip, Pfad außerhalb: {filename}":
        "Evil zip, path outside: {filename}",
    "'{name}' heißt wie ein Spielordner von Paralives. Den überschreibe ich nicht, auch nicht mit --force.":
        "'{name}' is named like one of Paralives' own folders. I won't overwrite that, not even with --force.",
    "'{name}' kenne ich nicht.":
        "'{name}'? Never heard of it.",
    "'{name}' ist schon {x0}.":
        "'{name}' is already {x0}.",
    "Bitte selbst öffnen: {url}":
        "Please open it yourself: {url}",
    "Nexus-Modul fehlt ({e}). install.sh nochmal laufen lassen.":
        "Nexus module missing ({e}). Run install.sh again.",
    "Kein Key gesetzt. Kostenlos holen (ohne Premium): {key_page}\nDann: paramod nexus key <DEIN-KEY>":
        "No key set. Get one for free (no Premium): {key_page}\nThen: paramod nexus key <YOUR-KEY>",
    "Key gespeichert in {key_file} (nur für dich lesbar).":
        "Key saved to {key_file} (readable only by you).",
    "nxm://-Handler: {x0}":
        "nxm:// handler: {x0}",
    "Stöbern-Modul fehlt ({e}). install.sh nochmal laufen lassen.":
        "Browse module missing ({e}). Run install.sh again.",
    "Seite öffnen und „Vortex“ klicken":
        "open the page and click “Vortex”",
    "CurseForge-Modul fehlt ({e}). install.sh nochmal laufen lassen.":
        "CurseForge module missing ({e}). Run install.sh again.",
    "Kein Key gesetzt. Beantragen über CurseForge for Studios: {key_page}\nDann: paramod curseforge key <DEIN-KEY>":
        "No key set. Apply via CurseForge for Studios: {key_page}\nThen: paramod curseforge key <YOUR-KEY>",
    "Das ist ein Script-Mod (BepInEx-Plugin), aber BepInEx ist nicht installiert. Erst BepInEx installieren (oder auto_deps an).":
        "That's a script mod (BepInEx plugin), but BepInEx isn't installed. Install BepInEx first (or turn auto_deps on).",
    "'{name}' gibt's schon. Überschreiben erzwingen (--force).":
        "'{name}' already exists. Force overwriting with --force.",
    "Spielordner nicht gefunden – ohne den kann ich die Plugin-Dateien nicht löschen. Mit --game-dir angeben.":
        "Game folder not found – without it I can't delete the plugin files. Pass it with --game-dir.",
    "nxm://-Link von Nexus verarbeiten (ruft der Browser auf)":
        "Handle an nxm:// link from Nexus (called by the browser)",
    "Nach Updates suchen":
        "Check for updates",
    "Mods per MD5 der Original-Zip bei Nexus erkennen":
        "Recognize mods on Nexus via the MD5 of the original zip",
    "Update holen (ohne Premium: öffnet die Dateiseite)":
        "Get update (without Premium: opens the files page)",
    "Mod per CurseForge-ID installieren":
        "Install a mod by CurseForge ID",
    "  →  'paramod nexus register' für Ein-Klick-Downloads":
        "  →  'paramod nexus register' for one-click downloads",
    "Keine Mod ist mit Nexus verknüpft. Über nxm:// installieren, 'paramod nexus identify' oder 'paramod nexus link'.":
        "No mod is linked with Nexus. Install via nxm://, 'paramod nexus identify' or 'paramod nexus link'.",
    "aktuell":
        "current",
    "Holen: paramod nexus update <Name>":
        "Get it: paramod nexus update <name>",
    "(Nexus-Kontingent heute noch: {x0})":
        "(Nexus quota left today: {x0})",
    "Verknüpft mit „{x0}“ (v{x1}). Nächste Prüfung zeigt, ob deine Version veraltet ist.":
        "Linked with “{x0}” (v{x1}). The next check will tell whether your version is outdated.",
    "Installiert: {x0}":
        "Installed: {x0}",
    "{x0} liegt schon im Mods-Ordner. Ich überschreibe nichts, was mir nicht gehört.":
        "{x0} is already in the mods folder. I don't overwrite things that aren't mine.",
    "Bei Nexus erkannt: {x0} – Updates werden geprüft.":
        "Recognized on Nexus: {x0} – updates will be checked.",
    "(Nexus-Erkennung übersprungen: {e})":
        "(Nexus recognition skipped: {e})",
    "Keine CurseForge-Mods installiert (oder kein Key).":
        "No CurseForge mods installed (or no key).",
    "Aktiviert: {n}":
        "Enabled: {n}",
    "Deaktiviert: {n}":
        "Disabled: {n}",
    "Entfernt: {n}":
        "Removed: {n}",
    "Keine Mods. Ein Spiel, so rein wie dein Browserverlauf. Vermutlich.":
        "No mods. A game as pure as your browser history. Probably.",
    "AN ":
        "ON ",
    "AUS":
        "OFF",
    "Steam-Bibliotheken:":
        "Steam libraries:",
    "Mods-Ordner:  {x0}":
        "Mods folder:  {x0}",
    "Spielordner:  {x0}":
        "Game folder:  {x0}",
    "Deaktiviert:  {DISABLED_DIR}":
        "Disabled:     {DISABLED_DIR}",
    "State-Datei:  {STATE_FILE}":
        "State file:   {STATE_FILE}",
    "keiner":
        "none",
    "\n          von {x0} · {x1}":
        "\n          by {x0} · {x1}",
    "„{name}“ kommt nicht von CurseForge.":
        "“{name}” isn't from CurseForge.",
    "\nAktualisiert: {x0}":
        "\nUpdated: {x0}",
    "  UPDATE: {x0}":
        "  UPDATE: {x0}",
    "neue Datei":
        "new file",
    "Ohne Premium lädt nur Nexus selbst. Im Browser auf „Vortex“ klicken:\n  {url}":
        "Without Premium only Nexus itself downloads. Click “Vortex” in the browser:\n  {url}",
    "\n{name} aktualisiert.":
        "\n{name} updated.",
    "Eingetragen: {path}":
        "Registered: {path}",
    "Link erhalten (ohne GUI)":
        "Link received (no GUI)",
    "erkannt als „{x0}“":
        "recognized as “{x0}”",
    "nicht erkannt":
        "not recognized",
    "Vorher war {old} zuständig. Zurück: xdg-mime default {old} x-scheme-handler/nxm":
        "Before that it was {old}. To go back: xdg-mime default {old} x-scheme-handler/nxm",
    "(nicht gefunden)":
        "(not found)",
    "GUI geht nicht ({e}). Weder PySide6 noch Tkinter da: python3-tk (Debian/Ubuntu), python3-tkinter (Fedora), tk (Arch).":
        "GUI won't start ({e}). Neither PySide6 nor Tkinter available: python3-tk (Debian/Ubuntu), python3-tkinter (Fedora), tk (Arch).",
    "Mod installiert":
        "Mod installed",
    "{name} ist drin. Gern geschehen.":
        "{name} is in. You're welcome.",
    "Hinweis: Qt-Oberfläche nicht verfügbar ({e}). Nehme die schlichte Tkinter-GUI.\n  Für den Glas-Look: ./install.sh erneut ausführen oder PySide6 installieren (python3-pyside6 bzw. pyside6).":
        "Note: Qt interface not available ({e}). Using the plain Tkinter GUI.\n  For the glass look: run ./install.sh again or install PySide6 (python3-pyside6 or pyside6).",
    "Nexus-Download fehlgeschlagen":
        "Nexus download failed",
    "\nAn/Aus: im Spiel unter Hauptmenü → Mods. Kündigen: paramod workshop unsubscribe <ID>":
        "\nOn/Off: in the game under main menu → Mods. Unsubscribe: paramod workshop unsubscribe <ID>",
    "Keine Workshop-Abos gefunden.":
        "No Workshop subscriptions found.",
    "Workshop-IDs sind Zahlen. Siehe 'paramod workshop list'.":
        "Workshop IDs are numbers. See 'paramod workshop list'.",
    "Steam öffnet die Workshop-Seite. Dort auf „Abonniert“ klicken, dann löscht Steam die Mod selbst. Alternativ im Spiel: Hauptmenü → Mods → Mülleimer.":
        "Steam is opening the Workshop page. Click “Subscribed” there and Steam deletes the mod itself. Alternatively in the game: main menu → Mods → trash can.",
    "Steam-Startoption: ":
        "Steam launch option: ",
    "  In Steam → Paralives → Eigenschaften → Startoptionen:\n  {PROTON_LAUNCH_OPTION}":
        "  In Steam → Paralives → Properties → Launch options:\n  {PROTON_LAUNCH_OPTION}",
    "Jetzt noch die Steam-Startoption setzen:\n  {PROTON_LAUNCH_OPTION}":
        "Now set the Steam launch option:\n  {PROTON_LAUNCH_OPTION}",
    "{x0} entfernt (Plugins und Configs bleiben liegen).":
        "{x0} removed (plugins and configs stay).",
    "\nInstalliert: ":
        "\nInstalled: ",
    "{x0} aus {zip} installiert.":
        "{x0} installed from {zip}.",
    "Lade {x0} von GitHub …":
        "Downloading {x0} from GitHub …",
    "\n{x0} {v} installiert.":
        "\n{x0} {v} installed.",
    "Installiere {name} …":
        "Installing {name} …",
    "Nexus-Link oder Mod-ID für „{x0}“:\nz. B. https://www.nexusmods.com/paralives/mods/123":
        "Nexus link or mod ID for “{x0}”:\ne.g. https://www.nexusmods.com/paralives/mods/123",
    "Suche Updates bei Nexus …":
        "Checking Nexus for updates …",
    "Lade {title} …":
        "Downloading {title} …",
    "Lade alles Empfohlene …":
        "Downloading everything recommended …",
    "{x0} entfernen? Plugins und Configs bleiben liegen.":
        "Remove {x0}? Plugins and configs stay.",
    "    (keine gefunden)":
        "    (none found)",
    "Typ":
        "Type",
    "Quelle / Update":
        "Source / update",
    "Steam Workshop (Steam updatet)":
        "Steam Workshop (Steam updates it)",
    "Überschreibe …":
        "Overwriting …",
    "{x0} Mod(s) umgeschaltet.":
        "{x0} mod(s) toggled.",
    "Diese Mods werden gelöscht, nicht nur deaktiviert:\n\n{names}":
        "These mods will be deleted, not just disabled:\n\n{names}",
    "{x0} Mod(s) entfernt. Weg ist weg.":
        "{x0} mod(s) removed. Gone is gone.",
    "{names}\n\nLöschen geht bei Workshop-Mods nur über das Abo: Ich öffne die Workshop-Seite im Steam-Client, dort auf „Abonniert“ klicken. Steam löscht die Dateien dann selbst.\n(Oder im Spiel: Hauptmenü → Mods → Mülleimer, das kündigt auch.)":
        "{names}\n\nWorkshop mods can only be deleted by unsubscribing: I'll open the Workshop page in the Steam client, click “Subscribed” there. Steam then deletes the files itself.\n(Or in the game: main menu → Mods → trash can, that unsubscribes too.)",
    "Keine Mod mit Nexus verknüpft. Über „Vortex“ installieren oder Rechtsklick → Mit Nexus verknüpfen.":
        "No mod is linked with Nexus. Install via “Vortex” or right-click → Link with Nexus.",
    "Lade Updates …":
        "Downloading updates …",
    " Vorher war {old} zuständig.":
        " Before that it was {old}.",
    "\nVon Hand installiert: paramod kann aktualisieren, entfernt aber nur Eigenes.":
        "\nInstalled by hand: paramod can update it, but only removes its own stuff.",
    "Angemeldet als {x0}":
        "Signed in as {x0}",
    " · Premium":
        " · Premium",
    " · ohne Premium":
        " · no Premium",
    "paramod ✓":
        "paramod ✓",
    "Erkannt:\n  Mods-Ordner: {x0}\n  Spielordner: {x1}\n  Steam-Bibliotheken:\n{libs}\n  paramod-Daten: {state_dir}":
        "Detected:\n  Mods folder: {x0}\n  Game folder: {x1}\n  Steam libraries:\n{libs}\n  paramod data: {state_dir}",
    "GUI konnte nicht starten ({e}). Läuft eine grafische Sitzung?":
        "GUI couldn't start ({e}). Is there a graphical session?",
    "{name} (bei Nexus erkannt: {x0})":
        "{name} (recognized on Nexus: {x0})",
    "Alle {x0} Nexus-Mods aktuell. Langweilig.":
        "All {x0} Nexus mods up to date. Boring.",
    "  (Nexus-Kontingent heute: {left})":
        "  (Nexus quota left today: {left})",
    "Key passt: {x0}, Premium: {x1}.":
        "Key works: {x0}, Premium: {x1}.",
    "  Paralives Mod Manager · v{__version__}":
        "  Paralives Mod Manager · v{__version__}",
    "Nexus · Update: {x0}":
        "Nexus · update: {x0}",
    "Alle Dateien":
        "All files",
    "Verknüpft mit „{x0}“. Jetzt „Nach Updates suchen“.":
        "Linked with “{x0}”. Now hit “Check for updates”.",
    "{x0} Mod(s) aktualisiert.":
        "{x0} mod(s) updated.",
    "Installiert: ":
        "Installed: ",
    "{x0} entfernt.":
        "{x0} removed.",
    "Nexus Mods":
        "Nexus Mods",
    "Persönlicher API-Key (kostenlos, ohne Premium) für die Update-Prüfung. Liegt nur lokal in {key_file} (nur für dich lesbar), nie im Repo. Downloads ohne Premium: auf Nexus „Vortex“ klicken, paramod übernimmt den nxm://-Link.":
        "Personal API key (free, no Premium) for update checks. Stored only locally in {key_file} (readable only by you), never in the repo. Downloads without Premium: click “Vortex” on Nexus, paramod takes over the nxm:// link.",
    "Prüfen & speichern":
        "Check & save",
    "Nexus · noch nicht geprüft":
        "Nexus · not checked yet",
    "Fehler: {val}":
        "Error: {val}",
    "Kein Nexus-API-Key. In paramod unter „Einstellungen“ eintragen (kostenlos, ohne Premium): {KEY_PAGE}":
        "No Nexus API key. Enter it in paramod under “Settings” (free, no Premium): {KEY_PAGE}",
    "Das ist kein nxm-Link, den ich verstehe: {url}":
        "That's not an nxm link I understand: {url}",
    "Der Link ist für „{x0}“, nicht für Paralives. Falscher Mod Manager, falsches Spiel, falscher Tag.":
        "That link is for “{x0}”, not Paralives. Wrong mod manager, wrong game, wrong day.",
    "Der nxm-Link ist abgelaufen. Auf Nexus nochmal „Vortex“ klicken.":
        "The nxm link has expired. Click “Vortex” on Nexus again.",
    "Weder Mod-ID noch Nexus-Link: {ref}":
        "Neither a mod ID nor a Nexus link: {ref}",
    "Das ist eine Mod für „{x0}“, nicht für Paralives.":
        "That's a mod for “{x0}”, not Paralives.",
    "Nexus hat keinen Download-Link geliefert. Sehr hilfreich.":
        "Nexus didn't hand out a download link. Very helpful.",
    "Keine Mod namens „{name}“.":
        "No mod called “{name}”.",
    "„{name}“ ist nicht mit Nexus verknüpft.":
        "“{name}” isn't linked with Nexus.",
    "{desktop} angelegt, aber xdg-mime fehlt (Paket xdg-utils). Ohne das weiß dein Browser nichts davon.":
        "{desktop} created, but xdg-mime is missing (package xdg-utils). Without it your browser knows nothing about it.",
    "Nexus-API-Fehler {code}: {x0}":
        "Nexus API error {code}: {x0}",
    "Nexus nicht erreichbar: {reason}":
        "Nexus unreachable: {reason}",
    "Nexus sagt: API-Key ungültig. Neu kopieren, Leerzeichen sind keine Deko.":
        "Nexus says: API key invalid. Copy it again, spaces aren't decoration.",
    "Nexus-Rate-Limit erreicht. Später nochmal, die zählen mit.":
        "Nexus rate limit reached. Try later, they're counting.",
    "Nexus verweigert den Download. Ohne Premium geht das nur über den Knopf „Vortex“, und der Link gilt nur kurz. Nochmal klicken. {msg}":
        "Nexus refuses the download. Without Premium this only works via the “Vortex” button, and the link only lives briefly. Click again. {msg}",
    "Bei Nexus nicht gefunden ({path}). {msg}":
        "Not found on Nexus ({path}). {msg}",
    "Paralives steht (noch) nicht in der Spieleliste deines CurseForge-Keys.":
        "Paralives isn't (yet) in the game list of your CurseForge key.",
    "Kein CurseForge-API-Key. Sobald er da ist: Einstellungen → CurseForge.":
        "No CurseForge API key. Once you have one: Settings → CurseForge.",
    "Downloads kommen nur direkt von CurseForge-Servern.":
        "Downloads only come directly from CurseForge servers.",
    "Der Autor von „{x0}“ erlaubt Downloads nur über CurseForge selbst. Ich öffne die Seite.":
        "The author of “{x0}” only allows downloads through CurseForge itself. I'll open the page.",
    "„{x0}“ hat keine ladbare Datei.":
        "“{x0}” has no downloadable file.",
    "CurseForge gibt für „{x0}“ keinen Download-Link raus. Ich öffne die Seite.":
        "CurseForge won't give out a download link for “{x0}”. I'll open the page.",
    "Der Download-Link für „{x0}“ zeigt nicht auf CurseForge. Sicherheitshalber öffne ich nur die Seite.":
        "The download link for “{x0}” doesn't point to CurseForge. To be safe I'll only open the page.",
    "CurseForge-API-Fehler {code}: {reason}":
        "CurseForge API error {code}: {reason}",
    "CurseForge nicht erreichbar: {reason}":
        "CurseForge unreachable: {reason}",
    "CurseForge lehnt den API-Key ab. Neu kopieren oder Antrag noch nicht durch.":
        "CurseForge rejects the API key. Copy it again, or your application hasn't gone through yet.",
    "Bei CurseForge nicht gefunden ({path}).":
        "Not found on CurseForge ({path}).",
    "CurseForge-Rate-Limit erreicht. Kurz durchatmen, dann nochmal.":
        "CurseForge rate limit reached. Take a breath, then try again.",
    "Nexus-Suche: {msg}":
        "Nexus search: {msg}",
    "Die Mod hat keine Hauptdatei. Ich öffne die Seite, such dir was aus.":
        "The mod has no main file. I'll open the page, pick something yourself.",
    "Nexus-Suche fehlgeschlagen ({code}: {reason}).":
        "Nexus search failed ({code}: {reason}).",
    "CurseForge braucht einen API-Key. Sobald er da ist: Einstellungen → CurseForge.":
        "CurseForge needs an API key. Once you have one: Settings → CurseForge.",
    "Nexus lehnt den API-Key ab. In den Einstellungen neu eintragen.":
        "Nexus rejects the API key. Enter it again in the settings.",
    "Nexus-Rate-Limit erreicht. Etwas weniger enthusiastisch suchen.":
        "Nexus rate limit reached. Search a little less enthusiastically.",
    "Workshop-Mods gehören Steam. An/Aus: im Spiel unter Hauptmenü → Mods. Löschen = Abo kündigen: 'paramod workshop unsubscribe <ID>' oder im Spiel der Mülleimer. Ordner verschieben/löschen bringt nichts, Steam lädt sie beim nächsten Start wieder.":
        "Workshop mods belong to Steam. On/off: in the game under main menu → Mods. Delete = unsubscribe: 'paramod workshop unsubscribe <ID>' or the trash can in the game. Moving/deleting folders is pointless, Steam downloads them again on the next start.",
    "Das ist kein Mod, sondern ein Spielstand/Einstellungsordner von Paralives selbst. Den fasse ich nicht an, sonst sind deine Saves weg.":
        "That's not a mod, it's a save/settings folder of Paralives itself. I'm not touching it, otherwise your saves are gone.",
    "gesetzt": "set",
    "FEHLT": "MISSING",
    "unbekannt": "unknown",
})

# 0.7.0: Mods-Tab mit Suche, Kacheln, Auswählen, Umbenennen, Backup, Konflikten
EN.update({
    # Kommandozeile
    "Anzeigenamen setzen (Ordner und Updates bleiben unberührt)":
        "Set a display name (folder and updates stay untouched)",
    "leer = zurücksetzen": "empty = reset",
    "Konflikte und kaputte Mods suchen": "Look for conflicts and broken mods",
    "Alle Mods samt Namen und Quellen sichern/einspielen": "Back up/restore all mods including names and sources",
    "Zieldatei (.zip)": "Target file (.zip)",
    "vorhandene Mods überschreiben": "overwrite existing mods",
    "„{name}“ heißt jetzt „{label}“.": "“{name}” is now called “{label}”.",
    "„{name}“ heißt wieder wie sein Ordner.": "“{name}” is named after its folder again.",
    "Nichts gefunden. Was nicht heißt, dass nichts ist.": "Nothing found. Which doesn't mean nothing's there.",
    "Nicht erkennbar:": "Can't be detected:",
    "\nGesichert: {n} Mods in {path}": "\nBacked up: {n} mods to {path}",
    "Eingespielt: {n} Mods.": "Restored: {n} mods.",
    "  übersprungen: {n} ({why})": "  skipped: {n} ({why})",
    # Mods-Tab
    "{n} installiert · {on} aktiv": "{n} installed · {on} active",
    "{n} angezeigt": "{n} shown",
    "Suchen …": "Search …",
    "Liste": "List",
    "Kacheln": "Tiles",
    "Auswählen": "Select",
    "Mehrere Mods anhaken, dann unten aktivieren, deaktivieren oder löschen":
        "Tick several mods, then enable, disable or delete them below",
    "Backup": "Backup",
    "Neu einlesen und prüfen": "Rescan and check",
    "Neu eingelesen.": "Rescanned.",
    "Alle Mods": "All mods",
    "Konflikte": "Conflicts",
    "Alle": "All",
    "Aktivieren": "Enable",
    "Deaktivieren": "Disable",
    "Löschen": "Delete",
    "{n} ausgewählt": "{n} selected",
    "Doppelklick oder Schalter = an/aus · „Auswählen“ für mehrere":
        "Double-click or switch = on/off · “Select” for several",
    "Nichts gefunden für „{q}“. Tippfehler oder einfach nicht da.":
        "Nothing found for “{q}”. Typo, or it simply isn't there.",
    "Umbenennen …": "Rename …",
    "Umbenennen": "Rename",
    "Im Ordner anzeigen": "Show in folder",
    "Neuer Anzeigename für „{name}“.\nOrdner, Datei und Nexus-/CurseForge-Verknüpfung bleiben, Updates funktionieren weiter. Leer lassen = Originalname.":
        "New display name for “{name}”.\nFolder, file and Nexus/CurseForge link stay as they are, updates keep working. Leave empty = original name.",
    "Heißt jetzt „{x}“.": "Now called “{x}”.",
    "Wieder der Originalname.": "Back to the original name.",
    "Workshop-Titel: {x}": "Workshop title: {x}",
    "Ordner/Datei: {x}": "Folder/file: {x}",
    "(siehe Konflikte)": "(see Conflicts)",
    "Moment, ich installiere gerade. Danach.": "Hold on, I'm installing something. Afterwards.",
    "{n} Mod(s) aktiviert.": "{n} mod(s) enabled.",
    "{n} Mod(s) deaktiviert.": "{n} mod(s) disabled.",
    "… und {n} weitere": "… and {n} more",
    "{n} Mods aktivieren": "Enable {n} mods",
    "{n} Mods deaktivieren": "Disable {n} mods",
    "{n} Mods löschen …": "Delete {n} mods …",
    # Backup
    "Backup exportieren …": "Export backup …",
    "Backup einspielen …": "Restore backup …",
    "Backup speichern": "Save backup",
    "Zip-Archiv (*.zip)": "Zip archive (*.zip)",
    "Sichere Mods …": "Backing up mods …",
    "Backup fertig: {n} Mods, {size} → {path}": "Backup done: {n} mods, {size} → {path}",
    "Backup einspielen": "Restore backup",
    "paramod-Backup (*.zip);;Alle Dateien (*)": "paramod backup (*.zip);;All files (*)",
    "{n} Mods im Backup vom {when}. {c} davon gibt es hier schon:":
        "{n} mods in the backup from {when}. {c} of them already exist here:",
    "Vorhandene behalten": "Keep existing",
    "Überschreiben": "Overwrite",
    "Abbrechen": "Cancel",
    "{n} Mods aus dem Backup vom {when} einspielen?": "Restore {n} mods from the backup of {when}?",
    "Spiele Backup ein …": "Restoring backup …",
    "Backup eingespielt": "Backup restored",
    "Übersprungen:": "Skipped:",
    "Eingespielt: {n} Mods, {s} übersprungen.": "Restored: {n} mods, {s} skipped.",
    "Kein paramod-Backup: {src} ({e})": "Not a paramod backup: {src} ({e})",
    "Das Backup stammt aus einer neueren paramod-Version ({v}). Erst paramod aktualisieren.":
        "This backup comes from a newer paramod version ({v}). Update paramod first.",
    "Dateien fehlen im Backup": "files missing in the backup",
    "Script-Mod, aber BepInEx fehlt. Erst im Loader-Tab installieren.":
        "Script mod, but BepInEx is missing. Install it in the Loader tab first.",
    "ungültiger Name": "invalid name",
    "Spielstand, fasse ich nicht an": "save game, not touching it",
    "schon da": "already there",
    "nicht installiert ({e}), Script-Mods brauchen es": "not installed ({e}), script mods need it",
    # Konflikte-Reiter
    "Prüfe …": "Checking …",
    "Neu prüfen": "Check again",
    "Prüfung fehlgeschlagen": "Check failed",
    "Keine Probleme gefunden": "No problems found",
    "{n} Problem(e), {i} Hinweis(e)": "{n} problem(s), {i} note(s)",
    "Alles, was paramod prüfen kann, sieht gut aus. Was nicht heißt, dass das Spiel das genauso sieht.":
        "Everything paramod can check looks fine. Which doesn't mean the game agrees.",
    "Was paramod nicht erkennen kann": "What paramod can't detect",
    "Kritisch": "Critical",
    "Ignorierte anzeigen": "Show ignored",
    "Ausgeblendete Probleme wieder in der Liste zeigen, um das Ignorieren aufzuheben.":
        "Show hidden problems in the list again so you can un-ignore them.",
    "{n} ignoriert": "{n} ignored",
    "Nichts mehr offen. Den Rest hast du ignoriert, und ich tu jetzt so, als wäre das eine gute Idee gewesen.":
        "Nothing left open. You ignored the rest, and I'll pretend that was a good idea.",
    "Ignoriert": "Ignored",
    "Ignorieren": "Ignore",
    "Nicht mehr ignorieren": "Stop ignoring",
    "Aus der Liste nehmen. Ändert sich das Problem (andere Datei, Mod-Update …), taucht es wieder auf.":
        "Remove it from the list. If the problem changes (different file, mod update …), it comes back.",
    "Konnte nicht speichern: {e}": "Couldn't save: {e}",
    "Ignoriert: {x}": "Ignored: {x}",
    "Wieder sichtbar: {x}": "Visible again: {x}",
    "auch ignorierte Probleme zeigen": "also show ignored problems",
    "alle ignorierten Probleme wieder einblenden": "show all ignored problems again",
    "{n} ignorierte(s) Problem(e) wieder eingeblendet.": "{n} ignored problem(s) shown again.",
    "{n} ignoriert (paramod check --all zeigt sie).": "{n} ignored (paramod check --all shows them).",
    "Warnung": "Warning",
    "Hinweis": "Note",
    "Zum Loader-Tab": "Go to Loader tab",
    "Log öffnen": "Open log",
    "Zeigen": "Show",
    "Dateien fehlen": "Files missing",
    "paramod kennt {x}, aber keine ihrer Dateien ist mehr da. Neu installieren oder entfernen.":
        "paramod knows {x}, but none of its files are left. Reinstall or remove it.",
    "Leere Datei": "Empty file",
    "{x} ist 0 Byte groß. Download kaputt? Neu installieren.": "{x} is 0 bytes. Broken download? Reinstall.",
    "Leerer Ordner": "Empty folder",
    "In {x} liegt keine einzige Datei. Das Spiel lädt da nichts.": "{x} contains not a single file. The game loads nothing from it.",
    "Script-Mod ohne .dll": "Script mod without a .dll",
    "{x} liegt bei den BepInEx-Plugins, enthält aber keine .dll. BepInEx lädt davon nichts.":
        "{x} sits in the BepInEx plugins but contains no .dll. BepInEx loads nothing from it.",
    "Doppelt verschachtelt": "Nested twice",
    "{x} enthält nur den Unterordner „{sub}“. Vermutlich wurde ein Ordner zu viel ausgepackt, dann findet das Spiel die Mod nicht.":
        "{x} only contains the subfolder “{sub}”. Probably unpacked one folder too deep, then the game won't find the mod.",
    "Gleichzeitig an und aus": "On and off at the same time",
    "{x} liegt einmal aktiv im Spiel und einmal geparkt bei paramod. Vermutlich von Hand zurückkopiert. Eine Kopie löschen.":
        "{x} exists once active in the game and once parked by paramod. Probably copied back by hand. Delete one copy.",
    "Verwaister Eintrag": "Orphaned entry",
    "„{n}“ steht noch in paramods Liste, die Dateien sind aber weg (von Hand gelöscht?). Stört nicht, nur Karteileiche.":
        "“{n}” is still on paramod's list, but its files are gone (deleted by hand?). Harmless, just a leftover.",
    "Doppelt installiert": "Installed twice",
    "{x} sind dieselbe Mod ({src} {id}). Eine davon reicht, sonst gewinnt eine zufällig.":
        "{x} are the same mod ({src} {id}). One is enough, otherwise a random one wins.",
    "Identischer Inhalt": "Identical content",
    "{x} enthalten exakt dieselben Dateien. Das ist dieselbe Mod zweimal.":
        "{x} contain exactly the same files. That's the same mod twice.",
    "Vermutlich doppelt": "Probably a duplicate",
    "{x} heißen fast gleich (anderes Versionsanhängsel, „(1)“ o. Ä.). Vielleicht alte und neue Version nebeneinander?":
        "{x} have almost the same name (different version suffix, “(1)” or similar). Old and new version side by side?",
    "BepInEx fehlt": "BepInEx missing",
    "{x} sind Script-Mods und tun ohne BepInEx gar nichts. Loader-Tab → BepInEx installieren.":
        "{x} are script mods and do nothing without BepInEx. Loader tab → install BepInEx.",
    "Steam-Startoption fehlt": "Steam launch option missing",
    "Unter Proton lädt BepInEx nur mit der Startoption {opt}. Ohne sie laufen {x} nicht.":
        "Under Proton, BepInEx only loads with the launch option {opt}. Without it, {x} won't run.",
    "Gleiche DLL mehrfach": "Same DLL more than once",
    "„{dll}“ steckt in {x}. BepInEx lädt dieselbe Assembly nur einmal, welche gewinnt, ist Glückssache.":
        "“{dll}” is in {x}. BepInEx loads the same assembly only once, which one wins is down to luck.",
    "Bringt eigene Loader-Datei mit": "Ships its own loader file",
    "{x} enthält „{dll}“, das schon {loader} mitbringt. Doppelt geladen gibt's gern Fehler.":
        "{x} contains “{dll}”, which {loader} already provides. Loaded twice, that likes to break.",
    "Mods überschreiben sich": "Mods overwrite each other",
    "{x} legen {n} gleiche Datei(en) in den Spielordner ({ex}). Die zuletzt installierte gewinnt.":
        "{x} put {n} identical file(s) into the game folder ({ex}). The one installed last wins.",
    "Update verfügbar": "Update available",
    "{x}: {src} hat {v}.": "{x}: {src} has {v}.",
    "eine neue Datei": "a new file",
    "Fehler im BepInEx-Log": "Errors in the BepInEx log",
    "Beim letzten Spielstart ({when}) hat „{x}“ Fehler gemeldet:\n{ex}":
        "At the last game start ({when}), “{x}” reported errors:\n{ex}",
    "BepInEx-Log meldet Fehler": "BepInEx log reports errors",
    "Beim letzten Spielstart ({when}), keiner Mod sicher zuzuordnen:\n{ex}":
        "At the last game start ({when}), not clearly tied to any mod:\n{ex}",
    "Ob eine Mod zur aktuellen Spielversion passt: Paralives-Mods tragen keine Versionsangabe, die man prüfen könnte.":
        "Whether a mod fits the current game version: Paralives mods carry no version info that could be checked.",
    "Ob zwei normale Mods dieselben Spielinhalte ändern: Das Mod-Format ist nicht dokumentiert, paramod sieht nur Dateien.":
        "Whether two regular mods change the same game content: the mod format isn't documented, paramod only sees files.",
    "Fehler im Spiel, die nicht im BepInEx-Log landen.": "Errors in the game that don't end up in the BepInEx log.",
    "Ob eine Workshop-Mod im Spiel an oder aus ist.": "Whether a Workshop mod is on or off in the game.",
})
