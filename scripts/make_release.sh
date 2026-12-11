#!/bin/sh
# Builds the download package: release/sudorank-<version>.zip
# It holds the backend, the already-built web page, the start scripts and the docs,
# so whoever runs it needs Python but not Node.
#   ./scripts/make_release.sh
set -e
cd "$(dirname "$0")/.."
VERSION=$(node -p "require('./frontend/package.json').version")
NAME="sudorank-v$VERSION"
OUT="release/$NAME"

# Refuse to package a dirty or untested tree by accident.
(cd frontend && npm run lint && npm test && npm run build)
(cd backend && ./venv/bin/python -m pytest -q -p no:warnings)

rm -rf release && mkdir -p "$OUT/backend" "$OUT/frontend"
cp -R frontend/dist "$OUT/frontend/dist"
cp backend/requirements.txt backend/requirements-postgres.txt "$OUT/backend/"
cp -R backend/app "$OUT/backend/app"
find "$OUT" -name __pycache__ -type d -prune -exec rm -rf {} +
cp README.md RELEASE_NOTES.md start.sh start.bat "$OUT/"
[ -d docs ] && cp -R docs "$OUT/docs"
(cd release && zip -qr "$NAME.zip" "$NAME" && shasum -a 256 "$NAME.zip" > "$NAME.zip.sha256")
echo "Built release/$NAME.zip"; cat "release/$NAME.zip.sha256"
