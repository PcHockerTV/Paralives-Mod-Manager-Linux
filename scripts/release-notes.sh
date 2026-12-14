#!/usr/bin/env sh
# Gibt die Release-Notes für eine Version aus (Markdown, DE + EN).
#   scripts/release-notes.sh 0.9.0
# Nimmt docs/release-notes/v<version>.md, falls vorhanden, sonst den passenden Abschnitt aus
# CHANGELOG.md (Englisch) und CHANGELOG.de.md (Deutsch).
# Davor steht immer die Installationsanleitung.
set -eu
cd "$(dirname "$0")/.."
V=${1:?Version fehlt, z. B. 0.9.0}
REPO=${GITHUB_REPOSITORY:-PcHockerTV/Paralives-Mod-Manager-Linux}
URL="https://github.com/$REPO/releases/download/v$V/paramod-$V.tar.gz"
cat <<NOTES
## Installation

**Deutsch:** Archiv herunterladen, entpacken, \`install.sh\` ausführen. Kein root nötig.
**English:** Download the archive, extract it, run \`install.sh\`. No root needed.

\`\`\`bash
curl -LO $URL
tar xzf paramod-$V.tar.gz
cd paramod-$V
./install.sh
paramod gui
\`\`\`

Aktualisieren / Updating: neues Archiv laden und wieder \`./install.sh\` ausführen (Mods und Einstellungen bleiben).
Entfernen / Uninstall: \`./install.sh --remove\`. Prüfsumme / checksum: \`sha256sum -c paramod-$V.tar.gz.sha256\`.

NOTES
if [ -f "docs/release-notes/v$V.md" ]; then
    cat "docs/release-notes/v$V.md"
else
    section() {
        awk -v v="$V" '
            $0 ~ "^## " v "( |$)" { on = 1; next }
            on && /^## / { exit }
            on { print }
        ' "$1"
    }
    echo "## Changes"
    echo
    section CHANGELOG.md
    if [ -f CHANGELOG.de.md ]; then
        echo
        echo "## Änderungen"
        echo
        section CHANGELOG.de.md
    fi
fi
