# Prüfung vor dem Installieren

[← zurück zum README](../README.de.md)

paramod schaut sich jede Mod an, bevor sie installiert wird: lokale Zips, Ordner, `.paralives`- und `.dll`-Dateien,
Drag & Drop, Nexus (`nxm://`), CurseForge, Stöbern und Updates. Loader-Zips (BepInEx) und Backups bekommen
nur die Archiv-Hygiene.

> **Das ist kein Virenscanner.** paramod prüft nur grob Pfade, Dateitypen und ob sich Programme als etwas anderes
> ausgeben. Wenn nichts gemeldet wird, heißt das **nicht**, dass eine Mod sicher ist. Und eine Warnung heißt nicht,
> dass sie schädlich ist. Lade Mods nur von Quellen, denen du vertraust.

## Wird immer gesperrt (Archiv-Hygiene)
Lässt sich nicht übergehen, weil keine ordentliche Mod so aussehen muss:
- Pfade, die aus dem Zielordner ausbrechen: `../`, absolute Pfade (`/…`), Laufwerksbuchstaben (`C:`), auch mit `\`.
- Symlinks und Sonderdateien (Geräte, FIFOs), im Archiv und in lokalen Ordnern. Ein Symlink im Ordner würde sonst
  beim Kopieren aufgelöst und die Datei mitkopiert, auf die er zeigt.
- Zip-Bomben: mehr als 50.000 Dateien, mehr als 8 GB entpackt oder eine Datei ab 16 MB, die sich über 250-fach
  aufbläht.
- Zu wenig Platz zum Entpacken.

## Warnung mit Rückfrage
Das hat in einer Paralives-Mod normalerweise nichts zu suchen. Du entscheidest:
- Programme und Skripte: `.exe`, `.bat`, `.cmd`, `.ps1`, `.vbs`, `.js`, `.sh`, `.py`, `.jar`, `.lnk`, `.reg`, `.so` …
- Getarnte Programme: eine Datei heißt `.png` oder `.json`, ist aber ein Windows- oder Linux-Programm oder ein
  Skript mit `#!`.
- Native Windows-DLLs (kein .NET). BepInEx-Plugins sind .NET, nur BepInEx selbst bringt eine native `winhttp.dll`.
- DLLs ohne BepInEx-Bezug: keine DLL im Paket verweist auf BepInEx. paramod würde sie trotzdem nach
  `BepInEx/plugins` legen.

In der Oberfläche kommt ein Dialog („Trotzdem installieren“ / „Nicht installieren“, Standard ist Nicht installieren).
Abgebrochenes steht unter „Downloads“ als abgebrochen. Was du trotzdem installierst, merkt sich paramod in
`state.json` (`scan_warnings`) und im Log.

## Kommandozeile
```bash
paramod scan ~/Downloads/mod.zip             # nur prüfen, nichts installieren
paramod install ~/Downloads/mod.zip          # fragt bei Warnungen im Terminal nach
paramod install --allow-suspicious mod.zip   # Warnungen hinnehmen (Gesperrtes bleibt gesperrt)
```
Ohne Terminal (z. B. `nxm://` vom Browser, während die Oberfläche nicht läuft) wird nicht gefragt, sondern
abgebrochen. Die Benachrichtigung nennt den Pfad der heruntergeladenen Datei für `paramod install --allow-suspicious`.

## Was die Prüfung nicht kann
- Schadcode in DLLs erkennen. paramod schaut nicht hinein, was eine DLL tut (Netzwerk, Prozesse starten …),
  weil legitime Mods das auch tun und das ständig falschen Alarm gäbe.
- Rar und 7z prüfen (die installiert paramod ohnehin nicht).
- Einen Abgleich mit Virendatenbanken (z. B. VirusTotal). Vielleicht später als Option.

Nexus Mods prüft hochgeladene Dateien selbst auf Viren. Das ersetzt paramod nicht und will es auch nicht.
