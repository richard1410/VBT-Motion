#!/bin/sh
# Monta o pacote .deb a partir de dist/VBT-Motion, que o PyInstaller fez. Uso: sh app/instalador/deb.sh 5.3
set -e
RAIZ=$(mktemp -d)
mkdir -p "$RAIZ/DEBIAN" "$RAIZ/opt" "$RAIZ/usr/bin" "$RAIZ/usr/share/applications" "$RAIZ/usr/share/icons/hicolor/256x256/apps" "$RAIZ/usr/share/doc/vbt-motion" saida
cp -r dist/VBT-Motion "$RAIZ/opt/vbt-motion"
ln -s /opt/vbt-motion/VBT-Motion "$RAIZ/usr/bin/vbt-motion"
cp app/mocap.png "$RAIZ/usr/share/icons/hicolor/256x256/apps/vbt-motion.png"
cp LICENSE "$RAIZ/usr/share/doc/vbt-motion/copyright"
cat > "$RAIZ/usr/share/applications/vbt-motion.desktop" <<FIM
[Desktop Entry]
Type=Application
Name=VBT-Motion
Comment=Body tracking with a webcam or phone
Comment[pt_BR]=Captura de movimento com webcam ou celular
Exec=/opt/vbt-motion/VBT-Motion
Icon=vbt-motion
Categories=AudioVideo;Video;
StartupWMClass=VBT-Motion
FIM
cat > "$RAIZ/DEBIAN/control" <<FIM
Package: vbt-motion
Version: $1
Architecture: amd64
Maintainer: richard1410 <290038828+richard1410@users.noreply.github.com>
Homepage: https://github.com/richard1410/VBT-Motion
Section: video
Priority: optional
Installed-Size: $(du -sk "$RAIZ/opt" | cut -f1)
Depends: libc6 (>= 2.35), libegl1, libgl1, libgles2, libdbus-1-3, libfontconfig1, libxkbcommon0, libxkbcommon-x11-0, libxcb-cursor0, libxcb-icccm4, libxcb-image0, libxcb-keysyms1, libxcb-randr0, libxcb-render-util0, libxcb-shape0, libxcb-xinerama0, libxcb-xkb1
Recommends: adb
Description: Body tracking with a webcam or phone
 For VRChat and other SteamVR games, VSeeFace, Warudo and Blender.
FIM
# ícone na área de trabalho de quem instalou, como no Windows
cat > "$RAIZ/DEBIAN/postinst" <<'FIM'
#!/bin/sh
set -e
QUEM=${SUDO_USER:-$(id -nu "${PKEXEC_UID:-0}" 2>/dev/null || true)}
if [ "$1" = configure ] && [ -z "$2" ] && [ -n "$QUEM" ] && [ "$QUEM" != root ]; then
  MESA=$(runuser -u "$QUEM" -- xdg-user-dir DESKTOP 2>/dev/null || true)
  if [ -d "$MESA" ] && [ "$MESA" != "$(getent passwd "$QUEM" | cut -d: -f6)" ]; then
    runuser -u "$QUEM" -- install -m 755 /usr/share/applications/vbt-motion.desktop "$MESA/vbt-motion.desktop" || true
    runuser -u "$QUEM" -- gio set "$MESA/vbt-motion.desktop" metadata::trusted true 2>/dev/null || true
  fi
fi
FIM
cat > "$RAIZ/DEBIAN/postrm" <<'FIM'
#!/bin/sh
set -e
if [ "$1" = remove ] || [ "$1" = purge ]; then
  for f in /home/*/*/vbt-motion.desktop; do
    if grep -qs "Exec=/opt/vbt-motion/" "$f"; then rm -f "$f"; fi
  done
fi
exit 0
FIM
chmod 755 "$RAIZ/DEBIAN/postinst" "$RAIZ/DEBIAN/postrm" "$RAIZ"
dpkg-deb --root-owner-group -Zzstd -z10 --build "$RAIZ" saida/VBT-Motion.deb
rm -rf "$RAIZ"
