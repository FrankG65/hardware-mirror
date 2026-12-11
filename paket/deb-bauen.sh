#!/usr/bin/env bash
# Baut das Debian-Paket (läuft auf Ubuntu ab 16.04 und Debian ab 10).
# Aufruf: cd "<Repository>" && paket/deb-bauen.sh   → dist/hardware-mirror_<Version>_all.deb
set -euo pipefail
cd "$(dirname "$0")/.."
VERSION=$(python3 -c "import hardware_mirror; print(hardware_mirror.VERSION)")
ROH=$(mktemp -d)
trap 'rm -rf "$ROH"' EXIT
install -d "$ROH/DEBIAN" "$ROH/usr/share/hardware-mirror" "$ROH/usr/bin" \
  "$ROH/usr/share/applications" "$ROH/usr/share/icons/hicolor/scalable/apps" "$ROH/usr/share/doc/hardware-mirror"
cp -r hardware_mirror hardware-mirror-starten "$ROH/usr/share/hardware-mirror/"
find "$ROH/usr/share/hardware-mirror" -name "__pycache__" -prune -exec rm -rf {} +
chmod 755 "$ROH/usr/share/hardware-mirror/hardware-mirror-starten"
cat > "$ROH/usr/bin/hardware-mirror" <<'SKRIPT'
#!/bin/sh
exec /usr/bin/python3 -B /usr/share/hardware-mirror/hardware-mirror-starten "$@"
SKRIPT
chmod 755 "$ROH/usr/bin/hardware-mirror"
install -m 644 daten/hardware-mirror.desktop "$ROH/usr/share/applications/"
install -m 644 daten/hardware-mirror.svg "$ROH/usr/share/icons/hicolor/scalable/apps/"
install -m 644 LICENSE "$ROH/usr/share/doc/hardware-mirror/copyright"
gzip -9n -c CHANGELOG.md > "$ROH/usr/share/doc/hardware-mirror/changelog.gz"
chmod -R u+rwX,go+rX,go-w "$ROH"
GROESSE=$(du -sk "$ROH/usr" | cut -f1)
cat > "$ROH/DEBIAN/control" <<STEUER
Package: hardware-mirror
Version: $VERSION
Architecture: all
Maintainer: FrankG65 <166190465+FrankG65@users.noreply.github.com>
Installed-Size: $GROESSE
Depends: python3 (>= 3.5), python3-gi, python3-gi-cairo, gir1.2-gtk-3.0
Recommends: pciutils, usbutils, policykit-1 | pkexec
Suggests: smartmontools, lm-sensors, mangohud, gir1.2-gtklayershell-0.1
Section: utils
Priority: optional
Homepage: https://github.com/FrankG65/hardware-mirror
Description: Hardware-Übersicht und Sensormonitor im Stil von HWiNFO
 Zeigt alle Sensoren (Temperaturen, Spannungen, Lüfter, Leistung, Takt,
 Auslastung) mit Minimum, Maximum und Durchschnitt, dazu ein Hardware-Inventar
 mit Bericht, CSV-Protokoll und ein HUD-Fenster. Liest nur, verändert nichts.
STEUER
cat > "$ROH/DEBIAN/prerm" <<'VORHER'
#!/bin/sh
# Bytecode-Reste (falls das Programm je ohne -B als root lief) mit entfernen
rm -rf /usr/share/hardware-mirror/hardware_mirror/__pycache__
exit 0
VORHER
chmod 755 "$ROH/DEBIAN/prerm"
mkdir -p dist
# xz statt zstd, damit auch dpkg von Ubuntu 16.04 und Debian 10 das Paket öffnen kann
fakeroot dpkg-deb -Zxz --build "$ROH" "dist/hardware-mirror_${VERSION}_all.deb" >/dev/null
echo "dist/hardware-mirror_${VERSION}_all.deb"
