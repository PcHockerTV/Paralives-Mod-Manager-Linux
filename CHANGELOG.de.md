# Versionsverlauf

[![English](https://img.shields.io/badge/lang-English-lightgrey)](CHANGELOG.md) [![Deutsch](https://img.shields.io/badge/Sprache-Deutsch-blue)](CHANGELOG.de.md)

Alle nennenswerten Änderungen an `paramod`. Neueste oben. Daten im Format JJJJ-MM-TT.

## 0.15.0 (2026-12-21)
- **Fenstergröße und -lage werden gemerkt:** Beim Schließen speichert paramod Größe, Lage und „maximiert“ in
  `~/.local/share/paramod/window.json` und stellt sie beim nächsten Start wieder her. Fehlt der Monitor von
  damals, rückt Qt das Fenster auf einen vorhandenen. Unter **Wayland** bestimmt der Compositor, wo Fenster
  aufgehen, dort wird nur die Größe (und maximiert) wiederhergestellt. Datei löschen = zurück zur Standardgröße.
- Wird auch gespeichert, wenn sich eine veraltete Instanz nach einem Update selbst beendet.

## 0.14.0 (2026-12-15)
Näher an echtem Liquid Glass. Gleiches Layout, gleiche Menüs, nur besseres Glas.
- **Drei Designs** unter Einstellungen → Aussehen, wechseln sofort und werden gemerkt:
  **Dunkel** (neuer Standard: fast schwarzer Grund mit Farbflecken und feinen Bögen, getöntes Glas),
  **Klares Glas** (kaum getönt, hier sieht man die Brechung am besten) und **Milchglas** (der alte Look bis 0.13).
- **Lichtbrechung:** Am Rand jeder Glasfläche verbiegt sich der Hintergrund wie hinter einer Linse, mit leichtem
  Farbsaum. Knöpfe, Suchfeld und Dropdowns sind gewölbt wie ein Glasstab. Einmal pro Größe und Lage eingebacken
  (1–3 ms pro Fläche, kein GPU-Shader, kein numpy), läuft also mit jedem Linux-Grafiktreiber.
- **Lichtkante:** hell oben links, schwächer unten rechts, dazu eine feine Innenkante, damit das Glas Dicke hat.
  Listeneinträge (Mods, Stöbern, Downloads) bekommen Kante und Schimmer statt eigener Linse, weil sie scrollen.
- Beim Ziehen an der Fenstergröße wird der Hintergrund erst 150 ms nach dem letzten Schritt neu gemalt (wichtig
  bei HiDPI).
- Neues Modul `paramod_glass.py` (wird von `install.sh` mitinstalliert).

## 0.13.0 (2026-12-14)
Ein grober Blick in jede Mod, bevor sie im Spiel landet. Kein Virenscanner, und das steht auch dran.
- **Archiv-Hygiene, immer an:** Zips und Ordner, die außerhalb ihres Ordners schreiben wollen (`../`, absolute
  Pfade, Laufwerksbuchstaben, auch mit Backslash), Symlinks, Sonderdateien und Zip-Bomben (zu viele Dateien, entpackt
  zu groß, absurder Kompressionsfaktor) werden nie installiert, auch nicht auf Nachfrage. Vor dem Entpacken wird
  außerdem der freie Platz geprüft. Gilt für jeden Weg: Datei/Ordner, Drag & Drop, Nexus (`nxm://`), CurseForge,
  Stöbern, Updates; BepInEx-Zips und Backups bekommen die Hygiene-Prüfung auch.
- **Warnungen mit Wahl:** Programme und Skripte (`.exe`, `.bat`, `.ps1`, `.vbs`, `.js`, `.sh`, `.py` …), getarnte
  Programme (eine `.png`, die eigentlich eine `.exe` ist), native DLLs und DLLs ganz ohne BepInEx-Bezug bringen einen
  Dialog: „Trotzdem installieren“ oder „Nicht installieren“ (Standard). Abgebrochenes steht unter „Downloads“ als
  abgebrochen. Hingenommene Warnungen stehen in `state.json` und im Log.
- **Ehrliche Texte:** Jede Warnung und `paramod scan` sagen klar, dass „nichts gefunden“ nicht „sicher“ heißt.
- **CLI:** `paramod scan <Datei/Ordner>` prüft, ohne zu installieren. `paramod install` fragt im Terminal nach,
  `--allow-suspicious` nimmt Warnungen hin (Gesperrtes bleibt gesperrt). Ohne Terminal (`nxm://` ohne GUI) wird
  abgebrochen und die heruntergeladene Datei genannt.
- Neues Modul `paramod_scan.py` (nur stdlib), Tests in `tests/` (`python3 -m unittest discover -s tests`).
- Doku: [docs/pruefung.md](docs/pruefung.md).

## 0.12.0 (2026-12-14)
Damit Bug-Reports mehr hergeben als „geht nicht“.
- **Logdatei:** `~/.local/state/paramod/paramod.log` (XDG-State), rotiert bei 1 MB, drei alte bleiben. Nur für
  dich lesbar (0600). Protokolliert Start (Version, Python, Distro), Downloads, Installieren, An/Aus, Löschen,
  Loader, Profile, Backups, Reset sowie Fehler der Nexus-, CurseForge- und Steam-Anfragen.
- **Tracebacks:** Unbehandelte Fehler im Hauptthread, in Threads, in Qt-Slots und Tk-Callbacks landen samt
  Traceback im Log, statt in einem stderr, das beim Start über das Menü niemand sieht. Qt-Warnungen auch.
  Segfaults schreibt `faulthandler` nach `crash.log`. Erwartbare Fehler (kein Netz, falscher Key) bekommen nur
  eine Zeile mit Fundstelle, damit das Log nicht in Tracebacks ertrinkt (`PARAMOD_DEBUG=1` zeigt alles).
- **Echte Bugs** zeigen in der Oberfläche einen eigenen Dialog mit Log-Pfad und den Knöpfen
  „Fehlerbericht kopieren“ und „Fehler melden“.
- **Einstellungen → Fehlersuche:** Log öffnen, Log-Ordner öffnen, Fehlerbericht kopieren, Fehler melden
  (kopiert den Bericht und öffnet ein neues GitHub-Issue).
- **CLI:** `paramod log` (`-n`, `--report`, `--open`, `--path`), `paramod where` zeigt die Logdatei.
  Bei einem echten Bug sagt die CLI, wo das Log liegt.
- **Keine Secrets im Log:** Nexus- und CurseForge-Keys, nxm-Schlüssel, Query-Parameter von Links (signierte
  CDN-Links), alles nach `apikey`/`token`/`Authorization` und der Home-Pfad werden geschwärzt. Befehle werden
  ohne Argumente geloggt (`paramod nexus key <KEY>` landet nicht im Log).
- Das alte `nxm.log` geht im neuen Log auf und wird einmalig als `nxm-alt.log` daneben gelegt.
- Neues Modul `paramod_log.py` (nur stdlib).

## 0.11.1 (2026-12-14)
Nexus-Anfragen noch sparsamer, bevor paramod öffentlich vorgestellt wird.
- Update-Prüfung merkt sich laut `updated.json` unveränderte Mods als geprüft. Vorher rutschten sie nach
  einem Monat aus dem Fenster, und jede Prüfung fragte wieder `files.json` für jede einzelne Mod ab.
- `updated.json` mit dem kleinsten passenden Zeitraum (`1d`, `1w`, `1m`) statt immer einem Monat.
- Nach einem 429 (oder wenn Tages- und Stundenkontingent auf 0 stehen) fragt paramod bis zum Reset
  (`Retry-After` bzw. `X-RL-Hourly-Reset`) gar nicht mehr, statt weiter gegen die Wand zu laufen.
- Geprüft: Alle Nexus-Anfragen (v1 und GraphQL v2) schicken `Application-Name`, `Application-Version`
  und einen User-Agent mit Version und Repo-Link.

## 0.11.0 (2026-12-14)
Für alle, die mehr als ein Mod-Set haben. Oder neue Mods erst mal in Quarantäne testen wollen.
- **Profile:** Hauptprofil plus beliebig viele eigene. Umschalter oben rechts, „⋯“ daneben zum Anlegen
  (leer oder als Kopie des aktiven), Duplizieren, Umbenennen und Löschen. Hauptprofil bleibt immer.
- **Ohne Datenverlust:** Jede Mod liegt nur einmal auf der Platte, ein Profil merkt sich nur, was an ist.
  Wechseln = deaktivieren bzw. aktivieren wie gewohnt (Parkplatz), auch für Script- und Framework-Mods.
  Updates gelten für alle Profile, ein neuer Ordnername nach einem Update wird in allen Profilen nachgezogen.
- Neue Mods sind nur im aktiven Profil an. Workshop-Mods und BepInEx gelten für alle Profile.
- Wechsel wird verweigert, solange Paralives läuft. Löschen einer Mod sagt dazu, dass es alle Profile trifft.
- Profile wandern mit ins **Backup** (Einspielen ergänzt nur fehlende).
- CLI: `paramod profile list|create|switch|rename|duplicate|delete`.
- Neues Modul `paramod_profiles.py`.

## 0.10.0 (2026-12-13)
Für Konflikte, die man kennt und mit denen man leben kann.
- **Konflikte ignorieren:** Jede Karte im Konflikte-Reiter hat einen Knopf „Ignorieren“. Das Problem
  verschwindet aus der Liste, zählt nicht mehr im Reiter und die Mod verliert ihr „!“.
- **„Ignorierte anzeigen“** (erscheint, sobald etwas ignoriert ist) zeigt sie gestrichelt wieder an, mit
  „Nicht mehr ignorieren“ zum Zurückholen.
- **Kommt wieder, wenn's sich ändert:** Gemerkt wird ein Fingerabdruck aus Art des Problems, betroffener
  Datei/Kennung und Inhalt der beteiligten Mods (Dateinamen, Größen, Version). Mod-Update, eine andere
  doppelte DLL, eine neue Update-Version oder neue Fehler im BepInEx-Log = neuer Abdruck = wieder sichtbar.
- Gespeichert in `~/.local/share/paramod/state.json` (`ignored_problems`), wandert mit ins **Backup** und wird
  beim Einspielen übernommen. Einträge, deren Mods es nicht mehr gibt, räumt paramod selbst weg.
- CLI: `paramod check` lässt ignorierte weg und sagt, wie viele, `--all` zeigt sie mit `[IGN]`,
  `--unignore-all` holt alle zurück.

## 0.9.0 (2026-12-13)
- **Drag & Drop:** Zips, `.paralives`-Dateien, `.dll`s und Mod-Ordner aufs Fenster ziehen = installieren,
  genau wie „＋ Mod installieren“ (Warteschlange, Überschreiben-Nachfrage). Mehrere auf einmal gehen.
  Was paramod nicht kann (Rar, 7z …), steht als Fehler unter „Downloads“.
- **Mod-Details im Stöbern:** Doppelklick (oder „Beschreibung und Dateien“) zeigt die volle Beschreibung
  (Nexus-BBCode und CurseForge-HTML werden zu lesbarem Text mit Überschriften, Listen, Links und Bildern;
  Skripte, iframes und Nicht-http-Links fliegen raus) und die Dateiliste mit Art, Version, Größe und Datum.
  Gewünschte Datei/Version auswählen und installieren. Ohne Nexus Premium öffnet sich genau diese Datei auf
  Nexus („Mod Manager Download“), bei CurseForge gilt weiter `allowModDistribution`.
- Neues Modul `paramod_details.py` (Nexus GraphQL `legacyModsByDomain` + `modFiles`, mit Key Rückfall auf v1).

## 0.8.1 (2026-12-13)
- Anzeigename **ParaMod** (Fenster, Kopf, Startmenü). Befehl, Paket und Ordner heißen weiter `paramod`.
- Tab-Leiste sitzt jetzt exakt in der Mitte, „Paralives Mod Manager · Version“ steht unten rechts.

## 0.8.0 (2026-12-13)
Einheitlicher Glas-Look und ein großer roter Knopf für Tage, an denen nichts mehr geht.
- **Alles zurücksetzen** unter Einstellungen: löscht auf Wunsch alle Mods (auch deaktivierte), alle
  Script-Mods samt BepInEx-Ordner, Doorstop-Dateien und Configuration Manager sowie Caches (Unity-Cache
  im Proton-Prefix, Cache-Ordner neben den Mods, Steams Shader-Cache, paramods Downloads und
  Vorschaubilder). Vorher steht jede Datei in einer Liste, ein Backup der Mods wird angeboten, und
  gelöscht wird erst nach Eintippen von „LÖSCHEN“. Spielstände/Optionen/Premades, Workshop-Abos, das
  Spiel selbst, API-Keys und Einstellungen bleiben immer. Läuft Paralives noch, passiert gar nichts.
  Auch per `paramod reset` (zeigt nur an) bzw. `paramod reset --yes [--backup datei.zip] [--only …]`.
- **„＋ Mod installieren“** sitzt jetzt in der Mods-Werkzeugleiste und sieht aus wie der Rest. Neu: `Strg+O`.
- **Primär-Knöpfe** (Speichern, Prüfen & speichern, Installieren, Suchen, Über Nexus laden …) sind jetzt
  milchiges Glas mit leichtem Blaustich statt knallblauer Pillen. Gefährliche Knöpfe sind rot getöntes Glas.
- **Kein Schattenrand mehr** an den unteren runden Ecken der Glasflächen: der Schlagschatten wurde vom
  Layout abgeschnitten und sah schmutzig aus, er ist weg.

## 0.7.0 (2026-12-13)
Der Mods-Tab ist erwachsen geworden (also: etwas weniger chaotisch).
- **Suche** über Name, eigenen Namen, Nexus-/CurseForge-Titel und Autor. `Strg+F` springt hin.
- **Liste oder Kacheln** umschaltbar, die Wahl bleibt gespeichert. Jede Mod hat jetzt einen eigenen
  An/Aus-Schalter und zeigt ihre Größe.
- **Auswählen:** mehrere Mods anhaken (oder wie gehabt mit Strg/Shift), unten „Alle“, Aktivieren,
  Deaktivieren, Löschen.
- **Umbenennen** (F2, Rechtsklick oder Detailbereich): nur der Anzeigename ändert sich. Ordner, Datei und
  Nexus-/CurseForge-Verknüpfung bleiben, Updates finden die Mod weiter; ein Update unter neuem
  Ordnernamen nimmt den Namen mit.
- **Im Ordner anzeigen:** öffnet den Dateimanager mit der Mod markiert (Freedesktop-`ShowItems`, sonst
  den Elternordner). „Ordner öffnen“ gibt's weiterhin.
- **Backup:** Export als Zip mit allen Mods (an und aus), eigenen Namen und Quelle (Nexus-/CurseForge-IDs,
  Version), Import mit Wahl „vorhandene behalten“ oder „überschreiben“. Workshop-Mods und Spielstände
  bleiben draußen. Auch per `paramod backup export/import`.
- **Konflikte-Reiter:** doppelte Mods, Script-Mods ohne BepInEx, fehlende Steam-Startoption, leere oder
  doppelt verschachtelte Ordner, gleiche DLL in mehreren Plugins, Framework-Mods, die sich Dateien
  überschreiben, verfügbare Updates und Fehler aus dem BepInEx-Log. Darunter steht ehrlich, was paramod
  nicht erkennen kann. Betroffene Mods tragen ein „!“. Auch per `paramod check`.

## 0.6.1 (2026-12-12)
- Nach einem Update holt der Start nicht mehr die noch laufende alte Version nach vorn: die alte Oberfläche macht Platz, `install.sh` beendet sie.

## 0.6.0 (2026-12-12)
- Neuer Tab **Downloads**: was gerade lädt oder installiert wird, was in der Warteschlange steht, was fertig ist und was schiefging. Alle Installationen laufen über diese Warteschlange; Fehler stehen in der Liste statt als Popup.
- **Englisch**: paramod spricht Deutsch oder Englisch (Oberfläche, Tkinter, Kommandozeile, Fehlermeldungen). Automatisch nach Systemsprache, unbekannt = Englisch, umschaltbar unter Einstellungen → „Sprache / Language“.
- `paramod search --sort` nimmt `popular/downloads/new/updated/name` (alte deutsche Werte gehen weiter).

## 0.5.3 (2026-12-12)
- Nexus-Links mit Leerzeichen im Dateinamen laden wieder.
- Fehler beim `nxm://`-Download landen immer in `~/.local/share/paramod/nxm.log`.

## 0.5.2 (2026-12-12)
- `nxm://`-Klicks gehen an eine schon laufende Oberfläche und landen dort in einer Warteschlange.
- Spielinhalte, die Paralives selbst als `*.mod`-Ordner anlegt (`Local.mod`, `MyOptions.mod` …), werden ausgeblendet.
- Hinweis, dass der Nexus-Knopf „Vortex“ bzw. „Mod Manager Download“ heißt.

## 0.5.1 (2026-12-12)
- Entfernen und Deaktivieren erwischen BepInEx-Plugins und -Configs wirklich.
- Dropdowns und Menüs im Glas-Look.

## 0.5.0 (2026-12-12)
- Neuer Tab **Stöbern**: Mods von Nexus Mods (GraphQL-API v2) und CurseForge direkt in paramod suchen.
- Echte Nexus-Kategorien für Paralives, Kategorie-Filter repariert.
- CurseForge-Downloads nur noch von CurseForge-eigenen Hosts, Autorensperre (`allowModDistribution`) wird respektiert.

## 0.4.0 (2026-12-12)
- Qt-Oberfläche (PySide6) mit Glas-Look und Vorschaubild pro Mod. Tkinter bleibt als Notlösung.

## 0.3.0 (2026-12-12)
- Nexus-Mods-Anbindung: API-Key, `nxm://`-Handler, Update-Prüfung, Erkennung per MD5.
- Steam-Workshop-Abos mit Titel, Abo kündigen über den Steam-Client.
- KI-Hinweis im README.

## 0.2.0 (2026-12-12)
- Grafische Oberfläche (Tkinter), `install.sh` und Menüeintrag.
- BepInEx 5 und Configuration Manager automatisch von GitHub installieren.

## 0.1.0 (2026-12-12)
- Erster Prototyp: Pfade finden, Mods installieren, auflisten, an/aus schalten, entfernen.
- MIT-Lizenz.
