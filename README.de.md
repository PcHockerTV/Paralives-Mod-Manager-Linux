# Paralives Mod Manager für Linux (`paramod`)

[![English](https://img.shields.io/badge/lang-English-lightgrey)](README.md) [![Deutsch](https://img.shields.io/badge/Sprache-Deutsch-blue)](README.de.md)

> **Hinweis: Dieses Projekt wurde mit KI erstellt.** Code und Doku sind größtenteils von Claude
> (KI-Modell von Anthropic) geschrieben, im Auftrag und unter Aufsicht des Maintainers.
> Ja, wirklich. Bitte Fehler melden, statt still zu leiden.

Paralives läuft unter Linux nur über Proton, und die Mods liegen irgendwo tief im Wine-Prefix.
`paramod` nimmt dir die Sucherei ab: mit Glas-Oberfläche oder von der Kommandozeile aus.
Open Source, für Linux gebaut, für [Paralives](https://store.steampowered.com/app/1118520/Paralives/) über Steam/Proton.

**Fair zu Mod-Autoren:** paramod hostet oder spiegelt nie Mod-Dateien. CurseForge-Dateien kommen nur von
CurseForges eigenen Servern (`api.curseforge.com`, `*.forgecdn.net`) und zählen damit in die Download-Statistik
der Autoren. Jede Mod zeigt ihren Autor und einen Link zur Originalseite. Hat ein Autor Downloads über
Drittanbieter abgeschaltet (`allowModDistribution: false` / keine `downloadUrl`), öffnet paramod nur die
CurseForge-Seite. Keine Werbung, keine Bezahlfunktionen, keine Telemetrie, kein eingebauter Webbrowser,
kein Scraping. Details: [docs/curseforge.md](docs/curseforge.md).

**Status:** früher Prototyp, aktuell v0.12.0 ([Versionsverlauf](CHANGELOG.de.md)). Python 3.9+.

![Mods](docs/screenshot-mods.png)

## Was es kann
- **Findet alles selbst:** Steam (nativ, Flatpak, Snap) samt Zusatzbibliotheken, den Proton-Prefix
  `compatdata/1118520` und darin den Mods-Ordner. Liegt die Erkennung daneben, Pfad in den Einstellungen setzen.
- **Mods verwalten:** installieren aus Zip, Ordner, `.paralives` oder `.dll`, an/aus schalten, entfernen,
  auch viele auf einmal. Suche, Listen- oder Kachelansicht, eigene Anzeigenamen (Updates laufen weiter),
  „Im Ordner anzeigen“. Auch Mods, die nicht über paramod kamen (Workshop, von Hand kopiert), tauchen auf.
- **Prüfung vor dem Installieren:** sperrt Archive, die außerhalb ihres Ordners schreiben wollen (`../`, absolute
  Pfade, Symlinks), und Zip-Bomben. Warnt vor Programmen, Skripten und getarnten Programmen und fragt nach. Kein
  Virenscanner: nichts gefunden heißt nicht sicher. Mehr in [docs/pruefung.md](docs/pruefung.md).
- **Konflikte finden:** doppelte Mods, fehlendes BepInEx, leere/kaputte Ordner, gleiche Dateien in mehreren
  Mods, veraltete Mods, Fehler aus dem BepInEx-Log. Harmloses lässt sich ignorieren (kommt
  wieder, sobald es sich ändert). Und eine ehrliche Liste, was sich nicht erkennen lässt.
- **Profile:** Hauptprofil plus beliebig viele eigene Mod-Sets (z. B. „Test“ für neue Mods), oben rechts
  umschalten. Jede Mod ist nur einmal installiert, das Profil merkt sich nur, was an ist. Nichts wird gelöscht.
- **Backup:** alle Mods samt eigenen Namen, Quelle (Nexus/CurseForge) und Profilen als Zip sichern und wieder einspielen.
- **Alles zurücksetzen** (Einstellungen oder `paramod reset`): Mods, Script-Mods, BepInEx samt Configuration Manager und Caches löschen, um bei null anzufangen. Zeigt vorher die komplette Liste, bietet ein Backup an und lässt Spielstände, Workshop-Abos und API-Keys in Ruhe.
- **Script-Mods & BepInEx:** erkennt Script-Mods und Frameworks, holt BepInEx 5 automatisch (aus den offiziellen GitHub-Releases) dazu und
  installiert auf Wunsch den Configuration Manager. Mehr in [docs/bepinex.md](docs/bepinex.md).
- **Stöbern:** Mods von Nexus Mods und CurseForge direkt in paramod suchen, mit Bildern, Kategorien und
  Sortierung. Installierte Mods sind markiert. Doppelklick zeigt die volle Beschreibung und alle Dateien,
  dort suchst du dir die gewünschte Datei/Version aus.
- **Drag & Drop:** Zips, `.paralives`-Dateien, `.dll`s und Mod-Ordner einfach aufs Fenster ziehen.
- **Nexus-Ein-Klick:** „Mod Manager Download“ auf Nexus klicken, paramod lädt und installiert (`nxm://`-Links unter Linux). Ohne Premium.
- **Steam Workshop:** Abos mit Titel anzeigen, Seite öffnen, Abo über Steam kündigen.
- **Oberfläche:** Qt (PySide6) mit Glas-Look und Vorschaubild pro Mod, alte Tkinter-GUI als Notlösung.
  Siehe [docs/oberflaeche.md](docs/oberflaeche.md).

## Mod-Updates
Die meisten Paralives-Mods kommen von **Nexus Mods** und **CurseForge**, also deckt paramod beide ab.
„Updates prüfen“ in der Oberfläche (oder `paramod nexus check` / `paramod curseforge check`) fragt alle
verknüpften Mods ab, „Update holen“ ersetzt die alte Version (war sie aus, bleibt die neue auch aus).

| Quelle | Wie | Status |
|---|---|---|
| Nexus Mods | Offizielle API (`updated.json` / `files.json`), Download über den `nxm://`-Link der Mod-Seite. Ohne Premium öffnet „Update holen“ die Dateiseite, ein Klick dort reicht. | drin |
| CurseForge | Offizielle API (API-Key): Update-Prüfung mit einer Anfrage für alle über paramod installierten Mods, Download direkt. | drin, wartet auf den API-Key |
| Steam Workshop | Steam aktualisiert selbst, paramod zeigt nur an. | drin |

Grundsätze: nur offizielle APIs, kein Scraping, keine Weiterverteilung von Mod-Dateien. API-Keys liegen
lokal beim Nutzer und landen nie im Repo. Einrichtung: [Nexus Mods](docs/nexus.md), [CurseForge](docs/curseforge.md).

## Installation

**Fertiges Archiv (empfohlen):** unter [Releases](https://github.com/PcHockerTV/Paralives-Mod-Manager-Linux/releases)
die neueste `paramod-<version>.tar.gz` laden, entpacken, installieren. Kein root, kein git.

```bash
curl -LO https://github.com/PcHockerTV/Paralives-Mod-Manager-Linux/releases/download/v0.12.0/paramod-0.12.0.tar.gz
tar xzf paramod-0.12.0.tar.gz
cd paramod-0.12.0
./install.sh          # legt 'paramod' in ~/.local/bin und einen Eintrag ins Anwendungsmenü
paramod gui
```

Aktualisieren: neues Archiv laden und dessen `./install.sh` ausführen. Mods und Einstellungen bleiben.
Versionen unter 1.0 sind als **Pre-Release** markiert, also: funktioniert, kann aber noch beißen.

**Aus dem Quellcode** (für Neugierige und Mitmachende):

```bash
git clone https://github.com/PcHockerTV/Paralives-Mod-Manager-Linux.git
cd Paralives-Mod-Manager-Linux
./install.sh
```

Hier heißt Aktualisieren `git pull && ./install.sh`. `install.sh` kopiert nur, was im Ordner liegt,
ohne `git pull` installierst du also wieder die alte Version.

`install.sh` nimmt PySide6 vom System, wenn es da ist, sonst legt es eine eigene venv an (kein sudo,
ca. 100–200 MB, ja, Qt ist nicht klein). Ohne Qt: `./install.sh --no-qt`. Entfernen: `./install.sh --remove`.

Für Script-Mods einmal in Steam die Startoption setzen (Paralives → Eigenschaften → Startoptionen):

```
WINEDLLOVERRIDES="winhttp=n,b" %command%
```

## Dokumentation
| Thema | Inhalt |
|---|---|
| [Oberfläche](docs/oberflaeche.md) | Tabs, Glas-Look, woher die Vorschaubilder kommen, Screenshots |
| [Kommandozeile](docs/kommandozeile.md) | alle `paramod`-Befehle |
| [Nexus Mods](docs/nexus.md) | API-Key, `nxm://`-Links, Updates ohne Premium, Stöbern |
| [CurseForge](docs/curseforge.md) | API-Key, Downloads, Regeln zugunsten der Mod-Autoren |
| [Steam Workshop](docs/workshop.md) | was geht, was nicht, und warum |
| [Prüfung vor dem Installieren](docs/pruefung.md) | was gesperrt wird, was warnt, was die Prüfung nicht kann |
| [BepInEx & Script-Mods](docs/bepinex.md) | Loader, Abhängigkeiten, wie paramod Zips einsortiert |
| [Annahmen & offene Punkte](docs/annahmen.md) | was noch ungetestet ist, was noch fehlt |
| [Versionsverlauf](CHANGELOG.de.md) | was sich wann geändert hat |
| [Release bauen](docs/release.md) | wie ein neues Release entsteht (Tag → Archiv → GitHub-Release) |

## Mitmachen
Bugs, falsche Pfade, kaputte Mods: bitte als [Issue](https://github.com/PcHockerTV/Paralives-Mod-Manager-Linux/issues) melden.
Am schnellsten geht's mit dem Fehlerbericht: in der Oberfläche **Einstellungen → Fehlersuche → „Fehler melden“**
(kopiert den Bericht und öffnet GitHub), auf der Kommandozeile `paramod log --report`. Der Bericht enthält
Version, System und das Ende der Logdatei (`~/.local/state/paramod/paramod.log`). API-Keys, Link-Schlüssel
und dein Home-Pfad sind geschwärzt. Das Log bleibt auf deinem Rechner, paramod schickt nichts von selbst weg.

## Lizenz
[MIT](LICENSE)

## Hinweis
Inoffizielles Community-Projekt. Nicht verbunden mit Paralives Studio, Nexus Mods oder CurseForge/Overwolf.
Alle Marken gehören ihren jeweiligen Eigentümern.
