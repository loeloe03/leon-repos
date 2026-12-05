#!/usr/bin/env python3
"""
Lokale server voor Vuurwerk Voorraad.

    python server.py            # start op http://localhost:8000 en opent de browser
    python server.py --poort 8080 --geen-browser

- Serveert de website uit deze map (alleen bereikbaar vanaf deze computer).
- Bewaart de voorraad in data/voorraad.json (+ één back-up per dag in data/backups/).
- Alleen de Python-standaardbibliotheek, geen extra pakketten nodig.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import threading
import webbrowser
from datetime import date
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
DATA_FILE = DATA_DIR / "voorraad.json"
BACKUP_DIR = DATA_DIR / "backups"
API_PAD = "/api/voorraad"
MAX_GROOTTE = 10 * 1024 * 1024  # 10 MB
TOEGESTANE_HOSTS = {"localhost", "127.0.0.1", "[::1]"}
schrijf_slot = threading.Lock()


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    # ── hulpfuncties ──
    def _json(self, status: int, payload) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _host_ok(self) -> bool:
        """Weiger verzoeken met een vreemde Host (DNS-rebinding) of Origin (andere websites)."""
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0].lower()
        if host not in TOEGESTANE_HOSTS:
            return False
        origin = self.headers.get("Origin")
        if origin:
            o = urlsplit(origin)
            if (o.hostname or "").lower() not in {"localhost", "127.0.0.1", "::1"}:
                return False
        return True

    # ── API ──
    def do_GET(self):  # noqa: N802
        pad = urlsplit(self.path).path
        if pad == API_PAD:
            if not self._host_ok():
                return self._json(HTTPStatus.FORBIDDEN, {"fout": "niet toegestaan"})
            if not DATA_FILE.exists():
                return self._json(HTTPStatus.OK, {"data": None})
            try:
                data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as fout:
                return self._json(HTTPStatus.INTERNAL_SERVER_ERROR, {"fout": f"voorraad.json kon niet gelezen worden: {fout}"})
            return self._json(HTTPStatus.OK, {"data": data})
        if pad.startswith("/data/") or pad.endswith(".py"):
            return self._json(HTTPStatus.NOT_FOUND, {"fout": "niet gevonden"})
        return super().do_GET()

    def do_PUT(self):  # noqa: N802
        if urlsplit(self.path).path != API_PAD:
            return self._json(HTTPStatus.NOT_FOUND, {"fout": "niet gevonden"})
        if not self._host_ok():
            return self._json(HTTPStatus.FORBIDDEN, {"fout": "niet toegestaan"})
        try:
            lengte = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            lengte = -1
        if lengte <= 0 or lengte > MAX_GROOTTE:
            return self._json(HTTPStatus.BAD_REQUEST, {"fout": "ongeldige grootte"})
        try:
            data = json.loads(self.rfile.read(lengte).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return self._json(HTTPStatus.BAD_REQUEST, {"fout": "ongeldige JSON"})
        if not isinstance(data, dict) or not isinstance(data.get("producten"), list):
            return self._json(HTTPStatus.BAD_REQUEST, {"fout": "verwacht een object met 'producten'"})

        with schrijf_slot:
            DATA_DIR.mkdir(exist_ok=True)
            if DATA_FILE.exists():
                BACKUP_DIR.mkdir(exist_ok=True)
                dag_backup = BACKUP_DIR / f"voorraad-{date.today().isoformat()}.json"
                if not dag_backup.exists():
                    shutil.copy2(DATA_FILE, dag_backup)
            tijdelijk = DATA_FILE.with_suffix(".tmp")
            tijdelijk.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(tijdelijk, DATA_FILE)
        return self._json(HTTPStatus.OK, {"ok": True})

    def send_head(self):
        # statische bestanden: altijd de nieuwste versie laden (na een update van de app)
        self._statisch = True
        return super().send_head()

    def end_headers(self):
        if getattr(self, "_statisch", False):
            self.send_header("Cache-Control", "no-cache")
            self._statisch = False
        super().end_headers()

    def log_message(self, fmt, *args):
        if "/api/" in (self.path or "") and str(args[1] if len(args) > 1 else "").startswith("2"):
            return  # geen ruis bij elk automatisch opslaan
        sys.stderr.write("  %s\n" % (fmt % args))


class Server(ThreadingHTTPServer):
    # Op Windows laat SO_REUSEADDR twee programma's dezelfde poort delen; dat willen we niet.
    allow_reuse_address = os.name != "nt"
    daemon_threads = True


def main() -> None:
    parser = argparse.ArgumentParser(description="Start Vuurwerk Voorraad lokaal.")
    parser.add_argument("--poort", type=int, default=int(os.environ.get("PORT", 8000)))
    parser.add_argument("--geen-browser", action="store_true", help="open niet automatisch de browser")
    args = parser.parse_args()

    server = None
    for poort in range(args.poort, args.poort + 20):
        try:
            server = Server(("127.0.0.1", poort), Handler)
            break
        except OSError:
            continue
    if server is None:
        sys.exit(f"Geen vrije poort gevonden tussen {args.poort} en {args.poort + 19}.")

    url = f"http://localhost:{server.server_address[1]}/"
    print("\n  ✦ Vuurwerk Voorraad draait op", url)
    print("    Voorraad wordt bewaard in", DATA_FILE)
    print("    Stoppen: Ctrl+C of dit venster sluiten.\n")
    if not args.geen_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n  Gestopt.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
