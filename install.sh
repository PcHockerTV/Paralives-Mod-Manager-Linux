#!/usr/bin/env sh
# paramod für den aktuellen Nutzer installieren (kein root nötig).
#   ./install.sh            installieren/aktualisieren
#   ./install.sh --no-qt    ohne PySide6 (dann gibt's nur die schlichte Tkinter-GUI)
#   ./install.sh --remove   wieder entfernen (deine Mods und Einstellungen bleiben)
set -eu
HERE=$(cd "$(dirname "$0")" && pwd)
LIB="${XDG_DATA_HOME:-$HOME/.local/share}/paramod/app"
BIN="$HOME/.local/bin"
APPS="${XDG_DATA_HOME:-$HOME/.local/share}/applications"

if [ "${1:-}" = "--remove" ]; then
    if command -v xdg-mime >/dev/null && [ "$(xdg-mime query default x-scheme-handler/nxm 2>/dev/null)" = "paramod-nxm.desktop" ]; then
        echo "Hinweis: nxm://-Links haben jetzt keinen Öffner mehr."
    fi
    rm -f "$BIN/paramod" "$APPS/paramod.desktop" "$APPS/paramod-nxm.desktop"
    rm -f "$LIB/paramod.py" "$LIB/paramod_gui.py" "$LIB/paramod_nexus.py" "$LIB/paramod_qt.py" "$LIB/paramod_previews.py" "$LIB/paramod_browse.py" "$LIB/paramod_curseforge.py" "$LIB/paramod_i18n.py" "$LIB/paramod_backup.py" "$LIB/paramod_check.py" "$LIB/paramod_reset.py" "$LIB/paramod_details.py" "$LIB/paramod_profiles.py" "$LIB/paramod_log.py" "$LIB/paramod_scan.py" "$LIB/paramod_glass.py"
    rm -rf "$LIB/venv"
    rmdir "$LIB" 2>/dev/null || true
    echo "paramod entfernt. Mods und ~/.local/share/paramod bleiben."
    exit 0
fi

command -v python3 >/dev/null || { echo "python3 fehlt. Ernsthaft?"; exit 1; }
mkdir -p "$LIB" "$BIN" "$APPS"
cp "$HERE/paramod.py" "$HERE/paramod_gui.py" "$HERE/paramod_nexus.py" "$HERE/paramod_qt.py" \
   "$HERE/paramod_previews.py" "$HERE/paramod_browse.py" "$HERE/paramod_curseforge.py" "$HERE/paramod_i18n.py" \
   "$HERE/paramod_backup.py" "$HERE/paramod_check.py" "$HERE/paramod_reset.py" "$HERE/paramod_details.py" "$HERE/paramod_profiles.py" "$HERE/paramod_log.py" "$HERE/paramod_scan.py" "$HERE/paramod_glass.py" "$LIB/"

# Qt-Oberfläche (Glas-Look, Vorschaubilder) braucht PySide6. Reihenfolge: Systempaket nehmen, wenn da,
# sonst eine eigene venv unter $LIB/venv (kein sudo, fasst dein System-Python nicht an).
PY=python3
if [ "${1:-}" = "--no-qt" ]; then
    echo "Ohne Qt. Die GUI ist dann die schlichte Tkinter-Variante."
elif python3 -c "import PySide6" 2>/dev/null; then
    echo "PySide6 vom System gefunden. Glas-Look geht."
elif [ -x "$LIB/venv/bin/python" ] && "$LIB/venv/bin/python" -c "import PySide6" 2>/dev/null; then
    PY="$LIB/venv/bin/python"
    "$PY" -m pip install -q --disable-pip-version-check --upgrade PySide6 >/dev/null 2>&1 || true
    echo "PySide6 in $LIB/venv ist da."
else
    echo "Lade PySide6 (Qt, ca. 100–200 MB) in $LIB/venv …"
    if python3 -m venv "$LIB/venv" 2>/dev/null && "$LIB/venv/bin/python" -m pip install -q --disable-pip-version-check PySide6; then
        PY="$LIB/venv/bin/python"
        echo "PySide6 installiert."
    else
        rm -rf "$LIB/venv"
        echo "PySide6 ging nicht (fehlt python3-venv? Kein Netz?). Alternativ per Paketmanager:"
        echo "  Debian 13 / neuere Ubuntus: sudo apt install python3-pyside6.qtwidgets"
        echo "  Fedora:                  sudo dnf install python3-pyside6"
        echo "  Arch/Manjaro/SteamOS:    sudo pacman -S pyside6"
        echo "Bis dahin startet die schlichte Tkinter-GUI."
    fi
fi
if [ "$PY" = python3 ] && ! python3 -c "import PySide6" 2>/dev/null && ! python3 -c "import tkinter" 2>/dev/null; then
    echo "Hinweis: Für die Ersatz-GUI fehlt auch Tkinter:"
    echo "  Debian/Ubuntu/Mint: sudo apt install python3-tk"
    echo "  Fedora:             sudo dnf install python3-tkinter"
    echo "  Arch/Manjaro:       sudo pacman -S tk"
    echo "Die Kommandozeile geht auch ohne."
fi

# Läuft noch eine alte paramod-Oberfläche, würde der nächste Start nur sie nach vorn holen
# (eine Instanz für nxm-Links). Also beenden, damit wirklich die neue Version startet.
if pkill -u "$(id -u)" -f "$LIB/paramod.py gui" 2>/dev/null; then
    echo "Alte paramod-Oberfläche beendet, damit die neue Version startet."
fi

cat > "$BIN/paramod" <<WRAP
#!/usr/bin/env sh
exec "$PY" "$LIB/paramod.py" "\$@"
WRAP
chmod +x "$BIN/paramod"
sed "s|@EXEC@|$BIN/paramod gui|" "$HERE/paramod.desktop" > "$APPS/paramod.desktop"
command -v update-desktop-database >/dev/null && update-desktop-database "$APPS" 2>/dev/null || true

# nxm://-Links von Nexus ("Mod Manager Download"): nur eintragen, wenn noch kein anderes Programm
# zuständig ist. Einen fremden Handler (Vortex/MO2 unter Wine o. ä.) klaue ich nicht ungefragt.
NXM_NOW=$(command -v xdg-mime >/dev/null && xdg-mime query default x-scheme-handler/nxm 2>/dev/null || true)
if [ -z "$NXM_NOW" ] || [ "$NXM_NOW" = "paramod-nxm.desktop" ]; then
    "$BIN/paramod" nexus register >/dev/null 2>&1 && echo "nxm://-Links (Nexus „Mod Manager Download“) gehen jetzt an paramod." \
        || echo "nxm://-Handler nicht eingetragen (xdg-utils fehlt?). Später: paramod nexus register"
else
    echo "nxm://-Links gehen derzeit an $NXM_NOW. Für paramod: 'paramod nexus register'."
fi

echo "Installiert. Start: im Anwendungsmenü 'paramod' oder im Terminal 'paramod gui'."
case ":$PATH:" in *":$BIN:"*) ;; *) echo "Achtung: $BIN ist nicht in deinem PATH." ;; esac
