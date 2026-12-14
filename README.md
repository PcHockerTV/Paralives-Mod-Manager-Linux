# Paralives Mod Manager for Linux (`paramod`)

[![English](https://img.shields.io/badge/lang-English-blue)](README.md) [![Deutsch](https://img.shields.io/badge/Sprache-Deutsch-lightgrey)](README.de.md)

> **AI notice: This project was created with AI.** Most of the code and documentation was written by Claude
> (Anthropic's AI model), on behalf of and under the supervision of the maintainer.
> Yes, really. Please report bugs instead of suffering in silence.

`paramod` is an open-source, Linux-first mod manager for
[Paralives](https://store.steampowered.com/app/1118520/Paralives/) running via Steam/Proton.
On Linux, Paralives only runs through Proton, and the mods live somewhere deep inside the Wine prefix.
`paramod` does the searching for you: with a glass-style GUI or from the command line.

**Fair to mod authors:** paramod never re-hosts or mirrors mod files. CurseForge files are fetched only
from CurseForge's own servers (`api.curseforge.com`, `*.forgecdn.net`), so they count towards the authors'
download stats. Every mod shows its author and a link to the original page. If an author disabled
third-party downloads (`allowModDistribution: false` / no `downloadUrl`), paramod only opens the
CurseForge page. No ads, no paid features, no telemetry, no embedded web browser, no scraping.
Details: [docs/curseforge.md](docs/curseforge.md) (German).

**Status:** early prototype, currently v0.12.0 ([changelog](CHANGELOG.md)). Python 3.9+.

![Mods](docs/screenshot-mods.png)

## Features
- **Finds everything on its own:** Steam (native, Flatpak, Snap) including extra libraries, the Proton prefix
  `compatdata/1118520` and the mods folder inside it. If detection gets it wrong, set the path in the settings.
- **Manage mods:** install from a zip, folder, `.paralives` or `.dll`, enable/disable, remove,
  also many at once. Search, list or tile view, custom display names (updates keep working),
  "Show in folder". Mods that didn't come through paramod (Workshop, copied by hand) show up too.
- **Check before installing:** blocks archives that want to write outside their folder (`../`, absolute paths,
  symlinks) and zip bombs. Warns about programs, scripts and disguised executables and asks first. Not a virus
  scanner: nothing reported does not mean safe. More in [docs/pruefung.md](docs/pruefung.md) (German).
- **Find conflicts:** duplicate mods, missing BepInEx, empty/broken folders, the same files in several
  mods, outdated mods, errors from the BepInEx log. Harmless ones can be ignored (they come
  back as soon as something changes). Plus an honest list of what can't be detected.
- **Profiles:** a main profile plus as many custom mod sets as you like (e.g. "Test" for new mods), switched
  in the top right. Each mod is installed only once, the profile just remembers which ones are on. Nothing gets deleted.
- **Backup:** save all mods including custom names, source (Nexus/CurseForge) and profiles as a zip and restore them.
- **Reset everything** (Settings or `paramod reset`): deletes mods, script mods, BepInEx including the Configuration Manager, and caches, so you can start from scratch. Shows the complete list first, offers a backup and leaves saves, Workshop subscriptions and API keys alone.
- **Script mods & BepInEx:** detects script mods and frameworks, pulls in BepInEx 5 automatically
  (from its official GitHub releases) and installs the Configuration Manager on request.
  More in [docs/bepinex.md](docs/bepinex.md) (German).
- **Browse:** search mods from Nexus Mods and CurseForge right inside paramod, with images, categories and
  sorting. Installed mods are marked. Double-click shows the full description and all files,
  where you pick the exact file/version you want.
- **Drag & drop:** just drag zips, `.paralives` files, `.dll`s and mod folders onto the window.
- **Nexus one-click:** click "Mod Manager Download" on Nexus, paramod downloads and installs it
  (`nxm://` links on Linux). No Premium needed.
- **Steam Workshop:** shows subscriptions with their titles, opens the page, unsubscribes via Steam.
- **Interface:** Qt (PySide6) with a glass look and a preview image per mod, the old Tkinter GUI as a fallback.
  See [docs/oberflaeche.md](docs/oberflaeche.md) (German).

## Mod updates
Most Paralives mods come from **Nexus Mods** and **CurseForge**, so paramod covers both.
"Check for updates" in the GUI (or `paramod nexus check` / `paramod curseforge check`) queries all
linked mods, "Get update" replaces the old version (if it was disabled, the new one stays disabled too).

| Source | How | Status |
|---|---|---|
| Nexus Mods | Official API (`updated.json` / `files.json`), download via the `nxm://` link on the mod page. Without Premium, "Get update" opens the file page, one click there is enough. | done |
| CurseForge | Official API (API key): update check with a single request for all mods installed via paramod, direct download. | done, waiting for the API key |
| Steam Workshop | Steam updates on its own, paramod only displays them. | done |

Principles: official APIs only, no scraping, no redistribution of mod files. API keys stay
locally with the user and never end up in the repo. Setup: [Nexus Mods](docs/nexus.md), [CurseForge](docs/curseforge.md) (German).

## Installation

**Ready-made archive (recommended):** grab the latest `paramod-<version>.tar.gz` from
[Releases](https://github.com/PcHockerTV/Paralives-Mod-Manager-Linux/releases), extract it, install it. No root, no git.

```bash
curl -LO https://github.com/PcHockerTV/Paralives-Mod-Manager-Linux/releases/download/v0.12.0/paramod-0.12.0.tar.gz
tar xzf paramod-0.12.0.tar.gz
cd paramod-0.12.0
./install.sh          # puts 'paramod' into ~/.local/bin and adds an entry to the application menu
paramod gui
```

Updating: download the new archive and run its `./install.sh`. Mods and settings stay.
Versions below 1.0 are marked as **pre-release**, meaning: it works, but it may still bite.

**From source** (for the curious and for contributors):

```bash
git clone https://github.com/PcHockerTV/Paralives-Mod-Manager-Linux.git
cd Paralives-Mod-Manager-Linux
./install.sh
```

Here, updating means `git pull && ./install.sh`. `install.sh` only copies what's in the folder,
so without `git pull` you'll just reinstall the old version.

`install.sh` uses the system's PySide6 if it's there, otherwise it creates its own venv (no sudo,
about 100–200 MB, yes, Qt isn't small). Without Qt: `./install.sh --no-qt`. Uninstall: `./install.sh --remove`.

For script mods, set the launch option in Steam once (Paralives → Properties → Launch Options):

```
WINEDLLOVERRIDES="winhttp=n,b" %command%
```

## Documentation
The detailed docs are currently only available in German.

| Topic | Contents |
|---|---|
| [Interface](docs/oberflaeche.md) | tabs, glass look, where the preview images come from, screenshots |
| [Command line](docs/kommandozeile.md) | all `paramod` commands |
| [Nexus Mods](docs/nexus.md) | API key, `nxm://` links, updates without Premium, browsing |
| [CurseForge](docs/curseforge.md) | API key, downloads, rules in favor of mod authors |
| [Steam Workshop](docs/workshop.md) | what works, what doesn't, and why |
| [Check before installing](docs/pruefung.md) | what gets blocked, what triggers a warning, what the check can't do |
| [BepInEx & script mods](docs/bepinex.md) | loader, dependencies, how paramod sorts zips |
| [Assumptions & open issues](docs/annahmen.md) | what's still untested, what's still missing |
| [Changelog](CHANGELOG.md) | what changed when |
| [Building a release](docs/release.md) | how a new release is made (tag → archive → GitHub release) |

## Contributing
Bugs, wrong paths, broken mods: please report them as an [issue](https://github.com/PcHockerTV/Paralives-Mod-Manager-Linux/issues).
The bug report is the fastest way: in the GUI **Settings → Troubleshooting → "Report bug"**
(copies the report and opens GitHub), on the command line `paramod log --report`. The report contains
the version, system info and the end of the log file (`~/.local/state/paramod/paramod.log`). API keys, link keys
and your home path are redacted. The log stays on your machine, paramod doesn't send anything on its own.

## License
[MIT](LICENSE)

## Disclaimer
Unofficial community project. Not affiliated with Paralives Studio, Nexus Mods or CurseForge/Overwolf.
All trademarks belong to their respective owners.
