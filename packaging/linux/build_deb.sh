#!/usr/bin/env bash
# Build the Debian/Ubuntu package of DLS GUI from the cx_Freeze build.
#   packaging/linux/build_deb.sh <version> <cx_Freeze build folder> <output .deb>
# Installs the program in /opt/dls-gui, the command /usr/bin/dls-gui and a menu entry.
set -euo pipefail

VERSION="$1"
BUILD_DIR="$2"
OUTPUT="$3"

PKG="$(mktemp -d)/dls-gui"
mkdir -p "$PKG/DEBIAN" "$PKG/opt/dls-gui" "$PKG/usr/bin" "$PKG/usr/share/applications"

cp -a "$BUILD_DIR"/. "$PKG/opt/dls-gui/"
ln -s /opt/dls-gui/DLS_GUI "$PKG/usr/bin/dls-gui"

cat > "$PKG/usr/share/applications/dls-gui.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=DLS GUI
Comment=Dynamic Light Scattering data analysis
Exec=/opt/dls-gui/DLS_GUI
Path=/opt/dls-gui
Terminal=false
Categories=Science;Education;
EOF

SIZE_KB="$(du -sk "$PKG/opt" | cut -f1)"
cat > "$PKG/DEBIAN/control" <<EOF
Package: dls-gui
Version: ${VERSION}
Section: science
Priority: optional
Architecture: amd64
Installed-Size: ${SIZE_KB}
Depends: libc6, libx11-6, libxft2, libxss1, libfontconfig1, libfreetype6, xdg-utils
Maintainer: DLS GUI <https://github.com/mattiamerlo-bot/DLS_GUI>
Homepage: https://github.com/mattiamerlo-bot/DLS_GUI
Description: DLS GUI - Dynamic Light Scattering data analysis
 Analysis of DLS intensity autocorrelation data with the cumulant expansion
 and the CONTIN, NNLS, REPES and DYNALS regularization methods.
EOF

chmod -R u=rwX,go=rX "$PKG"
chmod 755 "$PKG/opt/dls-gui/DLS_GUI"
dpkg-deb --root-owner-group --build "$PKG" "$OUTPUT"
echo "Built $OUTPUT"
