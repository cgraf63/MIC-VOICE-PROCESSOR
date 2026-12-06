#!/usr/bin/env bash
# Installation auf Raspberry Pi OS (Bookworm/Trixie, empfohlen: Lite ohne Desktop).
# Aufruf im Repo-Ordner:  sudo ./deploy/install.sh
set -euo pipefail

[ "$(id -u)" -eq 0 ] || { echo "Bitte mit sudo ausführen."; exit 1; }
REPO="$(cd "$(dirname "$0")/.." && pwd)"
DEST=/opt/voiceproc

echo "==> Pakete"
apt-get update
apt-get install -y python3 python3-venv python3-pip python3-numpy python3-scipy libportaudio2

echo "==> Benutzer voiceproc (Gruppe audio)"
id voiceproc >/dev/null 2>&1 || useradd --system --home /var/lib/voiceproc --shell /usr/sbin/nologin -G audio voiceproc

echo "==> Dateien nach $DEST"
mkdir -p "$DEST"
rm -rf "$DEST/backend" "$DEST/web"
cp -r "$REPO/backend" "$REPO/web" "$DEST/"

echo "==> Python-Umgebung"
[ -d "$DEST/venv" ] || python3 -m venv --system-site-packages "$DEST/venv"
"$DEST/venv/bin/pip" install --quiet --upgrade sounddevice

echo "==> Einstellungen /etc/default/voiceproc"
if [ ! -f /etc/default/voiceproc ]; then
  BLOCK=256
  grep -q "Raspberry Pi 4\|Raspberry Pi 5" /proc/device-tree/model 2>/dev/null && BLOCK=128
  cat > /etc/default/voiceproc <<EOF
# Argumente für den Dienst. Danach: sudo systemctl restart voiceproc
VOICEPROC_ARGS=--device Scarlett --in-channel 1 --block $BLOCK --port 8080 --state /var/lib/voiceproc/state.json
EOF
fi

echo "==> Dienst"
cp "$REPO/deploy/voiceproc.service" /etc/systemd/system/voiceproc.service
systemctl daemon-reload
systemctl enable --now voiceproc
sleep 2
systemctl --no-pager --lines=8 status voiceproc || true

IP=$(hostname -I | awk '{print $1}')
echo
echo "Fertig. Oberfläche: http://$IP:8080/"
echo "Audiogeräte anzeigen:  cd $DEST/backend && sudo -u voiceproc ../venv/bin/python -m voiceproc --list-devices"
echo "Log ansehen:           journalctl -u voiceproc -f"
