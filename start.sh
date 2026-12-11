#!/bin/sh
# Starts SudoRank on this computer (macOS or Linux). Needs Python 3.10 or newer.
#   ./start.sh            then open http://127.0.0.1:8000
# Set PORT to use a different port. Your data is kept in backend/sudorank.db.
cd "$(dirname "$0")/backend" || exit 1

PYTHON=$(command -v python3 || command -v python)
if [ -z "$PYTHON" ]; then echo "Python 3.10 or newer is needed: https://www.python.org/downloads/"; exit 1; fi
"$PYTHON" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' || {
  echo "Python 3.10 or newer is needed; found $("$PYTHON" --version)."; exit 1; }

if [ ! -x venv/bin/python ]; then
  echo "First run: setting up (this needs an internet connection and takes about a minute)..."
  "$PYTHON" -m venv venv || exit 1
fi
# Quiet and quick when everything is already installed.
venv/bin/python -m pip install --quiet --disable-pip-version-check -r requirements.txt || {
  echo "Could not install the required packages. Check your internet connection and try again."; exit 1; }

if [ ! -f ../frontend/dist/index.html ]; then
  echo "Note: the web page is not built (frontend/dist is missing), so only the API will run."
  echo "      Build it with:  cd frontend && npm install && npm run build"
fi

PORT="${PORT:-8000}"
venv/bin/python -c "
import socket, sys
s = socket.socket()
s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)  # as the server does, so a just-closed port counts as free
try:
    s.bind(('127.0.0.1', int(sys.argv[1])))
except OSError:
    sys.exit(1)" "$PORT" || {
  echo "Port $PORT is already in use. SudoRank may already be running, or another program has it."
  echo "Try a different port, for example:  PORT=9000 ./start.sh"; exit 1; }
echo "SudoRank is starting at http://127.0.0.1:$PORT  (press Ctrl+C to stop)"
exec venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port "$PORT"
