#!/usr/bin/env bash
# Greek localization installer wrapper for Middle-earth: Shadow of War (Definitive Edition, Steam).
# Needs only bash + python3 (stdlib). No root.
set -euo pipefail

SOURCE="${BASH_SOURCE[0]}"
while [ -L "$SOURCE" ]; do
  DIR="$(cd -P "$(dirname "$SOURCE")" >/dev/null 2>&1 && pwd)"
  SOURCE="$(readlink "$SOURCE")"
  [[ "$SOURCE" != /* ]] && SOURCE="$DIR/$SOURCE"
done
DIR="$(cd -P "$(dirname "$SOURCE")" >/dev/null 2>&1 && pwd)"

PY="${PYTHON:-}"
if [ -z "$PY" ]; then
  if command -v python3 >/dev/null 2>&1; then
    PY="python3"
  else
    echo "error: python3 was not found in PATH." >&2
    echo "On CachyOS/Arch install it with: sudo pacman -S python" >&2
    exit 1
  fi
fi

# Package layout: <pkg>/install.sh + <pkg>/tools/sow_install.py
# Repo layout:    tools/sow_install.sh + tools/sow_install.py (same folder)
if [ -f "$DIR/tools/sow_install.py" ]; then
  INSTALL_PY="$DIR/tools/sow_install.py"
elif [ -f "$DIR/sow_install.py" ]; then
  INSTALL_PY="$DIR/sow_install.py"
else
  echo "error: sow_install.py not found next to install.sh ($DIR)" >&2
  exit 1
fi

exec "$PY" "$INSTALL_PY" "$@"
