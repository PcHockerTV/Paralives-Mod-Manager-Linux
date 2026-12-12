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
    rm -f "$BIN/paramod" "$APPS/paramod.desktop"
    rm -f "$LIB/paramod.py" "$LIB/paramod_gui.py"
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
cp "$HERE/paramod.py" "$HERE/paramod_gui.py" "$LIB/"
cat > "$BIN/paramod" <<WRAP
#!/usr/bin/env sh
exec python3 "$LIB/paramod.py" "\$@"
WRAP
chmod +x "$BIN/paramod"
sed "s|@EXEC@|$BIN/paramod gui|" "$HERE/paramod.desktop" > "$APPS/paramod.desktop"
command -v update-desktop-database >/dev/null && update-desktop-database "$APPS" 2>/dev/null || true

echo "Installiert. Start: im Anwendungsmenü 'paramod' oder im Terminal 'paramod gui'."
case ":$PATH:" in *":$BIN:"*) ;; *) echo "Achtung: $BIN ist nicht in deinem PATH." ;; esac
