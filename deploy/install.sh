#!/usr/bin/env bash
# ============================================================
# MIC VOICE PROCESSOR - installation on Raspberry Pi OS (Lite recommended)
#
#   sudo ./deploy/install.sh                 in the cloned repo: installs to
#                                            /opt/voiceproc (git checkout, so the
#                                            update from the UI works) and starts it
#   sudo ./deploy/install.sh --image         during the image build in a chroot:
#                                            as above, but starts nothing
#   sudo /opt/voiceproc/deploy/install.sh --system-files
#                                            only services, update helper and sudo rule
#                                            (called by the update itself)
# ============================================================
set -Eeuo pipefail
trap 'echo "ERROR: install.sh line $LINENO: $BASH_COMMAND" >&2' ERR

MODE="${1:-install}"
case "$MODE" in install|--image|--system-files) ;; *) echo "unknown option: $MODE"; exit 2 ;; esac
[ "$(id -u)" -eq 0 ] || { echo "Please run with sudo."; exit 1; }

SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
APP=/opt/voiceproc
APP_USER=voiceproc
REMOTE="${VOICEPROC_REMOTE:-https://github.com/cgraf63/MIC-VOICE-PROCESSOR.git}"

step() { echo; echo "==> $*"; }


system_files() {
    step "Services, update helper, sudo rule"
    install -m 644 "$APP/deploy/voiceproc.service" /etc/systemd/system/voiceproc.service
    install -m 644 "$APP/deploy/voiceproc-update.service" /etc/systemd/system/voiceproc-update.service
    install -m 755 "$APP/deploy/voiceproc-update" /usr/local/sbin/voiceproc-update
    install -m 440 "$APP/deploy/sudoers-voiceproc" /etc/sudoers.d/010_voiceproc.new
    if visudo -cf /etc/sudoers.d/010_voiceproc.new >/dev/null; then
        mv -f /etc/sudoers.d/010_voiceproc.new /etc/sudoers.d/010_voiceproc
    else
        rm -f /etc/sudoers.d/010_voiceproc.new
        echo "ERROR: sudo rule invalid - not installed"
        return 1
    fi
    [ -f /etc/default/voiceproc ] || install -m 644 "$APP/deploy/voiceproc.default" /etc/default/voiceproc
}

if [ "$MODE" = "--system-files" ]; then
    system_files
    exit 0
fi


step "Packages"
apt-get update
apt-get install -y --no-install-recommends \
    python3 python3-numpy python3-scipy python3-cffi python3-venv python3-pip \
    libportaudio2 alsa-utils git ca-certificates curl avahi-daemon sudo

step "User $APP_USER (groups audio, video)"
id "$APP_USER" >/dev/null 2>&1 || useradd --system --home /var/lib/voiceproc --shell /usr/sbin/nologin \
    --comment "MIC VOICE PROCESSOR" "$APP_USER"
usermod -aG audio,video "$APP_USER"
install -d -o "$APP_USER" -g "$APP_USER" /var/lib/voiceproc

step "Code to $APP (git checkout)"
if [ "$SRC" != "$APP" ]; then
    tmp="$(mktemp -d)"
    if git -c safe.directory='*' -C "$SRC" rev-parse HEAD >/dev/null 2>&1; then
        git -c safe.directory='*' clone --quiet --depth 50 "file://$SRC" "$tmp/app"
        git -C "$tmp/app" checkout --quiet -B main
        git -C "$tmp/app" remote set-url origin "$REMOTE"
    else
        echo "Note: $SRC is not a git checkout - the update from the UI will not work."
        mkdir -p "$tmp/app"
        cp -a "$SRC/." "$tmp/app/"
    fi
    if [ -d "$APP/venv" ]; then
        mv "$APP/venv" "$tmp/app/venv"
    fi
    rm -rf "$APP"
    mv "$tmp/app" "$APP"
    rm -rf "$tmp"
fi
find "$APP" -name __pycache__ -prune -exec rm -rf {} +
chown -R "$APP_USER:$APP_USER" "$APP"
git -c safe.directory='*' -C "$APP" log -1 --format='Version: %h vom %cs - %s' 2>/dev/null || true

step "Python environment"
[ -d "$APP/venv" ] || python3 -m venv --system-site-packages "$APP/venv"
"$APP/venv/bin/pip" install --quiet --no-cache-dir --disable-pip-version-check -r "$APP/backend/requirements.txt"
chown -R root:root "$APP/venv"
"$APP/venv/bin/python" -c "import numpy, scipy, sounddevice; print('numpy', numpy.__version__, '| scipy', scipy.__version__, '| sounddevice', sounddevice.__version__)"

step "Tests"
(cd "$APP/backend" && PYTHONDONTWRITEBYTECODE=1 "$APP/venv/bin/python" -m tests.test_dsp)

system_files

step "Service"
if [ "$MODE" = "--image" ]; then
    ln -sf /etc/systemd/system/voiceproc.service /etc/systemd/system/multi-user.target.wants/voiceproc.service
    echo "enabled (starts at first boot)"
else
    systemctl daemon-reload
    systemctl enable voiceproc.service
    systemctl restart voiceproc.service
    sleep 2
    systemctl --no-pager --lines=8 status voiceproc.service || true
    IP="$(hostname -I | awk '{print $1}')"
    echo
    echo "Done. Web UI: http://$IP:8080/  or  http://$(hostname).local:8080/"
    echo "List audio devices:    cd $APP/backend && sudo -u $APP_USER ../venv/bin/python -m voiceproc --list-devices"
    echo "View the log:          journalctl -u voiceproc -f"
fi
