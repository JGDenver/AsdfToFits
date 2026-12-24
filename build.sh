#!/bin/zsh
# Rebuilds "dist/ASDF to FITS.app" from asdf_to_fits.py.
set -e
cd "$(dirname "$0")"
PKGS=(asdf asdf_astropy asdf_standard asdf_transform_schemas asdf_coordinates_schemas
      asdf_wcs_schemas rad roman_datamodels gwcs)
ARGS=()
for p in $PKGS; do ARGS+=(--collect-all $p); done
.venv/bin/pyinstaller --noconfirm --clean --windowed \
  --name "ASDF to FITS" \
  --osx-bundle-identifier com.local.asdftofits \
  --icon icon.icns \
  $ARGS \
  asdf_to_fits.py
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
