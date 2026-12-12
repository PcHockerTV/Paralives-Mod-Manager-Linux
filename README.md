# Paralives Mod Manager für Linux (`paramod`)

> **English summary:** `paramod` is an open-source, Linux-first mod manager for
> [Paralives](https://store.steampowered.com/app/1118520/Paralives/) running via Steam/Proton.
> It finds the game's mod folder inside the Proton prefix, installs/enables/disables/removes mods,
> and (planned) checks for mod updates via the official **Nexus Mods** and **CurseForge** APIs.
> No scraping, no redistribution of mod files: downloads always come from the original source.
> Unofficial community project, not affiliated with Paralives Studio, Nexus Mods or CurseForge/Overwolf.

Paralives läuft unter Linux nur über Proton, und die Mods liegen irgendwo tief im Wine-Prefix.
`paramod` nimmt dir die Sucherei ab und verwaltet die Mods von der Kommandozeile aus.

**Status:** früher Prototyp. Eine Datei, Python 3.9+, keine Abhängigkeiten.

## Schnellstart

```bash
git clone https://github.com/PcHockerTV/Paralives-Mod-Manager-Linux.git
cd Paralives-Mod-Manager-Linux
chmod +x paramod.py

./paramod.py where                         # erkannte Pfade anzeigen
./paramod.py install ~/Downloads/mod.zip   # .zip, Ordner oder .paralives
./paramod.py list
./paramod.py disable MeinMod
./paramod.py enable MeinMod
./paramod.py remove MeinMod
./paramod.py --mods-dir /pfad/zu/Mods list # Auto-Erkennung überschreiben
```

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
5. Script-Mods über BepInEx (`<Spielordner>/BepInEx/plugins`) werden noch nicht unterstützt.

## Noch nicht drin
- Automatische Updates (das Feld `update_url` wird schon gespeichert, macht aber noch nichts).
- GUI.

## Mitmachen
Bugs, falsche Pfade, kaputte Mods: bitte als [Issue](https://github.com/PcHockerTV/Paralives-Mod-Manager-Linux/issues) melden.

## Lizenz
[MIT](LICENSE)

## Hinweis
Inoffizielles Community-Projekt. Nicht verbunden mit Paralives Studio, Nexus Mods oder CurseForge/Overwolf.
Alle Marken gehören ihren jeweiligen Eigentümern.
