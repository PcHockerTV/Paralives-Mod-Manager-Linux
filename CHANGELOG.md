# Changelog

[![English](https://img.shields.io/badge/lang-English-blue)](CHANGELOG.md) [![Deutsch](https://img.shields.io/badge/Sprache-Deutsch-lightgrey)](CHANGELOG.de.md)

All notable changes to `paramod`. Newest first. Dates in YYYY-MM-DD format.

## 0.15.0 (2026-12-21)
- **Window size and position are remembered:** on close, paramod saves size, position and maximized state to
  `~/.local/share/paramod/window.json` and restores them on the next start. If the old monitor is gone, Qt
  moves the window onto an existing one. On **Wayland** the compositor decides where windows open, so only the
  size (and maximized) is restored there. Delete the file to go back to the default size.
- Also saved when an outdated instance quits itself after an update.

## 0.14.0 (2026-12-15)
Closer to real Liquid Glass. Same layout, same menus, just better glass.
- **Three designs** under Settings → Appearance, switch instantly and are remembered:
  **Dark** (new default: near-black background with colour blobs and fine arcs, tinted glass),
  **Clear glass** (barely tinted, the refraction is most visible here) and **Frosted** (the old look up to 0.13).
- **Refraction:** at the edge of every glass surface the background bends like behind a lens, with a slight
  colour fringe. Buttons, search field and dropdowns are curved like a glass rod. Baked once per size and
  position (1–3 ms per surface, no GPU shader, no numpy), so it runs with any Linux graphics driver.
- **Light edge:** bright at the top left, weaker at the bottom right, plus a thin inner edge so the glass has
  some thickness. List entries (mods, browse, downloads) get edge and sheen instead of their own lens, because
  they scroll.
- When resizing the window, the background is only repainted 150 ms after the last step (matters on HiDPI).
- New module `paramod_glass.py` (installed by `install.sh`).

## 0.13.0 (2026-12-14)
A rough look into every mod before it lands in your game. Not a virus scanner, and it says so.
- **Archive hygiene, always on:** zips and folders that want to write outside their folder (`../`, absolute paths,
  drive letters, also with backslashes), symlinks, special files and zip bombs (too many files, too large unpacked,
  absurd compression ratio) are never installed, not even on request. Also checks free space before unpacking.
  Applies to every install route: file/folder, drag & drop, Nexus (`nxm://`), CurseForge, Browse, updates;
  BepInEx zips and backups get the hygiene check too.
- **Warnings with a choice:** programs and scripts (`.exe`, `.bat`, `.ps1`, `.vbs`, `.js`, `.sh`, `.py` …),
  disguised programs (a `.png` that is really an `.exe`), native DLLs and DLLs without any BepInEx reference trigger
  a dialog: "Install anyway" or "Don't install" (default). Cancelled installs show up as cancelled under "Downloads".
  Accepted warnings are recorded in `state.json` and the log.
- **Honest wording:** every warning and `paramod scan` say clearly that nothing reported does not mean safe.
- **CLI:** `paramod scan <file/folder>` checks without installing. `paramod install` asks in the terminal,
  `--allow-suspicious` accepts warnings (blocked stays blocked). Without a terminal (`nxm://` without the GUI)
  it cancels and names the downloaded file.
- New module `paramod_scan.py` (stdlib only), tests in `tests/` (`python3 -m unittest discover -s tests`).
- Docs: [docs/pruefung.md](docs/pruefung.md) (German).

## 0.12.0 (2026-12-14)
So that bug reports say more than "doesn't work".
- **Log file:** `~/.local/state/paramod/paramod.log` (XDG state), rotates at 1 MB, three old ones are kept. Readable
  only by you (0600). Logs startup (version, Python, distro), downloads, installs, enable/disable, deletions,
  loader, profiles, backups, reset, as well as errors from Nexus, CurseForge and Steam requests.
- **Tracebacks:** Unhandled errors in the main thread, in threads, in Qt slots and Tk callbacks end up in the log
  with their traceback, instead of in a stderr nobody sees when launching from the menu. Qt warnings too.
  Segfaults are written to `crash.log` by `faulthandler`. Expected errors (no network, wrong key) only get
  one line with the location, so the log doesn't drown in tracebacks (`PARAMOD_DEBUG=1` shows everything).
- **Real bugs** show their own dialog in the GUI with the log path and the buttons
  "Copy bug report" and "Report bug".
- **Settings → Troubleshooting:** open log, open log folder, copy bug report, report bug
  (copies the report and opens a new GitHub issue).
- **CLI:** `paramod log` (`-n`, `--report`, `--open`, `--path`), `paramod where` shows the log file.
  On a real bug, the CLI says where the log is.
- **No secrets in the log:** Nexus and CurseForge keys, nxm keys, query parameters of links (signed
  CDN links), everything after `apikey`/`token`/`Authorization` and the home path are redacted. Commands are
  logged without arguments (`paramod nexus key <KEY>` doesn't end up in the log).
- The old `nxm.log` is merged into the new log and moved aside once as `nxm-alt.log`.
- New module `paramod_log.py` (stdlib only).

## 0.11.1 (2026-12-14)
Even fewer Nexus requests, before paramod is presented publicly.
- The update check remembers mods that are unchanged according to `updated.json` as checked. Previously they
  slipped out of the window after a month, and every check queried `files.json` again for every single mod.
- `updated.json` with the smallest matching period (`1d`, `1w`, `1m`) instead of always one month.
- After a 429 (or when the daily and hourly quota are both at 0), paramod stops asking entirely until the reset
  (`Retry-After` or `X-RL-Hourly-Reset`), instead of running into the wall again and again.
- Verified: all Nexus requests (v1 and GraphQL v2) send `Application-Name`, `Application-Version`
  and a user agent with version and repo link.

## 0.11.0 (2026-12-14)
For everyone with more than one mod set. Or who wants to quarantine new mods for testing first.
- **Profiles:** a main profile plus as many custom ones as you like. Switcher in the top right, "⋯" next to it to create
  (empty or as a copy of the active one), duplicate, rename and delete. The main profile always stays.
- **No data loss:** Each mod exists only once on disk, a profile just remembers which ones are on.
  Switching = disabling or enabling as usual (parking spot), also for script and framework mods.
  Updates apply to all profiles, a new folder name after an update is carried over into all profiles.
- New mods are only enabled in the active profile. Workshop mods and BepInEx apply to all profiles.
- Switching is refused while Paralives is running. Deleting a mod points out that it affects all profiles.
- Profiles are included in the **backup** (restoring only adds missing ones).
- CLI: `paramod profile list|create|switch|rename|duplicate|delete`.
- New module `paramod_profiles.py`.

## 0.10.0 (2026-12-13)
For conflicts you know about and can live with.
- **Ignore conflicts:** Every card in the Conflicts tab has an "Ignore" button. The problem
  disappears from the list, no longer counts in the tab and the mod loses its "!".
- **"Show ignored"** (appears as soon as something is ignored) shows them again with a dashed outline, with
  "Stop ignoring" to bring them back.
- **Comes back when things change:** What's remembered is a fingerprint made of the kind of problem, the affected
  file/identifier and the contents of the mods involved (file names, sizes, version). A mod update, a different
  duplicate DLL, a new update version or new errors in the BepInEx log = new fingerprint = visible again.
- Stored in `~/.local/share/paramod/state.json` (`ignored_problems`), included in the **backup** and
  applied on restore. paramod cleans up entries whose mods no longer exist on its own.
- CLI: `paramod check` leaves out ignored ones and says how many, `--all` shows them with `[IGN]`,
  `--unignore-all` brings them all back.

## 0.9.0 (2026-12-13)
- **Drag & drop:** dragging zips, `.paralives` files, `.dll`s and mod folders onto the window = install,
  just like "＋ Install mod" (queue, overwrite prompt). Several at once work.
  What paramod can't handle (rar, 7z …) shows up as an error under "Downloads".
- **Mod details in Browse:** Double-click (or "Description and files") shows the full description
  (Nexus BBCode and CurseForge HTML are turned into readable text with headings, lists, links and images;
  scripts, iframes and non-http links are thrown out) and the file list with type, version, size and date.
  Pick the file/version you want and install it. Without Nexus Premium, exactly that file opens on
  Nexus ("Mod Manager Download"), for CurseForge `allowModDistribution` still applies.
- New module `paramod_details.py` (Nexus GraphQL `legacyModsByDomain` + `modFiles`, with key fallback to v1).

## 0.8.1 (2026-12-13)
- Display name **ParaMod** (window, header, start menu). Command, package and folder are still called `paramod`.
- The tab bar now sits exactly in the middle, "Paralives Mod Manager · version" is in the bottom right.

## 0.8.0 (2026-12-13)
A unified glass look and a big red button for days when nothing works anymore.
- **Reset everything** in Settings: on request deletes all mods (including disabled ones), all
  script mods including the BepInEx folder, Doorstop files and Configuration Manager, as well as caches (Unity cache
  in the Proton prefix, cache folder next to the mods, Steam's shader cache, paramod's downloads and
  preview images). Every file is listed beforehand, a backup of the mods is offered, and
  nothing is deleted until you type "LÖSCHEN" (or "DELETE" in English). Saves/options/premades, Workshop subscriptions, the
  game itself, API keys and settings always stay. If Paralives is still running, nothing happens at all.
  Also via `paramod reset` (only shows) or `paramod reset --yes [--backup file.zip] [--only …]`.
- **"＋ Install mod"** now sits in the Mods toolbar and looks like everything else. New: `Ctrl+O`.
- **Primary buttons** (Save, Check & save, Install, Search, Get via Nexus …) are now
  milky glass with a slight blue tint instead of garish blue pills. Dangerous buttons are red-tinted glass.
- **No more shadow edge** on the bottom rounded corners of the glass panels: the drop shadow was clipped by the
  layout and looked dirty, it's gone.

## 0.7.0 (2026-12-13)
The Mods tab has grown up (meaning: slightly less chaotic).
- **Search** across name, custom name, Nexus/CurseForge title and author. `Ctrl+F` jumps there.
- **List or tiles** switchable, the choice is remembered. Every mod now has its own
  on/off switch and shows its size.
- **Select:** tick several mods (or, as before, with Ctrl/Shift), at the bottom "All", Enable,
  Disable, Delete.
- **Rename** (F2, right-click or details panel): only the display name changes. Folder, file and
  Nexus/CurseForge link stay, updates still find the mod; an update under a new
  folder name takes the name along.
- **Show in folder:** opens the file manager with the mod selected (freedesktop `ShowItems`, otherwise
  the parent folder). "Open folder" is still there.
- **Backup:** export as a zip with all mods (enabled and disabled), custom names and source (Nexus/CurseForge IDs,
  version), import with the choice "keep existing" or "overwrite". Workshop mods and saves
  stay out. Also via `paramod backup export/import`.
- **Conflicts tab:** duplicate mods, script mods without BepInEx, missing Steam launch option, empty or
  double-nested folders, the same DLL in several plugins, framework mods overwriting each other's files,
  available updates and errors from the BepInEx log. Below that, an honest list of what paramod
  can't detect. Affected mods carry a "!". Also via `paramod check`.

## 0.6.1 (2026-12-12)
- After an update, launching no longer brings the old version that's still running to the front: the old GUI makes way, `install.sh` closes it.

## 0.6.0 (2026-12-12)
- New **Downloads** tab: what's currently downloading or installing, what's in the queue, what's done and what went wrong. All installs go through this queue; errors show up in the list instead of as a popup.
- **English**: paramod speaks German or English (Qt GUI, Tkinter, command line, error messages). Automatically based on the system language, unknown = English, switchable under Settings → "Sprache / Language".
- `paramod search --sort` accepts `popular/downloads/new/updated/name` (the old German values still work).

## 0.5.3 (2026-12-12)
- Nexus links with spaces in the file name download again.
- Errors during an `nxm://` download always end up in `~/.local/share/paramod/nxm.log`.

## 0.5.2 (2026-12-12)
- `nxm://` clicks go to an already running GUI and end up in a queue there.
- Game content that Paralives itself creates as `*.mod` folders (`Local.mod`, `MyOptions.mod` …) is hidden.
- Note that the Nexus button is called "Vortex" or "Mod Manager Download".

## 0.5.1 (2026-12-12)
- Removing and disabling really catch BepInEx plugins and configs.
- Dropdowns and menus in the glass look.

## 0.5.0 (2026-12-12)
- New **Browse** tab: search mods from Nexus Mods (GraphQL API v2) and CurseForge right inside paramod.
- Real Nexus categories for Paralives, category filter fixed.
- CurseForge downloads only from CurseForge's own hosts, the author lock (`allowModDistribution`) is respected.

## 0.4.0 (2026-12-12)
- Qt GUI (PySide6) with a glass look and a preview image per mod. Tkinter stays as a fallback.

## 0.3.0 (2026-12-12)
- Nexus Mods integration: API key, `nxm://` handler, update check, detection via MD5.
- Steam Workshop subscriptions with titles, unsubscribe via the Steam client.
- AI notice in the README.

## 0.2.0 (2026-12-12)
- Graphical interface (Tkinter), `install.sh` and menu entry.
- Install BepInEx 5 and the Configuration Manager automatically from GitHub.

## 0.1.0 (2026-12-12)
- First prototype: find paths, install, list, enable/disable and remove mods.
- MIT license.
