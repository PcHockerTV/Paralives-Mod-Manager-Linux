# Nexus Mods (ohne Premium)

[← zurück zum README](../README.de.md)

## Einrichten und installieren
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

## Updates
- **Updates prüfen** prüft alle verknüpften Mods. Sparsam: erst eine Anfrage `updated.json` für das
  ganze Spiel, dann `files.json` nur für Mods, die sich seitdem geändert haben. Nexus erlaubt
  20.000 Anfragen pro Tag, das reicht für ein paar Mods. Großzügig geschätzt. Unveränderte Mods gelten danach
  als geprüft, der Zeitraum (`1d`/`1w`/`1m`) ist so klein wie möglich. Geprüft wird nur auf Knopfdruck.
- Rate-Limits: paramod liest `X-RL-*-Remaining` mit und fragt nach einem 429 bis zum Reset gar nicht mehr.
  Jede Anfrage trägt `Application-Name: paramod`, `Application-Version` und einen passenden User-Agent.
- **Update holen** öffnet ohne Premium die Dateiseite: dort wieder „Vortex“ bzw. „Mod Manager Download“
  klicken, paramod ersetzt die alte Version (war sie aus, bleibt die neue auch aus). Mit Premium lädt paramod direkt.

Schon vorhandene Nexus-Mods: Wenn paramod die Original-Zip kennt (über paramod installiert), erkennt es sie
per MD5 automatisch beim Installieren bzw. bei der Update-Suche. Sonst Rechtsklick → „Mit Nexus verknüpfen“.
Dann ist die installierte Version unbekannt und die erste Prüfung meldet im Zweifel ein Update.

Spielinhalte, die Paralives selbst als `*.mod`-Ordner neben die Mods legt (`Local.mod`, `MyOptions.mod`,
`MySavedGames.mod`, `MyPremade….mod`), blendet paramod aus und fasst sie nie an.

## Stöbern
Kein eingebetteter Browser, sondern eine echte Liste über die offiziellen Schnittstellen. Nexus erlaubt das,
Webseiten auslesen dagegen nicht.

Über die GraphQL-API v2 (`api.nexusmods.com/v2/graphql`): Suche nach Name, Kategorie, Sortierung,
Bilder, Downloads, Endorsements. Der Nexus-Key wird mitgeschickt, wenn er da ist; öffentliche Mod-Daten
sollte Nexus auch ohne liefern. Mods ab 18 sind standardmäßig ausgeblendet (Einstellungen → Nexus Mods).
Installieren: ohne Premium öffnet paramod die Dateiseite, dort „Vortex“ bzw. „Mod Manager Download“ klicken,
der `nxm://`-Handler macht den Rest. Mit Premium lädt paramod die neueste Hauptdatei direkt.

Sparsam mit Anfragen: gleiche Suchen werden 5 Minuten gemerkt, Bilder landen im Bilder-Cache, nachgeladen
wird erst beim Runterscrollen (24 pro Seite).

## Wichtig für später
Persönliche Nexus-Keys sind laut Nexus nur für Tests und Eigengebrauch gedacht. Wenn paramod öffentlich
viele Nutzer hat, muss es bei Nexus als App registriert werden (dann mit SSO-Login).
