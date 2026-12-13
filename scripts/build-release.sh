#!/usr/bin/env sh
# Baut das Release-Archiv aus einem Git-Stand (Standard: HEAD).
#   scripts/build-release.sh [ref]
# Ergebnis: dist/paramod-<version>.tar.gz und dist/paramod-<version>.tar.gz.sha256
# Die Version kommt aus paramod.py (__version__), nicht aus dem Tag. Passt beides nicht, meckert der Workflow.
set -eu
cd "$(dirname "$0")/.."
REF=${1:-HEAD}
VERSION=$(git show "$REF:paramod.py" | sed -n 's/^__version__ = "\(.*\)"/\1/p')
[ -n "$VERSION" ] || { echo "Keine __version__ in paramod.py gefunden." >&2; exit 1; }
NAME="paramod-$VERSION"
mkdir -p dist
# .gitattributes (export-ignore) hält .github/ und scripts/ aus dem Archiv raus.
git archive --format=tar --prefix="$NAME/" "$REF" | gzip -9n > "dist/$NAME.tar.gz"
(cd dist && sha256sum "$NAME.tar.gz" > "$NAME.tar.gz.sha256")
echo "dist/$NAME.tar.gz"
