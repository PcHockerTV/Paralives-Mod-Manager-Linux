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
    "Noch keine Mods. Oben rechts auf „Mod installieren“.\nZip, Ordner, .paralives oder .dll gehen.":
        "No mods yet. Hit “Install mod” in the top right.\nZip, folder, .paralives or .dll all work.",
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
    "herunterlädt.\n\nNicht-Workshop-Mods in der Auswahl schalte ich trotzdem um.":
        "You toggle Workshop mods in the game: main menu → Mods → switch next to the mod.\n\n"
        "paramod can't do that (yet): where the game stores which mods are off isn't documented, and "
        "moving folders is pointless because Steam just downloads subscribed mods again.\n\n"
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
