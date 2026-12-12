# Paralives Mod Manager für Linux (`paramod`)

> **English summary:** `paramod` is an open-source, Linux-first mod manager for
> [Paralives](https://store.steampowered.com/app/1118520/Paralives/) running via Steam/Proton.
> It finds the game's mod folder inside the Proton prefix, installs/enables/disables/removes mods,
> installs BepInEx 5 and the BepInEx Configuration Manager straight from their official GitHub releases
> (pulled in automatically when a script mod needs them), comes with a Qt GUI (PySide6) in a frosted-glass
> style with mod preview images (falls back to a plain Tkinter GUI),
> checks for mod updates via the official **Nexus Mods** API (free personal API key, no Premium needed)
> and handles Nexus "Vortex" / "Mod Manager Download" (`nxm://`) links on Linux. A built-in **browse** tab searches
> Paralives mods on Nexus Mods (GraphQL API v2) and CurseForge (official API, enabled once an API key is set)
> with images, categories and sorting. No embedded web browser.
> Steam Workshop subscriptions are shown with their titles; unsubscribing opens the item in the Steam client.
> No scraping, no redistribution of mod files: downloads always come from the original source.
> CurseForge files are fetched only from CurseForge's own servers (`api.curseforge.com`, `*.forgecdn.net`),
> so they count towards the authors' download stats. Every mod shows its author and a link to the original
> page. If an author disabled third-party downloads (`allowModDistribution: false` / no `downloadUrl`),
> paramod only opens the CurseForge page. No ads, no paid features, no telemetry.
> Unofficial community project, not affiliated with Paralives Studio, Nexus Mods or CurseForge/Overwolf.
>
> **AI notice:** This project was created with AI assistance. Most of the code and documentation was
> written by Claude (Anthropic's AI model) under the direction of and reviewed by the maintainer.
> Please report anything that looks wrong.

> **Hinweis: Dieses Projekt wurde mit KI erstellt.** Code und Doku sind größtenteils von Claude
> (KI-Modell von Anthropic) geschrieben, im Auftrag und unter Aufsicht des Maintainers.
> Ja, wirklich. Bitte Fehler melden, statt still zu leiden.

Paralives läuft unter Linux nur über Proton, und die Mods liegen irgendwo tief im Wine-Prefix.
`paramod` nimmt dir die Sucherei ab: mit schlichter Oberfläche oder von der Kommandozeile aus.

**Status:** früher Prototyp. Python 3.9+. Der Kern braucht nur die Standardbibliothek, die schicke
Oberfläche braucht PySide6 (holt `install.sh` automatisch).

![Mods](docs/screenshot-mods.png)

## Installation

```bash
git clone https://github.com/PcHockerTV/Paralives-Mod-Manager-Linux.git
cd Paralives-Mod-Manager-Linux
./install.sh          # legt 'paramod' in ~/.local/bin und einen Eintrag ins Anwendungsmenü
paramod gui
```

Die Oberfläche läuft mit **Qt (PySide6)**. `install.sh` nimmt PySide6 vom System, wenn es da ist
(`python3-pyside6.qtwidgets` auf Debian 13/neueren Ubuntus, `python3-pyside6` auf Fedora, `pyside6` auf
Arch/SteamOS), sonst legt es eine eigene venv unter `~/.local/share/paramod/app/venv` an (kein sudo,
ca. 100–200 MB, ja, Qt ist nicht klein). Ohne Qt: `./install.sh --no-qt`, dann startet die alte, schlichte
Tkinter-GUI (`paramod gui --tk` erzwingt sie auch). Entfernen: `./install.sh --remove`.

## Oberfläche
Glas-Optik im Stil von „Liquid Glass“ (nur der Stil, keine Apple-Grafiken): milchige, abgerundete Flächen
über einem weichgezeichneten Farbverlauf. Die Unschärfe rechnet paramod selbst, sieht also überall gleich aus.
Wer will, schaltet unter Einstellungen → Aussehen „Echter Durchblick“ ein: dann scheint der Desktop durch,
unscharf aber nur, wenn der Compositor das kann (KDE unter X11 ja, GNOME nein).

- **Mods:** Liste aller Mods, Script-Mods und Workshop-Abos (mit Titel) mit **Vorschaubild**, rechts ein
  Detailbereich mit großem Bild. Doppelklick schaltet an/aus,
  „Mod installieren“ nimmt Zip, Ordner, `.paralives` oder `.dll`. Rechtsklick: Nexus-Seite, mit Nexus
  verknüpfen, Update holen, bei Workshop-Mods „Abo kündigen“. „Updates prüfen“ fragt Nexus und CurseForge.
- **Stöbern:** Mods von Nexus Mods und CurseForge direkt in paramod suchen, mit Bildern, Kategorien und
  Sortierung (beliebt, Downloads, neu, aktualisiert, Name). Rechts Details, darunter „Installieren“ bzw.
  „Über Nexus laden“ und „Seite öffnen“. Bereits installierte Mods sind markiert. Siehe [Stöbern](#stöbern).
- **Loader:** BepInEx und Configuration Manager mit einem Klick installieren/aktualisieren/entfernen
  („Alles Empfohlene installieren“), dazu ein Check, ob die Steam-Startoption gesetzt ist (mit Kopier-Knopf).
- **Einstellungen:** Pfade überschreiben, falls die Erkennung danebenliegt. Nexus- und CurseForge-API-Key
  eintragen und paramod als Öffner für `nxm://`-Links eintragen.

### Vorschaubilder
Woher, in dieser Reihenfolge:
1. **Lokal** aus dem Mod-Ordner: `preview.*`, `thumbnail.*`, `icon.*`, `cover.*`, `banner.*` … (PNG, JPG,
   GIF, WebP, bis zwei Ordner tief), sonst das erstbeste Bild. Eigenes Bild gewünscht? `preview.png` reinlegen.
2. **Nexus:** das Titelbild der Mod (`picture_url`), braucht den API-Key, wird einmal geholt und gemerkt.
3. **Steam Workshop:** das Vorschaubild des Items (öffentliche Steam-API, kommt mit dem Titel in einer Anfrage).
4. **CurseForge:** das Logo der Mod, gemerkt beim Installieren (keine Extra-Anfrage).

Kein Bild? Dann gibt's eine Farbfläche mit Anfangsbuchstaben. Heruntergeladene Bilder liegen in
`~/.cache/paramod/previews`. Rechtsklick → „Vorschaubild neu suchen“ holt es erneut.

![Stöbern (Beispieldaten)](docs/screenshot-browse.png)

![Einstellungen](docs/screenshot-nexus.png)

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

paramod nexus key <KEY>               # Nexus-API-Key prüfen und speichern (ohne Argument: Status)
paramod nexus register                # paramod als nxm://-Handler eintragen
paramod nexus check                   # Updates suchen
paramod nexus update CozyKitchen.mod  # Update holen (ohne Premium: öffnet die Dateiseite)
paramod nexus link MeinMod https://www.nexusmods.com/paralives/mods/123
paramod nexus identify                # manuell installierte Nexus-Zips per MD5 erkennen
paramod search kitchen                # Nexus durchsuchen (--source curseforge, --sort Downloads, --page 2)
paramod curseforge key <KEY>          # CurseForge-API-Key prüfen und speichern
paramod curseforge install <ID>       # CurseForge-Mod per ID installieren
paramod curseforge check              # CurseForge-Updates suchen (eine Anfrage für alle)
paramod curseforge update <Name>      # Update holen
paramod workshop list                 # Workshop-Abos mit Titel
paramod workshop unsubscribe <ID>     # Workshop-Seite im Steam-Client öffnen, dort kündigen
```

## Nexus Mods (ohne Premium)
1. Kostenlosen persönlichen API-Key holen: <https://next.nexusmods.com/settings/api-keys>
   (unten bei „Personal API Key“). In paramod unter **Einstellungen → Nexus Mods** eintragen,
   oder `paramod nexus key <KEY>`. Er landet nur in `~/.local/share/paramod/nexus.json` (Rechte 600),
   nie im Repo. Alternativ Umgebungsvariable `PARAMOD_NEXUS_KEY`.
2. paramod als Öffner für `nxm://` eintragen (macht `install.sh` automatisch, wenn noch kein anderes
   Programm zuständig ist; sonst Knopf in den Einstellungen oder `paramod nexus register`).
3. Auf Nexus bei einer Paralives-Mod auf **„Vortex“** klicken (in der Dateiliste heißt der Knopf
   **„Mod Manager Download“**; Vortex selbst brauchst du nicht). Der Browser übergibt den Link,
   paramod lädt die Datei über die offizielle API, installiert sie und merkt sich Mod- und Datei-ID.
   Läuft die paramod-Oberfläche schon, landet jeder weitere Klick dort in einer Warteschlange (mit
   Fortschritt und Fehlermeldungen im Fenster). Ohne offene Oberfläche installiert `paramod nxm` direkt
   und meldet sich per Desktop-Benachrichtigung; Protokoll in `~/.local/share/paramod/nxm.log`.
4. **Updates prüfen** prüft alle verknüpften Mods. Sparsam: erst eine Anfrage `updated.json` für das
   ganze Spiel, dann `files.json` nur für Mods, die sich seitdem geändert haben. Nexus erlaubt
   20.000 Anfragen pro Tag, das reicht für ein paar Mods. Großzügig geschätzt.
5. **Update holen** öffnet ohne Premium die Dateiseite: dort wieder „Vortex“ bzw. „Mod Manager Download“ klicken,
   paramod ersetzt die alte Version (war sie aus, bleibt die neue auch aus). Mit Premium lädt paramod direkt.

Schon vorhandene Nexus-Mods: Wenn paramod die Original-Zip kennt (über paramod installiert), erkennt es sie
per MD5 automatisch beim Installieren bzw. bei der Update-Suche. Sonst Rechtsklick → „Mit Nexus verknüpfen“.
Dann ist die installierte Version unbekannt und die erste Prüfung meldet im Zweifel ein Update.

Spielinhalte, die Paralives selbst als `*.mod`-Ordner neben die Mods legt (`Local.mod`, `MyOptions.mod`,
`MySavedGames.mod`, `MyPremade….mod`), blendet paramod aus und fasst sie nie an.

## Stöbern
Kein eingebetteter Browser, sondern eine echte Liste über die offiziellen Schnittstellen. Beide Seiten
erlauben das, Webseiten auslesen dagegen nicht (bei CurseForge ausdrücklich verboten).

**Nexus Mods** (GraphQL-API v2, `api.nexusmods.com/v2/graphql`): Suche nach Name, Kategorie, Sortierung,
Bilder, Downloads, Endorsements. Der Nexus-Key wird mitgeschickt, wenn er da ist; öffentliche Mod-Daten
sollte Nexus auch ohne liefern. Mods ab 18 sind standardmäßig ausgeblendet (Einstellungen → Nexus Mods).
Installieren: ohne Premium öffnet paramod die Dateiseite, dort „Vortex“ bzw. „Mod Manager Download“ klicken, der
`nxm://`-Handler macht den Rest. Mit Premium lädt paramod die neueste Hauptdatei direkt.

**CurseForge** (offizielle API, `api.curseforge.com`): geht an, sobald unter **Einstellungen → CurseForge**
ein API-Key steht (gibt's nur per Antrag bei CurseForge for Studios), alternativ `PARAMOD_CURSEFORGE_KEY`.
Der Key liegt nur in `~/.local/share/paramod/curseforge.json` (Rechte 600). paramod sucht die Paralives-ID
einmal über `/v1/games` und merkt sie sich (`PARAMOD_CURSEFORGE_GAME_ID` überschreibt). Installieren lädt die
neueste Release-Datei direkt; seit 16.07.2026 will auch der Download-Server `edge.forgecdn.net` den Key, den
schickt paramod nur an CurseForge-eigene Hosts. Hat der Autor Downloads außerhalb von CurseForge verboten
(`allowModDistribution = false`, bzw. die API liefert keinen `downloadUrl`), öffnet paramod nur die Seite,
ohne Umweg über andere Endpunkte. Updates: eine Anfrage für alle installierten CurseForge-Mods.

Fair zu den Mod-Autoren (gilt so auch im CurseForge-API-Antrag):
- paramod re-hostet und spiegelt keine Dateien. Downloads kommen nur per `https` direkt von CurseForge
  (`api.curseforge.com`, `*.forgecdn.net`), jeder andere Host wird abgelehnt. So zählen sie in die
  Download-Statistik und Belohnungen der Autoren.
- Zu jeder CurseForge-Mod zeigt paramod Autor und Link zur Original-Seite (Stöbern, Mod-Details, CLI).
- Keine Werbung, keine Bezahlfunktionen, keine Telemetrie. paramod spricht nur mit den Mod-Quellen
  (CurseForge, Nexus, Steam, GitHub für BepInEx) und schickt dort nichts außer den nötigen Anfragen.

Sparsam mit Anfragen: gleiche Suchen werden 5 Minuten gemerkt, Bilder landen im Bilder-Cache, nachgeladen
wird erst beim Runterscrollen (24 pro Seite).

Wichtig für später: Persönliche Nexus-Keys sind laut Nexus nur für Tests und Eigengebrauch gedacht. Wenn
paramod öffentlich viele Nutzer hat, muss es bei Nexus als App registriert werden (dann mit SSO-Login).

## Steam Workshop
Workshop-Abos liegen in `steamapps/workshop/content/1118520/<ID>` und gehören Steam. paramod zeigt sie mit
Titel (öffentliche Steam-Web-API, ohne Key) und kann:
- **Seite öffnen:** Workshop-Seite im Steam-Client.
- **Abo kündigen (= löschen):** öffnet die Seite im Steam-Client, dort auf „Abonniert“ klicken. Steam
  löscht die Dateien dann selbst. Im Spiel geht es auch: Hauptmenü → Mods → Mülleimer.
- **An/Aus:** nur im Spiel (Hauptmenü → Mods → Schalter). paramod erklärt das, statt Mist zu bauen.

Warum nicht mehr: Löscht oder verschiebt man den Ordner eines abonnierten Items, lädt Steam es beim nächsten
Start einfach neu. Kündigen kann man ein Abo nur eingeloggt im Steam-Client (oder im Spiel), dafür gibt es
keine offene Schnittstelle. Und wo das Spiel speichert, welche Mods im Menü ausgeschaltet sind, ist nicht
dokumentiert. Sobald das jemand am echten System herausfindet, kann paramod den Schalter direkt setzen.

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
- bringt einen eigenen `BepInEx/`-Ordner mit → **Framework**, wird in den Spielordner gemerged.
  paramod merkt sich jede Datei: Entfernen und Deaktivieren erwischen auch alles in `BepInEx/plugins`
  und `BepInEx/config`, lassen aber Dateien von BepInEx selbst und von anderen Mods in Ruhe.
  Liegen im Archiv zusätzlich `*.mod`-Ordner, kommen die in den Mods-Ordner und gehören trotzdem zum selben Eintrag,
- enthält `.dll`-Dateien → **Script-Mod**, landet in `BepInEx/plugins/<Name>`,
- sonst → normale **Mod** im Mods-Ordner.

## Was es kann
- Findet Steam (nativ, Flatpak, Snap) plus Zusatzbibliotheken aus `libraryfolders.vdf`.
- Sucht dort den Proton-Prefix `compatdata/1118520/...` und nimmt den Mods-Ordner darin.
- Installiert Mods aus Zips: blockiert Pfade außerhalb des Ziels und entpackt nicht doppelt verschachtelt.
- Deaktivieren verschiebt den Mod nach `~/.local/share/paramod/disabled/` (Script-Mods nach `disabled-plugins/`,
  Frameworks nach `disabled-files/`). Das Spiel sieht ihn dann nicht mehr.
- Auch von Hand nach `BepInEx/plugins` kopierte Script-Mods lassen sich entfernen und deaktivieren.
- Zeigt auch Mods an, die nicht über paramod gekommen sind (Workshop oder manuell installiert).

## Mod-Updates
Die meisten Paralives-Mods kommen von **Nexus Mods** und **CurseForge**. Deshalb soll `paramod` beide abdecken:

| Quelle | Wie | Status |
|---|---|---|
| CurseForge | Offizielle CurseForge-API (API-Key): Stöbern, Installieren, Update-Prüfung für über paramod installierte Mods | drin, wartet auf den API-Key; Fingerprint-Abgleich für schon vorhandene Mods fehlt noch |
| Nexus Mods | Offizielle Nexus-API (`updated.json` / `files.json`), Downloads über den `nxm://`-Link der Mod-Seite (funktioniert ohne Premium) | drin (siehe oben) |
| Steam Workshop | anzeigen, Seite öffnen, Abo kündigen über Steam; Steam aktualisiert selbst | drin |

Grundsätze:
- Nur offizielle APIs, kein Scraping.
- Mods werden nicht weiterverteilt. Dateien kommen immer direkt von der Originalquelle, Autoren behalten ihre Downloads.
- API-Keys liegen lokal beim Nutzer und landen nie im Repo.

## Annahmen (bitte prüfen)
1. Steam-AppID **1118520**, und das Spiel läuft über **Proton** (laut Steam-Deck-Berichten, nicht offiziell).
2. Mods-Ordner im Prefix: `drive_c/users/steamuser/AppData/LocalLow/Paralives/Paralives`, so steht es im Steam-Forum. Gibt es nur `.../Paralives/Mods` (laut einem Community-Guide), wird der genommen.
3. Eine Mod ist ein `<Name>.mod`-Ordner direkt im Mods-Ordner. Beim Installieren hängt paramod `.mod` an, außer du gibst `--keep-name` an.
4. Workshop-Mods (`steamapps/workshop/content/1118520/<ID>`) verwaltet Steam. Steam lädt gelöschte Ordner
   abonnierter Items wieder herunter, deshalb löscht paramod dort nichts. An/Aus geht nur im Spiel.
5. Der Spielordner wird über `steamapps/appmanifest_1118520.acf` gefunden (Fallback `steamapps/common/Paralives`).
6. Der Configuration Manager wurde noch nicht im echten Spiel getestet.
7. Nexus: Spiel-Domain `paralives`, nxm-Links im Format `nxm://paralives/mods/<ID>/files/<ID>?key=…&expires=…`.
   Die Nexus-Anbindung ist gegen nachgebaute API-Antworten getestet, noch nicht gegen die echte API.
   Das gilt auch fürs Stöbern: Die GraphQL-Abfrage folgt dem Schema aus der offiziellen Nexus-App, live
   ausprobiert wurde sie noch nicht. Insbesondere die Namenssuche (Wildcard + Wortstamm) kann Feinschliff brauchen.
8. CurseForge: Paralives hat dort den Slug `paralives`, und die Sortier-Nummern der API stimmen (1 = Featured,
   2 = Beliebtheit, 3 = zuletzt aktualisiert, 4 = Name, 6 = Downloads, 11 = neu). Ebenfalls nur gegen Attrappen getestet.
9. Der nxm-Handler läuft über `xdg-mime` (Paket `xdg-utils`). Browser als Flatpak/Snap reichen den Link
   über das Desktop-Portal weiter, das sollte klappen, ist aber ungetestet.

## Noch nicht drin
- CurseForge-Fingerprint-Abgleich für Mods, die nicht über paramod kamen.
- Stöbern in der Tkinter-Notlösung (nur in der Qt-Oberfläche).
- Lange Mod-Beschreibungen und Dateiauswahl im Stöbern (bisher Kurzbeschreibung und neueste Datei).
- Workshop-Mods direkt an/aus schalten (Speicherort im Spiel unbekannt, siehe oben).
- Nexus-Login per SSO statt API-Key (braucht eine bei Nexus registrierte App, kommt bei einer öffentlichen Version).
- Drag & Drop in die GUI (mit Qt jetzt machbar, nur noch nicht gebaut).

## Mitmachen
Bugs, falsche Pfade, kaputte Mods: bitte als [Issue](https://github.com/PcHockerTV/Paralives-Mod-Manager-Linux/issues) melden.

## Lizenz
[MIT](LICENSE)

## Hinweis
Inoffizielles Community-Projekt. Nicht verbunden mit Paralives Studio, Nexus Mods oder CurseForge/Overwolf.
Alle Marken gehören ihren jeweiligen Eigentümern.
