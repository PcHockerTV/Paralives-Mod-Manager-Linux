# Oberfläche

[← zurück zum README](../README.md)

Die Oberfläche läuft mit **Qt (PySide6)**. `install.sh` nimmt PySide6 vom System, wenn es da ist
(`python3-pyside6.qtwidgets` auf Debian 13/neueren Ubuntus, `python3-pyside6` auf Fedora, `pyside6` auf
Arch/SteamOS), sonst legt es eine eigene venv unter `~/.local/share/paramod/app/venv` an. Ohne Qt
(`./install.sh --no-qt`) startet die alte, schlichte Tkinter-GUI; `paramod gui --tk` erzwingt sie auch.
Der Kern selbst braucht nur die Python-Standardbibliothek.

## Glas-Look
Glas-Optik im Stil von „Liquid Glass“ (nur der Stil, keine Apple-Grafiken): milchige, abgerundete Flächen
über einem weichgezeichneten Farbverlauf. Die Unschärfe rechnet paramod selbst, sieht also überall gleich aus.
Wer will, schaltet unter Einstellungen → Aussehen „Echter Durchblick“ ein: dann scheint der Desktop durch,
unscharf aber nur, wenn der Compositor das kann (KDE unter X11 ja, GNOME nein).

## Tabs
- **Mods:** Liste aller Mods, Script-Mods und Workshop-Abos (mit Titel) mit **Vorschaubild**, rechts ein
  Detailbereich mit großem Bild. Doppelklick schaltet an/aus, „Mod installieren“ nimmt Zip, Ordner,
  `.paralives` oder `.dll`. Rechtsklick: Nexus-Seite, mit Nexus verknüpfen, Update holen, bei Workshop-Mods
  „Abo kündigen“. „Updates prüfen“ fragt Nexus und CurseForge.
- **Stöbern:** Mods von Nexus Mods und CurseForge direkt in paramod suchen, mit Bildern, Kategorien und
  Sortierung (beliebt, Downloads, neu, aktualisiert, Name). Rechts Details, darunter „Installieren“ bzw.
  „Über Nexus laden“ und „Seite öffnen“. Bereits installierte Mods sind markiert.
  Wie das unter der Haube läuft: [Nexus](nexus.md#stöbern), [CurseForge](curseforge.md).
- **Loader:** BepInEx und Configuration Manager mit einem Klick installieren/aktualisieren/entfernen
  („Alles Empfohlene installieren“), dazu ein Check, ob die Steam-Startoption gesetzt ist (mit Kopier-Knopf).
- **Einstellungen:** Pfade überschreiben, falls die Erkennung danebenliegt. Nexus- und CurseForge-API-Key
  eintragen und paramod als Öffner für `nxm://`-Links eintragen.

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

![Stöbern (Beispieldaten)](screenshot-browse.png)

![Einstellungen](screenshot-nexus.png)

![Loader](screenshot-loader.png)
