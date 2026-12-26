#!/bin/sh
set -eu
cd "$(dirname "$0")"
uuid=mx-creative@stronger.local
dest="${XDG_DATA_HOME:-$HOME/.local/share}/gnome-shell/extensions/$uuid"
mkdir -p "$dest"
install -m644 extension/metadata.json extension/extension.js extension/prefs.js extension/mx-dial-symbolic.svg "$dest/"
ln -sfn "$PWD/main.py" "$dest/controller"
./install-desktop.sh --hidden
if gnome-extensions info "$uuid" >/dev/null 2>&1; then
    gnome-extensions enable "$uuid"
else
    /usr/bin/python3 - "$uuid" <<'PY'
import sys
from gi.repository import Gio
settings = Gio.Settings.new('org.gnome.shell')
uuid = sys.argv[1]
enabled = list(settings.get_strv('enabled-extensions'))
disabled = list(settings.get_strv('disabled-extensions'))
if uuid in disabled:
    settings.set_strv('disabled-extensions', [x for x in disabled if x != uuid])
if uuid not in enabled:
    settings.set_strv('enabled-extensions', enabled + [uuid])
Gio.Settings.sync()
PY
    echo 'GNOME 若未列出此擴充功能，請登出再登入。'
fi
