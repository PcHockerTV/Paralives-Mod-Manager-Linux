# CurseForge

[← zurück zum README](../README.de.md)

## Einrichten
CurseForge geht an, sobald unter **Einstellungen → CurseForge** ein API-Key steht (gibt's nur per Antrag
bei CurseForge for Studios), alternativ Umgebungsvariable `PARAMOD_CURSEFORGE_KEY`. Der Key liegt nur in
`~/.local/share/paramod/curseforge.json` (Rechte 600), nie im Repo. paramod sucht die Paralives-ID einmal
über `/v1/games` und merkt sie sich (`PARAMOD_CURSEFORGE_GAME_ID` überschreibt).

## Stöbern, Installieren, Updates
- **Stöbern** läuft über die offizielle API (`api.curseforge.com`). Webseiten auslesen ist bei CurseForge
  ausdrücklich verboten und passiert nicht.
- **Installieren** lädt die neueste Release-Datei direkt. Seit 16.07.2026 will auch der Download-Server
  `edge.forgecdn.net` den Key, den schickt paramod nur an CurseForge-eigene Hosts.
- Hat der Autor Downloads außerhalb von CurseForge verboten (`allowModDistribution = false`, bzw. die API
  liefert keinen `downloadUrl`), öffnet paramod nur die Seite, ohne Umweg über andere Endpunkte.
- **Updates:** eine Anfrage für alle installierten CurseForge-Mods.

## Fair zu den Mod-Autoren
Gilt so auch im CurseForge-API-Antrag:
- paramod re-hostet und spiegelt keine Dateien. Downloads kommen nur per `https` direkt von CurseForge
  (`api.curseforge.com`, `*.forgecdn.net`), jeder andere Host wird abgelehnt. So zählen sie in die
  Download-Statistik und Belohnungen der Autoren.
- Zu jeder CurseForge-Mod zeigt paramod Autor und Link zur Original-Seite (Stöbern, Mod-Details, CLI).
- Keine Werbung, keine Bezahlfunktionen, keine Telemetrie. paramod spricht nur mit den Mod-Quellen
  (CurseForge, Nexus, Steam, GitHub für BepInEx) und schickt dort nichts außer den nötigen Anfragen.

Sparsam mit Anfragen: gleiche Suchen werden 5 Minuten gemerkt, Bilder landen im Bilder-Cache, nachgeladen
wird erst beim Runterscrollen (24 pro Seite).

## Fehlt noch
Fingerprint-Abgleich für Mods, die nicht über paramod installiert wurden.
