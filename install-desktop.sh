#!/bin/sh
set -eu
cd "$(dirname "$0")"
data=${XDG_DATA_HOME:-"$HOME/.local/share"}
mkdir -p "$data/applications" "$data/icons/hicolor/128x128/apps"
install -m644 icon.png "$data/icons/hicolor/128x128/apps/io.local.MXKeypad.png"
/usr/bin/python3 - "$data/applications/io.local.MXKeypad.desktop" "${1:-}" <<'PY'
from pathlib import Path
import sys
exe = str(Path.cwd() / 'main.py')
if any(c in exe for c in '\n\r"\\$`'):
    raise SystemExit('請使用不含特殊符號的安裝路徑')
entry = Path('io.local.MXKeypad.desktop').read_text()
if sys.argv[2] == "--hidden":
    entry = entry.rstrip() + "\nNoDisplay=true\n"
Path(sys.argv[1]).write_text(entry.replace('Exec=mx-creative-keypad', 'Exec="' + exe.replace('%','%%') + '"'))
PY
