# Kommandozeile

[← zurück zum README](../README.md)

## Mods
```bash
paramod where                         # erkannte Pfade anzeigen
paramod install ~/Downloads/mod.zip   # .zip, Ordner, .paralives oder .dll (--keep-name: kein .mod anhängen)
paramod list
paramod disable MeinMod
paramod enable MeinMod
paramod remove MeinMod
paramod rename MeinMod.mod "Mein Lieblingssofa"   # nur Anzeigename, ohne Text: zurücksetzen
paramod check                         # Konflikte & kaputte Mods suchen (ohne die in der GUI ignorierten)
paramod check --all                   # … inklusive ignorierter
paramod check --unignore-all          # alle ignorierten wieder einblenden
paramod profile list                  # Profile, * = aktiv
paramod profile create Test --switch  # neues, leeres Profil (--copy: Mods des aktiven übernehmen)
paramod profile switch Hauptprofil    # wechseln (Name oder ID; Spiel vorher beenden)
paramod profile rename Test "Nur Möbel"
paramod profile duplicate "Nur Möbel" # Kopie (optional mit neuem Namen)
paramod profile delete "Nur Möbel"    # Profil weg, Mods bleiben
paramod backup export ~/mods.zip      # alle Mods + Namen + Quellen sichern (ohne Ziel: Datum im Namen)
paramod backup import ~/mods.zip      # einspielen, vorhandene bleiben (--overwrite: ersetzen)
paramod --mods-dir /pfad/zu/Mods list # Auto-Erkennung überschreiben (auch --game-dir)
paramod gui                           # Oberfläche starten (--tk: Tkinter-Notlösung)
```

## Loader
```bash
paramod loader status                 # Loader + Steam-Startoption prüfen
paramod loader install all            # alles Empfohlene, was fehlt
paramod loader install bepinex        # neueste BepInEx-5-Version von GitHub
paramod loader install configmanager  # Configuration Manager (zieht BepInEx mit)
paramod loader uninstall bepinex      # nur Loader-Dateien, Plugins/Configs bleiben
```

## Nexus Mods
```bash
paramod nexus key <KEY>               # Nexus-API-Key prüfen und speichern (ohne Argument: Status)
paramod nexus register                # paramod als nxm://-Handler eintragen
paramod nexus check                   # Updates suchen
paramod nexus update CozyKitchen.mod  # Update holen (ohne Premium: öffnet die Dateiseite)
paramod nexus link MeinMod https://www.nexusmods.com/paralives/mods/123
paramod nexus identify                # manuell installierte Nexus-Zips per MD5 erkennen
paramod search kitchen                # Nexus durchsuchen (--source curseforge, --sort Downloads, --page 2)
```

## CurseForge
```bash
paramod curseforge key <KEY>          # CurseForge-API-Key prüfen und speichern
paramod curseforge install <ID>       # CurseForge-Mod per ID installieren
paramod curseforge check              # CurseForge-Updates suchen (eine Anfrage für alle)
paramod curseforge update <Name>      # Update holen
```

## Steam Workshop
```bash
paramod workshop list                 # Workshop-Abos mit Titel
paramod workshop unsubscribe <ID>     # Workshop-Seite im Steam-Client öffnen, dort kündigen
```
