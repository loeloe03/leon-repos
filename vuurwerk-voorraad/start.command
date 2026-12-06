#!/bin/sh
# Dubbelklik (macOS) of voer uit met ./start.command (Linux) om de vuurwerkwinkel lokaal te starten.
# Winkel: http://localhost:8000   Beheer: http://localhost:8000/admin
cd "$(dirname "$0")" || exit 1
PY=python3
command -v python3 >/dev/null 2>&1 || PY=python
if [ ! -f data/admin.json ]; then
  echo "Eerst een admin-login instellen:"
  "$PY" server.py --stel-login || exit 1
fi
exec "$PY" server.py "$@"
