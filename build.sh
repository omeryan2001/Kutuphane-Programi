#!/bin/bash
set -eu
cd "$(dirname "$0")"
test "$(dpkg --print-architecture)" = amd64
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
d="$work/pkg"
p="$d/opt/kutuphane-programi"
mkdir -p "$d"/{DEBIAN,usr/bin,usr/share/{applications,pixmaps,doc/kutuphane-programi}} "$p"
cp -r kutuphane main.py "$p/"
if [ -z "${VENDOR:-}" ]; then
  VENDOR="$work/lib"
  python3 -m pip install --target "$VENDOR" --only-binary=:all: PySide6-Essentials==6.12.1
fi
(
 cd "$VENDOR"
 cp -r shiboken6 "$p/"
 cp -r --parents PySide6/{__init__.py,libpyside6.abi3.so.*,Qt{Core,Gui,Widgets,Network,DBus,Svg}.abi3.so} \
 PySide6/Qt/lib/{libicu*.so.73,libQt6{Core,Gui,Network,Widgets,DBus,WaylandClient,XcbQpa,Svg}.so.6} \
 PySide6/Qt/plugins/{platforms/libq{xcb,wayland,offscreen}.so,wayland-shell-integration/libxdg-shell.so,wayland-decoration-client,wayland-graphics-integration-client/libqt-plugin-wayland-egl.so,xcbglintegrations,platforminputcontexts/lib{compose,ibus}platforminputcontextplugin.so,imageformats/libq{gif,ico,jpeg,svg,webp}.so,iconengines,tls,platformthemes/libqxdgdesktopportal.so} "$p/"
)
find "$p" -name __pycache__ -type d -prune -exec rm -rf {} +
units="$d/usr/lib/systemd/user"
mkdir -p "$units/timers.target.wants"
cp kutuphane-gunluk.service kutuphane-gunluk.timer "$units/"
ln -s ../kutuphane-gunluk.timer "$units/timers.target.wants/kutuphane-gunluk.timer"
cp kutuphane-programi.desktop "$d/usr/share/applications/"
cp README.md "$d/usr/share/doc/kutuphane-programi/"
cp /usr/share/common-licenses/{LGPL-3,GPL-3} "$d/usr/share/doc/kutuphane-programi/"
cat > "$d/usr/bin/kutuphane-programi" <<'END'
#!/bin/sh
umask 077
unset PYTHONHOME QT_PLUGIN_PATH QT_QPA_PLATFORM_PLUGIN_PATH
export QT_API=pyside6
exec /usr/bin/python3 -EsB /opt/kutuphane-programi/main.py "$@"
END
cat > "$d/DEBIAN/control" <<END
Package: kutuphane-programi
Version: 1.7-11
Section: education
Priority: optional
Architecture: amd64
Maintainer: KTP <kutuphane@localhost>
Installed-Size: $(du -sk "$d/opt" | cut -f1)
Depends: python3 (>= 3.10), python3 (<< 3.15), python3-matplotlib, python3-openpyxl, libc6 (>= 2.34), libstdc++6, libgl1, libegl1, libdbus-1-3, libfontconfig1, libglib2.0-0t64, libxkbcommon-x11-0, libxcb-cursor0, libxcb-icccm4, libxcb-keysyms1, libxcb-randr0, libxcb-shape0, libxcb-sync1, libxcb-xfixes0, libx11-xcb1, libwayland-client0, libwayland-cursor0, libwayland-egl1, libatomic1, libzstd1
Description: Kütüphane Programı
 Local school library and lending management with SQLite.
END
chmod -R u+rwX,go+rX "$d"
find "$d" -type f -exec chmod 644 {} +
chmod 755 "$d/usr/bin/kutuphane-programi"
dpkg-deb --root-owner-group -Zxz -z3 --build "$d" ../kutuphane-programi_1.7-11_amd64.deb
