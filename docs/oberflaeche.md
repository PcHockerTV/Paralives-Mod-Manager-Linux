# Oberfläche

[← zurück zum README](../README.de.md)

Die Oberfläche läuft mit **Qt (PySide6)**. `install.sh` nimmt PySide6 vom System, wenn es da ist
(`python3-pyside6.qtwidgets` auf Debian 13/neueren Ubuntus, `python3-pyside6` auf Fedora, `pyside6` auf
Arch/SteamOS), sonst legt es eine eigene venv unter `~/.local/share/paramod/app/venv` an. Ohne Qt
(`./install.sh --no-qt`) startet die alte, schlichte Tkinter-GUI; `paramod gui --tk` erzwingt sie auch.
Der Kern selbst braucht nur die Python-Standardbibliothek.

## Fenstergröße und -lage
Das Fenster merkt sich beim Schließen Größe, Lage und ob es maximiert war (in
`~/.local/share/paramod/window.json`) und öffnet beim nächsten Start genauso. Fehlt der Monitor von damals,
rückt Qt das Fenster auf einen vorhandenen. **Unter Wayland** bestimmt der Compositor, wo ein Fenster aufgeht,
dort klappt nur die Größe (und maximiert), nicht die Position. Zurück auf Standard: Datei löschen.

## Glas-Look
Glas-Optik im Stil von „Liquid Glass“ (nur der Stil, keine Apple-Grafiken). Drei Designs, umschaltbar unter
Einstellungen → Aussehen (wirkt sofort, wird gemerkt):
- **Dunkel** (Standard): fast schwarzer Grund mit Farbflecken und feinen Bögen, dunkel getöntes Glas. Am Rand
  jeder Glasfläche verbiegt sich der Hintergrund wie hinter einer Linse, mit leichtem Farbsaum, oben links
  eine Lichtkante.
- **Klares Glas:** derselbe Aufbau, heller Grund, kaum getöntes Glas. Die Brechung sieht man hier am besten.
- **Milchglas:** das alte Design bis 0.13, stark weichgezeichnet, keine Brechung.

Wie das ohne GPU-Shader geht: Die Brechung wird pro Glasfläche einmal „eingebacken“ (Rand Ring für Ring
verschoben aus dem Hintergrund gezeichnet) und erst neu gerechnet, wenn sich Größe oder Lage ändern. Das kostet
1–3 ms pro Fläche, läuft also auch auf schwachen Rechnern und mit jedem Grafiktreiber. Knöpfe, Suchfeld und
Dropdowns sind gewölbt wie ein Glasstab. Einträge in Listen (Mods, Stöbern, Downloads) scrollen, deshalb
bekommen sie keine eigene Linse, nur Lichtkante und Schimmer; das Glas dahinter scheint durch.

Wer will, schaltet unter Einstellungen → Aussehen „Echter Durchblick“ ein: dann scheint der Desktop durch,
unscharf aber nur, wenn der Compositor das kann (KDE unter X11 ja, GNOME nein).

## Tabs
- **Mods:** alle Mods, Script-Mods und Workshop-Abos (mit Titel) mit **Vorschaubild**, rechts ein
  Detailbereich mit großem Bild. Oben: Suche (`Strg+F`), Umschalter **Liste/Kacheln** (wird gemerkt),
  Mods-Ordner öffnen, **Auswählen**, **Backup**, „Updates prüfen“ und Neu einlesen. Jede Mod hat einen
  eigenen An/Aus-Schalter und zeigt ihre Größe; Doppelklick schaltet auch. Rechtsklick: Umbenennen,
  Ordner öffnen, Im Ordner anzeigen, Nexus-/CurseForge-Seite, mit Nexus verknüpfen, Update holen, bei
  Workshop-Mods „Abo kündigen“. Details siehe [Mods-Tab](#mods-tab).
- **Stöbern:** Mods von Nexus Mods und CurseForge direkt in paramod suchen, mit Bildern, Kategorien und
  Sortierung (beliebt, Downloads, neu, aktualisiert, Name). Rechts Details, darunter „Installieren“ bzw.
  „Über Nexus laden“ und „Seite öffnen“. Bereits installierte Mods sind markiert.
  **Doppelklick** (oder „Beschreibung und Dateien“) öffnet die Detailansicht: links die volle Beschreibung
  (Nexus-BBCode bzw. CurseForge-HTML, lesbar aufbereitet, mit Bildern; Links öffnen im Browser, Videos als
  Link), rechts alle Dateien mit Art (Hauptdatei, Optional, Update, alte Version …), Version, Größe und Datum.
  Datei anklicken, „Diese Datei installieren“. Ohne Nexus Premium öffnet sich genau diese Datei auf Nexus,
  dort „Mod Manager Download“ klicken. Verbietet ein CurseForge-Autor Fremd-Downloads, öffnet sich die
  Dateiseite auf CurseForge. `Esc` oder „Zurück“ führt zur Übersicht.
  Wie das unter der Haube läuft: [Nexus](nexus.md#stöbern), [CurseForge](curseforge.md).
- **Loader:** BepInEx und Configuration Manager mit einem Klick installieren/aktualisieren/entfernen
  („Alles Empfohlene installieren“), dazu ein Check, ob die Steam-Startoption gesetzt ist (mit Kopier-Knopf).
- **Einstellungen:** Pfade überschreiben, falls die Erkennung danebenliegt. Nexus- und CurseForge-API-Key
  eintragen und paramod als Öffner für `nxm://`-Links eintragen.

## Drag & Drop
Mod-Dateien und -Ordner (Zip, `.paralives`, `.dll`, Ordner) einfach irgendwo aufs Fenster ziehen, egal in
welchem Tab. Läuft exakt wie „＋ Mod installieren“: über die Warteschlange unter „Downloads“, mit
Nachfrage, falls die Mod schon da ist. Mehrere auf einmal gehen auch. Rar/7z kann paramod nicht auspacken,
die landen als Fehler unter „Downloads“.

## Profile
Oben rechts sitzt der Profil-Umschalter, von jedem Tab aus erreichbar. Daneben „⋯“: **Neues Profil**
(leer = alle Mods aus, oder die Mods des aktiven Profils übernehmen, auf Wunsch gleich wechseln),
**Duplizieren**, **Umbenennen**, **Löschen**. Das Hauptprofil lässt sich umbenennen, aber nicht löschen.

So funktioniert's, damit nichts verloren geht:
- Jede Mod ist nur **einmal** installiert. Ein Profil merkt sich bloß, welche Mods an sind. Wechseln heißt:
  was im Zielprofil aus ist, wandert auf paramods Parkplatz (genau wie „Deaktivieren“), was dort an ist,
  kommt zurück. Gelöscht wird dabei nie etwas, und Updates gelten automatisch für alle Profile.
- Was du im Mods-Tab an- oder ausschaltest, gehört zum aktiven Profil und wird beim Wechsel gemerkt.
- **Neu installierte Mods** sind nur im aktiven Profil an. Wer im Profil „Test“ neue Mods ausprobiert, hat
  sie im Hauptprofil also nicht drin, bis er sie dort selbst einschaltet.
- Gilt für alle Profile: **Workshop-Mods** (schaltet Steam bzw. das Spiel, nicht paramod), **BepInEx** samt
  Configuration Manager, Spielstände. Script-Mods und Framework-Mods (BepInEx-Plugins) wechseln dagegen mit.
- **Löschen** einer Mod löscht sie für alle Profile (der Dialog sagt das auch). Nur aus einem Profil raus =
  dort deaktivieren.
- Läuft Paralives, verweigert paramod den Wechsel. Klappt eine einzelne Mod nicht (z. B. Name schon belegt),
  bleibt sie, wie sie war, und paramod sagt, welche.
- Gespeichert in `~/.local/share/paramod/state.json` (`profiles`), wandert mit ins Backup. Beim Einspielen
  kommen nur Profile dazu, die es hier noch nicht gibt.
- Die Tkinter-Notlösung kennt keine Profile; dort und im Terminal geht `paramod profile …`.

## Mods-Tab
- **Mehrere auf einmal:** „Auswählen“ macht Häkchen sichtbar, ein Klick hakt an/ab, unten gibt's „Alle“,
  Aktivieren, Deaktivieren und Löschen. Ohne den Modus geht's wie gewohnt mit Strg/Shift. `Esc` beendet ihn.
- **Umbenennen** (`F2`): ändert nur den Anzeigenamen in paramods Notizen (`state.json` → `labels`). Ordner,
  Datei und Nexus-/CurseForge-IDs bleiben, also finden Updates die Mod weiter. Bringt ein Update einen neuen
  Ordnernamen mit, wandert der Anzeigename mit. Leer lassen = Originalname.
- **Im Ordner anzeigen:** öffnet den Dateimanager und markiert die Mod (über den Freedesktop-Standard
  `org.freedesktop.FileManager1.ShowItems`, das können Dolphin, Nautilus, Nemo, Thunar, Caja …). Klappt das
  nicht, geht wenigstens der Ordner drumherum auf.
- **Backup → Exportieren:** eine Zip mit allen Mods (an und aus), dazu `paramod-backup.json` mit Art, an/aus,
  eigenem Namen und den Infos zur Quelle (Nexus-/CurseForge-ID, Datei, Version). Nicht drin: Workshop-Mods
  (gehören Steam, nur ihre eigenen Namen kommen mit), Spielstände (`Local.mod`, `My*.mod`) und BepInEx
  selbst. **Einspielen** fragt, ob schon vorhandene Mods bleiben oder überschrieben werden; fehlt BepInEx für
  Script-Mods, holt paramod es dazu.
- **Konflikte:** prüft nach jeder Änderung im Hintergrund. Betroffene Mods tragen ein „!“ am Bild, „Zeigen“
  markiert sie in der Liste. **Ignorieren** nimmt ein Problem aus der Liste (zählt nicht mehr, kein „!“),
  „Ignorierte anzeigen“ holt es zurück, dort gibt's „Nicht mehr ignorieren“. Gemerkt wird das in
  `~/.local/share/paramod/state.json` und es wandert mit ins Backup. Ändert sich das Problem (Mod-Update,
  andere Datei betroffen, neue Fehler im BepInEx-Log), taucht es von selbst wieder auf.

  | Prüfung | Wie |
  |---|---|
  | Doppelt installiert | gleiche Nexus- oder CurseForge-ID, exakt gleicher Inhalt, oder fast gleicher Name (nur Versionsanhängsel/„(1)“ anders) |
  | Gleichzeitig an und aus | dieselbe Mod liegt im Spiel und auf paramods Parkplatz |
  | BepInEx fehlt / Startoption fehlt | aktive Script-Mods, aber kein BepInEx bzw. keine `WINEDLLOVERRIDES`-Startoption in Steam |
  | Leer oder kaputt | leerer Ordner, 0-Byte-Datei, Script-Mod ohne `.dll`, Ordner im gleichnamigen Ordner, Framework-Mod ohne Dateien |
  | Gleiche Dateien | dieselbe DLL in mehreren Plugins (oder schon im Configuration Manager), Framework-Mods mit denselben Dateien im Spielordner |
  | Veraltet | Nexus oder CurseForge kennt eine neuere Datei (nach „Updates prüfen“) |
  | BepInEx-Log | `Error`/`Fatal`-Zeilen aus `BepInEx/LogOutput.log` vom letzten Spielstart, wenn möglich einer Mod zugeordnet |

  **Nicht erkennbar** (und das steht auch so in der Oberfläche): ob eine Mod zur Spielversion passt, ob zwei
  normale Mods dieselben Spielinhalte ändern (Paralives' Mod-Format ist nicht dokumentiert, paramod sieht nur
  Dateien), Fehler, die das Spiel nirgends hinschreibt, und ob eine Workshop-Mod im Spiel an oder aus ist.

## Vorschaubilder
Woher, in dieser Reihenfolge:
1. **Lokal** aus dem Mod-Ordner: `preview.*`, `thumbnail.*`, `icon.*`, `cover.*`, `banner.*` … (PNG, JPG,
   GIF, WebP, bis zwei Ordner tief), sonst das erstbeste Bild. Eigenes Bild gewünscht? `preview.png` reinlegen.
2. **Nexus:** das Titelbild der Mod (`picture_url`), braucht den API-Key, wird einmal geholt und gemerkt.
3. **Steam Workshop:** das Vorschaubild des Items (öffentliche Steam-API, kommt mit dem Titel in einer Anfrage).
4. **CurseForge:** das Logo der Mod, gemerkt beim Installieren (keine Extra-Anfrage).

Kein Bild? Dann gibt's eine Farbfläche mit Anfangsbuchstaben. Heruntergeladene Bilder liegen in
`~/.cache/paramod/previews`. Rechtsklick → „Vorschaubild neu suchen“ holt es erneut.

## Screenshots
![Mods](screenshot-mods.png)

![Design-Auswahl](screenshot-designs.png)

Die Screenshots unten stammen noch aus dem Milchglas-Design.

![Mods als Kacheln, mehrere ausgewählt (Beispieldaten)](screenshot-mods-tiles.png)

![Konflikte (Beispieldaten)](screenshot-conflicts.png)

![Profile: Umschalter oben rechts (Beispieldaten)](screenshot-profiles.png)

![Profile verwalten (Beispieldaten)](screenshot-profiles-menu.png)

![Stöbern (Beispieldaten)](screenshot-browse.png)

![Einstellungen](screenshot-nexus.png)

![Loader](screenshot-loader.png)
