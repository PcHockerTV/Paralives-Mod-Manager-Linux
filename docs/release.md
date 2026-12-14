# Release bauen

[← zurück zum README](../README.de.md)

Ein Release entsteht automatisch, sobald ein Tag `v<version>` gepusht wird
(Workflow [`.github/workflows/release.yml`](../.github/workflows/release.yml)).

1. `__version__` in `paramod.py` hochzählen und einen Abschnitt `## <version> (Datum)` in `CHANGELOG.md` (Englisch)
   und `CHANGELOG.de.md` (Deutsch) schreiben. Fehlt er in einer der beiden, warnt der Workflow.
   Außerdem in `README.md` und `README.de.md` die Versionsnummer bei „Status“ und im `curl`-Beispiel anpassen.
2. Optional: eigene Release-Notes (DE + EN) als `docs/release-notes/v<version>.md`. Fehlt die Datei,
   kommen die Abschnitte aus beiden Changelogs rein (erst Englisch, dann Deutsch). Die Installationsanleitung steht immer davor.
3. Mergen, dann taggen:
   ```bash
   git tag v1.0.0 && git push origin v1.0.0
   ```
4. Der Workflow prüft, dass Tag und `__version__` zusammenpassen, baut `paramod-<version>.tar.gz` samt
   `.sha256` und legt das GitHub-Release an. Versionen `0.x` und alles mit Bindestrich (`1.0.0-rc1`)
   werden als **Pre-Release** markiert.

Lokal testen: `scripts/build-release.sh` (Archiv in `dist/`) und `scripts/release-notes.sh <version>`.
Ohne Terminal: auf GitHub **Actions → Release → Run workflow**, Version eintragen (`v0.12.0` oder `0.12.0`, das `v` ergänzt der Workflow selbst), starten.
Fehlt der Tag, wird er auf dem gewählten Branch angelegt; gibt's das Release schon, wird nur das Archiv neu hochgeladen.

Später denkbar: AppImage oder Flatpak (fürs Steam Deck bequemer). Ist noch nicht gebaut.
