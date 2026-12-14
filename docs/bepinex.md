# BepInEx, Abhängigkeiten und Script-Mods

[← zurück zum README](../README.de.md)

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

## Steam-Startoption
Unter Proton musst du einmal die Startoption setzen (Steam → Paralives → Eigenschaften → Startoptionen):

```
WINEDLLOVERRIDES="winhttp=n,b" %command%
```

paramod prüft, ob sie gesetzt ist, ändert Steams Config aber absichtlich nicht selbst.

## Wie paramod Zips einsortiert
- bringt einen eigenen `BepInEx/`-Ordner mit → **Framework**, wird in den Spielordner gemerged.
  paramod merkt sich jede Datei: Entfernen und Deaktivieren erwischen auch alles in `BepInEx/plugins`
  und `BepInEx/config`, lassen aber Dateien von BepInEx selbst und von anderen Mods in Ruhe.
  Liegen im Archiv zusätzlich `*.mod`-Ordner, kommen die in den Mods-Ordner und gehören trotzdem zum selben Eintrag,
- enthält `.dll`-Dateien → **Script-Mod**, landet in `BepInEx/plugins/<Name>`,
- sonst → normale **Mod** im Mods-Ordner.

Pfade außerhalb des Ziels werden blockiert, doppelt verschachtelte Zips nicht doppelt entpackt.
Auch von Hand nach `BepInEx/plugins` kopierte Script-Mods lassen sich entfernen und deaktivieren.

## Deaktivieren
Deaktivieren verschiebt den Mod nach `~/.local/share/paramod/disabled/` (Script-Mods nach
`disabled-plugins/`, Frameworks nach `disabled-files/`). Das Spiel sieht ihn dann nicht mehr.
