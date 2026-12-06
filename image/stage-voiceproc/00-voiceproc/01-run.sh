#!/bin/bash -e
# Läuft auf dem Build-Host; ROOTFS_DIR ist das Dateisystem des Images.
# files/ wird vom GitHub-Workflow mit backend/, web/ und deploy/ befüllt.

install -d "${ROOTFS_DIR}/opt/voiceproc"
cp -r files/backend files/web "${ROOTFS_DIR}/opt/voiceproc/"
find "${ROOTFS_DIR}/opt/voiceproc" -name __pycache__ -prune -exec rm -rf {} +
install -m 644 files/deploy/voiceproc.service "${ROOTFS_DIR}/etc/systemd/system/voiceproc.service"
install -m 644 files/deploy/voiceproc.default "${ROOTFS_DIR}/etc/default/voiceproc"

on_chroot << CHROOT
id voiceproc >/dev/null 2>&1 || useradd --system --home /var/lib/voiceproc --shell /usr/sbin/nologin -G audio voiceproc
python3 -m venv --system-site-packages /opt/voiceproc/venv
/opt/voiceproc/venv/bin/pip install --no-cache-dir sounddevice
/opt/voiceproc/venv/bin/python -c "import numpy, scipy, sounddevice"
systemctl enable voiceproc
systemctl enable avahi-daemon
CHROOT
