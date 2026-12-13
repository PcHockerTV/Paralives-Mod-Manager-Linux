# Release bauen

[← zurück zum README](../README.md)

Ein Release entsteht automatisch, sobald ein Tag `v<version>` gepusht wird
(Workflow [`.github/workflows/release.yml`](../.github/workflows/release.yml)).

1. `__version__` in `paramod.py` hochzählen und einen Abschnitt `## <version> (Datum)` in `CHANGELOG.md` schreiben.
2. Optional: eigene Release-Notes (DE + EN) als `docs/release-notes/v<version>.md`. Fehlt die Datei,
   kommt der CHANGELOG-Abschnitt rein. Die Installationsanleitung steht immer davor.
3. Mergen, dann taggen:
   ```bash
   git tag v1.0.0 && git push origin v1.0.0
   ```
4. Der Workflow prüft, dass Tag und `__version__` zusammenpassen, baut `paramod-<version>.tar.gz` samt
   `.sha256` und legt das GitHub-Release an. Versionen `0.x` und alles mit Bindestrich (`1.0.0-rc1`)
   werden als **Pre-Release** markiert.

Lokal testen: `scripts/build-release.sh` (Archiv in `dist/`) und `scripts/release-notes.sh <version>`.
Gibt's das Release schon, lädt „Run workflow“ mit dem Tag das Archiv neu hoch.

Später denkbar: AppImage oder Flatpak (fürs Steam Deck bequemer). Ist noch nicht gebaut.
