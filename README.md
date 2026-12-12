# Paralives Mod Manager für Linux (`paramod`)

> **English summary:** `paramod` is an open-source, Linux-first mod manager for
> [Paralives](https://store.steampowered.com/app/1118520/Paralives/) running via Steam/Proton.
> It finds the game's mod folder inside the Proton prefix, installs/enables/disables/removes mods,
> installs BepInEx 5 and the BepInEx Configuration Manager straight from their official GitHub releases
> (pulled in automatically when a script mod needs them), comes with a simple GUI (Tkinter),
> and (planned) checks for mod updates via the official **Nexus Mods** and **CurseForge** APIs.
> No scraping, no redistribution of mod files: downloads always come from the original source.
> Unofficial community project, not affiliated with Paralives Studio, Nexus Mods or CurseForge/Overwolf.

Paralives läuft unter Linux nur über Proton, und die Mods liegen irgendwo tief im Wine-Prefix.
`paramod` nimmt dir die Sucherei ab: mit schlichter Oberfläche oder von der Kommandozeile aus.

**Status:** früher Prototyp. Python 3.9+, keine pip-Abhängigkeiten.

![Mods](docs/screenshot-mods.png)

## Installation

```bash
git clone https://github.com/PcHockerTV/Paralives-Mod-Manager-Linux.git
cd Paralives-Mod-Manager-Linux
./install.sh          # legt 'paramod' in ~/.local/bin und einen Eintrag ins Anwendungsmenü
paramod gui
```

Die GUI braucht Tkinter. Ist meistens dabei, sonst:
`sudo apt install python3-tk` (Debian/Ubuntu/Mint), `sudo dnf install python3-tkinter` (Fedora),
`sudo pacman -S tk` (Arch/Manjaro). Ohne Installation geht auch `./paramod_gui.py` direkt aus dem Ordner.
Entfernen: `./install.sh --remove`.

## Oberfläche
- **Mods:** Liste aller Mods, Script-Mods und Workshop-Inhalte. Doppelklick schaltet an/aus,
  „Mod installieren“ nimmt Zip, Ordner, `.paralives` oder `.dll`.
- **Loader:** BepInEx und Configuration Manager mit einem Klick installieren/aktualisieren/entfernen
  („Alles Empfohlene installieren“), dazu ein Check, ob die Steam-Startoption gesetzt ist (mit Kopier-Knopf).
- **Einstellungen:** Pfade überschreiben, falls die Erkennung danebenliegt.

![Loader](docs/screenshot-loader.png)

## Kommandozeile

```bash
paramod where                         # erkannte Pfade anzeigen
paramod install ~/Downloads/mod.zip   # .zip, Ordner, .paralives oder .dll
paramod list
paramod disable MeinMod
paramod enable MeinMod
paramod remove MeinMod
paramod loader status                 # Loader + Steam-Startoption prüfen
paramod loader install all            # alles Empfohlene, was fehlt
paramod loader install bepinex        # neueste BepInEx-5-Version von GitHub
paramod loader install configmanager  # Configuration Manager (zieht BepInEx mit)
paramod loader uninstall bepinex      # nur Loader-Dateien, Plugins/Configs bleiben
paramod --mods-dir /pfad/zu/Mods list # Auto-Erkennung überschreiben (auch --game-dir)
```

## BepInEx, Abhängigkeiten und Script-Mods
Script-Mods (z. B. Construction Tools, ParaScript, The Traits Project) laufen über
**BepInEx 5 (Unity Mono, Windows x64)**. Das ist auch die einzige Abhängigkeit, die praktisch jede
Paralives-Script-Mod auf Nexus verlangt. paramod lädt automatisch mit:

| Abhängigkeit | Quelle | Lizenz | Wann |
|---|---|---|---|
| BepInEx 5 | [GitHub-Releases](https://github.com/BepInEx/BepInEx/releases) | MIT | automatisch, sobald ein Script-Mod installiert wird |
| Configuration Manager | [GitHub-Releases](https://github.com/BepInEx/BepInEx.ConfigurationManager/releases) | LGPL-3.0 | empfohlen, Einstellungsmenü im Spiel (F1) |

Weil Paralives unter Proton läuft, nimmt paramod die Windows-Variante von BepInEx, nicht die Linux-Variante.
Mod-spezifische Abhängigkeiten von Nexus (z. B. NeonJay MasterCore) installierst du vorerst wie eine
normale Mod per Zip. Automatisch geht das erst mit dem Nexus-Download über `nxm://`.

Unter Proton musst du einmal die Startoption setzen (Steam → Paralives → Eigenschaften → Startoptionen):

```
WINEDLLOVERRIDES="winhttp=n,b" %command%
```

paramod prüft, ob sie gesetzt ist, ändert Steams Config aber absichtlich nicht selbst.

Beim Installieren erkennt paramod, was in einer Zip steckt:
- bringt einen eigenen `BepInEx/`-Ordner mit → **Framework**, wird in den Spielordner gemerged und kann
  sauber wieder entfernt werden (paramod merkt sich jede Datei),
- enthält `.dll`-Dateien → **Script-Mod**, landet in `BepInEx/plugins/<Name>`,
- sonst → normale **Mod** im Mods-Ordner.

## Was es kann
- Findet Steam (nativ, Flatpak, Snap) plus Zusatzbibliotheken aus `libraryfolders.vdf`.
- Sucht dort den Proton-Prefix `compatdata/1118520/...` und nimmt den Mods-Ordner darin.
- Installiert Mods aus Zips: blockiert Pfade außerhalb des Ziels und entpackt nicht doppelt verschachtelt.
- Deaktivieren verschiebt den Mod nach `~/.local/share/paramod/disabled/`. Das Spiel sieht ihn dann nicht mehr.
- Zeigt auch Mods an, die nicht über paramod gekommen sind (Workshop oder manuell installiert).

## Geplant: automatische Mod-Updates
Die meisten Paralives-Mods kommen von **Nexus Mods** und **CurseForge**. Deshalb soll `paramod` beide abdecken:

| Quelle | Wie | Status |
|---|---|---|
| CurseForge | Offizielle CurseForge-API (API-Key), Fingerprint-Abgleich für bereits installierte Mods, Update-Prüfung pro Mod | geplant, API-Key beantragt |
| Nexus Mods | Offizielle Nexus-API (`updated.json` / `files.json`), Downloads über den `nxm://`-Link der Mod-Seite (funktioniert ohne Premium) | geplant |
| Steam Workshop | nur anzeigen, Steam aktualisiert selbst | drin |

Grundsätze:
- Nur offizielle APIs, kein Scraping.
- Mods werden nicht weiterverteilt. Dateien kommen immer direkt von der Originalquelle, Autoren behalten ihre Downloads.
- API-Keys liegen lokal beim Nutzer und landen nie im Repo.

## Annahmen (bitte prüfen)
1. Steam-AppID **1118520**, und das Spiel läuft über **Proton** (laut Steam-Deck-Berichten, nicht offiziell).
2. Mods-Ordner im Prefix: `drive_c/users/steamuser/AppData/LocalLow/Paralives/Paralives`, so steht es im Steam-Forum. Gibt es nur `.../Paralives/Mods` (laut einem Community-Guide), wird der genommen.
3. Eine Mod ist ein `<Name>.mod`-Ordner direkt im Mods-Ordner. Beim Installieren hängt paramod `.mod` an, außer du gibst `--keep-name` an.
4. Workshop-Mods (`steamapps/workshop/content/1118520`) zeigt `list` nur an, verwaltet werden sie von Steam.
5. Der Spielordner wird über `steamapps/appmanifest_1118520.acf` gefunden (Fallback `steamapps/common/Paralives`).
6. Der Configuration Manager wurde noch nicht im echten Spiel getestet.

## Noch nicht drin
- Automatische Updates (das Feld `update_url` wird schon gespeichert, der Knopf in der GUI ist schon da, macht aber noch nichts).
- Drag & Drop in die GUI (Tkinter kann das nicht ohne Zusatzpaket).

## Mitmachen
Bugs, falsche Pfade, kaputte Mods: bitte als [Issue](https://github.com/PcHockerTV/Paralives-Mod-Manager-Linux/issues) melden.

## Lizenz
[MIT](LICENSE)

## Hinweis
Inoffizielles Community-Projekt. Nicht verbunden mit Paralives Studio, Nexus Mods oder CurseForge/Overwolf.
Alle Marken gehören ihren jeweiligen Eigentümern.
