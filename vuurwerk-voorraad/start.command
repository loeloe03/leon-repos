#!/bin/sh
# Dubbelklik (macOS) of voer uit met ./start.command (Linux) om Vuurwerk Voorraad te starten.
cd "$(dirname "$0")" || exit 1
if command -v python3 >/dev/null 2>&1; then exec python3 server.py "$@"; fi
exec python server.py "$@"
