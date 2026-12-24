#!/bin/zsh
# macOS: rebuilds "dist/ASDF to FITS.app" with build.py, then installs it in /Applications.
set -e
cd "$(dirname "$0")"
.venv/bin/python build.py
# Install the finished app into /Applications and sign it there.
# Keep this project out of iCloud-synced folders (Documents, Desktop): iCloud adds file
# attributes that break code signing, and syncing the build files bogs down Finder.
DEST="/Applications/ASDF to FITS.app"
rm -rf "$DEST"
ditto --norsrc --noextattr --noqtn "dist/ASDF to FITS.app" "$DEST"
xattr -cr "$DEST"
chflags -R nohidden "$DEST"
codesign -s - --force --deep "$DEST"
codesign --verify --deep --strict "$DEST"
echo "Installed: $DEST"
