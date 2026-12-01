#!/bin/bash
cd "$(dirname "$0")" || exit 1
printf '\nDIGITAL IDENTITY GUARDIAN - PERSON 1 DEMO\n\n'
if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3 not detected. Install it from python.org."
  echo "Or double-click OPEN_DEMO.html, which works without Python."
  read -r -p "Press Enter to close..." _
  exit 1
fi
if [ ! -x .venv/bin/python ]; then
  echo "Creating local Python environment..."
  python3 -m venv .venv || exit 1
fi
echo "Installing the Python dependencies (first run may require internet)..."
.venv/bin/python -m pip install -r requirements.txt || {
  echo "Install failed. You can still open OPEN_DEMO.html without installing anything."
  read -r -p "Press Enter to close..." _
  exit 1
}
.venv/bin/python live_demo_server.py
