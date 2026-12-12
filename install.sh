#!/usr/bin/env sh
# paramod für den aktuellen Nutzer installieren (kein root nötig).
#   ./install.sh            installieren/aktualisieren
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
    rm -f "$LIB/paramod.py" "$LIB/paramod_gui.py" "$LIB/paramod_nexus.py"
    rmdir "$LIB" 2>/dev/null || true
    echo "paramod entfernt. Mods und ~/.local/share/paramod bleiben."
    exit 0
fi

command -v python3 >/dev/null || { echo "python3 fehlt. Ernsthaft?"; exit 1; }
if ! python3 -c "import tkinter" 2>/dev/null; then
    echo "Hinweis: Für die GUI fehlt Tkinter. Nachinstallieren mit:"
    echo "  Debian/Ubuntu/Mint: sudo apt install python3-tk"
    echo "  Fedora:             sudo dnf install python3-tkinter"
    echo "  Arch/Manjaro:       sudo pacman -S tk"
    echo "Die Kommandozeile geht auch ohne."
fi

mkdir -p "$LIB" "$BIN" "$APPS"
cp "$HERE/paramod.py" "$HERE/paramod_gui.py" "$HERE/paramod_nexus.py" "$LIB/"
cat > "$BIN/paramod" <<WRAP
#!/usr/bin/env sh
exec python3 "$LIB/paramod.py" "\$@"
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
