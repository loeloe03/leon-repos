#!/usr/bin/env python3
"""
Vuurwerk Winkel: klantwinkel op /  en beheer op /admin.

    python3 server.py                  # start op http://localhost:8000
    python3 server.py --stel-login     # admin-gebruikersnaam en -wachtwoord instellen
    python3 server.py --host 0.0.0.0 --poort 8000 --domein vuurwerk.enshrouded.site

Omgevingsvariabelen (handig in Docker):
    VUURWERK_DOMEIN      publieke domeinnaam/-namen, komma-gescheiden
    VUURWERK_HOST        adres om op te luisteren (standaard 127.0.0.1)
    PORT                 poort (standaard 8000)
    VUURWERK_DATA        map voor de gegevens (standaard ./data)
    ADMIN_GEBRUIKER      eerste admin-account, alleen gebruikt als er nog geen account is
    ADMIN_WACHTWOORD

Alleen de Python-standaardbibliotheek, geen extra pakketten nodig.
"""
from __future__ import annotations

import argparse
import copy
import csv
import getpass
import hashlib
import hmac
import io
import ipaddress
import json
import os
import re
import secrets
import shutil
import sys
import threading
import time
import webbrowser
from datetime import date, datetime, timezone
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
SITE = ROOT / "site"
STARTDATA = ROOT / "startdata.json"
DATA_DIR = Path(os.environ.get("VUURWERK_DATA") or ROOT / "data").resolve()
WINKEL_BESTAND = DATA_DIR / "winkel.json"
ACCOUNT_BESTAND = DATA_DIR / "admin.json"
BACKUP_DIR = DATA_DIR / "backups"

MAX_BODY = 2 * 1024 * 1024
SESSIE_DUUR = 7 * 24 * 3600
SESSIE_COOKIE = "vw_sessie"
PBKDF2_ITERATIES = 600_000
MAX_POGINGEN = 5          # mislukte logins per IP ...
POGING_VENSTER = 15 * 60  # ... binnen 15 minuten
LOKALE_HOSTS = {"localhost", "127.0.0.1", "[::1]", "::1"}
CATEGORIEEN = {"compound", "cake", "pakket", "fontein", "grond"}

publieke_domeinen: set[str] = set()


def nu_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def r2(v: float) -> float:
    return round(float(v) + 1e-9, 2)


class Fout(Exception):
    """Fout die als nette melding naar de admin gaat."""

    def __init__(self, melding: str, status: int = HTTPStatus.BAD_REQUEST, extra: dict | None = None):
        super().__init__(melding)
        self.melding = melding
        self.status = status
        self.extra = extra or {}


# ───────────────────────── opslag ─────────────────────────
class Opslag:
    def __init__(self) -> None:
        self.slot = threading.RLock()
        self.state: dict = {}

    def laad(self) -> None:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        if WINKEL_BESTAND.exists():
            self.state = json.loads(WINKEL_BESTAND.read_text(encoding="utf-8"))
        else:
            self.state = json.loads(STARTDATA.read_text(encoding="utf-8"))
            self.bewaar()
        normaliseer_state(self.state)

    def bewaar(self) -> None:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        if WINKEL_BESTAND.exists():
            BACKUP_DIR.mkdir(exist_ok=True)
            dag = BACKUP_DIR / f"winkel-{date.today().isoformat()}.json"
            if not dag.exists():
                shutil.copy2(WINKEL_BESTAND, dag)
        tijdelijk = WINKEL_BESTAND.with_suffix(".tmp")
        tijdelijk.write_text(json.dumps(self.state, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tijdelijk, WINKEL_BESTAND)


opslag = Opslag()


def normaliseer_state(s: dict) -> None:
    s.setdefault("versie", 2)
    s.setdefault("instellingen", {})
    for key in ("producten", "pakketten", "cadeauTrappen", "bestellingen", "mutaties"):
        if not isinstance(s.get(key), list):
            s[key] = []
    s.setdefault("teller", {"bestelling": len(s["bestellingen"])})


def product_map(s: dict) -> dict:
    return {p["id"]: p for p in s["producten"]}


def verkocht_per_product(s: dict) -> dict:
    """Aantal stuks dat via afgeronde bestellingen de deur uit ging (incl. cadeaus)."""
    uit: dict[str, int] = {}
    for b in s["bestellingen"]:
        if b.get("status") != "afgerond":
            continue
        for a in b.get("afboekingen", []):
            uit[a["id"]] = uit.get(a["id"], 0) + int(a["aantal"])
    return uit


def beschikbaar(p: dict, verkocht: int) -> int:
    """Hoeveel klanten nog kunnen kopen: alles op de reserve na, binnen de verkooplimiet."""
    if not p.get("verkoopbaar"):
        return 0
    n = int(p.get("voorraad", 0)) - int(p.get("reserve", 0) or 0)
    limiet = p.get("verkoopLimiet")
    if limiet is not None:
        n = min(n, int(limiet) - verkocht)
    return max(0, n)


PUBLIEKE_VELDEN = (
    "id", "code", "naam", "merk", "artikel", "categorie", "type", "eenheid", "inhoudKort", "inhoud",
    "omschrijving", "specs", "effecten", "kleuren", "prijs", "adviesprijs", "staffels", "aanbieding", "videos",
)


def publieke_catalogus(s: dict) -> dict:
    verkocht = verkocht_per_product(s)
    producten = []
    for p in s["producten"]:
        if not p.get("verkoopbaar") or p.get("prijs") is None:
            continue
        pub = {k: p.get(k) for k in PUBLIEKE_VELDEN}
        pub["beschikbaar"] = beschikbaar(p, verkocht.get(p["id"], 0))
        producten.append(pub)
    zichtbaar = {p["id"] for p in producten}
    pakketten = [
        {k: pk.get(k) for k in ("id", "code", "naam", "omschrijving", "prijs", "onderdelen")}
        for pk in s["pakketten"]
        if pk.get("actief") and pk.get("onderdelen") and all(o["id"] in zichtbaar for o in pk["onderdelen"])
    ]
    trappen = [
        {"vanaf": t["vanaf"], "items": [i for i in t.get("items", []) if i["id"] in zichtbaar]}
        for t in sorted(s["cadeauTrappen"], key=lambda t: t["vanaf"])
    ]
    inst = s["instellingen"]
    return {
        "instellingen": {k: inst.get(k, "") for k in ("winkelnaam", "ondertitel", "intro", "whatsapp", "email", "afhaalinfo", "voettekst")},
        "producten": producten,
        "pakketten": pakketten,
        "cadeauTrappen": [t for t in trappen if t["items"]],
    }


def admin_data(s: dict) -> dict:
    verkocht = verkocht_per_product(s)
    data = copy.deepcopy(s)
    for p in data["producten"]:
        p["verkocht"] = verkocht.get(p["id"], 0)
        p["beschikbaar"] = beschikbaar(p, p["verkocht"])
    return data


# ───────────────────────── validatie ─────────────────────────
def tekst(v, max_len: int = 500, leeg_ok: bool = True) -> str:
    if v is None:
        v = ""
    if not isinstance(v, (str, int, float)):
        raise Fout("Ongeldige tekst.")
    v = str(v).strip()
    if len(v) > max_len:
        raise Fout(f"Tekst is te lang (max. {max_len} tekens).")
    if not v and not leeg_ok:
        raise Fout("Vul alle verplichte velden in.")
    return v


def getal(v, minimum: float = 0, maximum: float = 1_000_000, leeg_ok: bool = False, geheel: bool = False):
    if v is None or v == "":
        if leeg_ok:
            return None
        raise Fout("Vul een getal in.")
    if isinstance(v, bool):
        raise Fout("Ongeldig getal.")
    try:
        n = float(str(v).replace(",", "."))
    except ValueError:
        raise Fout(f"'{v}' is geen geldig getal.") from None
    if n != n or n < minimum or n > maximum:
        raise Fout(f"Getal moet tussen {minimum:g} en {maximum:g} liggen.")
    if geheel:
        if n != int(n):
            raise Fout("Vul een heel getal in.")
        return int(n)
    return r2(n)


def lijst(v, max_len: int = 200) -> list:
    if v is None:
        return []
    if not isinstance(v, list) or len(v) > max_len:
        raise Fout("Ongeldige lijst.")
    return v


SLUG_RE = re.compile(r"[^a-z0-9]+")
CODE_RE = re.compile(r"^[A-Z][A-Z0-9]{0,4}$")
VIDEO_RE = re.compile(r"^[\w-]{11}$")


def maak_slug(naam: str) -> str:
    return SLUG_RE.sub("-", naam.lower()).strip("-")[:50] or "product"


def schoon_staffels(v) -> list:
    uit = []
    for st in lijst(v, 10):
        if not isinstance(st, dict):
            raise Fout("Ongeldige staffel.")
        uit.append({"vanaf": getal(st.get("vanaf"), 2, 10000, geheel=True), "prijs": getal(st.get("prijs"), 0, 100000)})
    uit.sort(key=lambda x: x["vanaf"])
    if len({x["vanaf"] for x in uit}) != len(uit):
        raise Fout("Twee staffels met hetzelfde aantal.")
    return uit


def schoon_videos(v) -> list:
    uit = []
    for vid in lijst(v, 10):
        if not isinstance(vid, dict) or not VIDEO_RE.match(str(vid.get("id", ""))):
            raise Fout("Ongeldige YouTube-video.")
        uit.append({"id": vid["id"], "titel": tekst(vid.get("titel"), 200) or "Productvideo"})
    return uit


def schoon_tekstlijst(v, max_items: int = 20) -> list:
    return [t for t in (tekst(x, 60) for x in lijst(v, max_items)) if t]


def unieke_code(s: dict, gewenst: str, eigen_id: str | None) -> str:
    gewenst = (gewenst or "").upper()
    if not CODE_RE.match(gewenst):
        raise Fout("De bestelcode moet beginnen met een letter en mag alleen hoofdletters en cijfers bevatten (max. 5).")
    for x in s["producten"] + s["pakketten"]:
        if x.get("code") == gewenst and x["id"] != eigen_id:
            raise Fout(f"Bestelcode {gewenst} is al in gebruik bij {x['naam']}.")
    return gewenst


def mutatie(s: dict, product_id: str, aantal: int, reden: str, notitie: str = "", bestelling_id: str | None = None) -> None:
    s["mutaties"].append({
        "id": secrets.token_hex(6),
        "datum": nu_iso(),
        "productId": product_id,
        "aantal": aantal,
        "reden": reden,
        "notitie": notitie,
        "bestellingId": bestelling_id,
    })


# ───────────────────────── admin-acties ─────────────────────────
def actie_product_opslaan(s: dict, d: dict) -> None:
    pd = d.get("product") or {}
    bestaand = product_map(s).get(pd.get("id"))
    naam = tekst(pd.get("naam"), 120, leeg_ok=False)
    if bestaand:
        p = bestaand
    else:
        basis = maak_slug(naam)
        pid, i = basis, 2
        while pid in product_map(s) or any(pk["id"] == pid for pk in s["pakketten"]):
            pid, i = f"{basis}-{i}", i + 1
        p = {"id": pid, "voorraad": 0, "videos": []}
        s["producten"].append(p)
    categorie = pd.get("categorie")
    if categorie not in CATEGORIEEN:
        raise Fout("Kies een geldige categorie.")
    inkoop = pd.get("inkoop") or {}
    p.update({
        "code": unieke_code(s, pd.get("code"), p["id"]),
        "naam": naam,
        "lijstnaam": tekst(pd.get("lijstnaam"), 120),
        "merk": tekst(pd.get("merk"), 120),
        "artikel": tekst(pd.get("artikel"), 40),
        "categorie": categorie,
        "type": tekst(pd.get("type"), 80),
        "eenheid": tekst(pd.get("eenheid"), 40) or "stuk",
        "inhoudKort": tekst(pd.get("inhoudKort"), 80),
        "inhoud": tekst(pd.get("inhoud"), 600),
        "omschrijving": tekst(pd.get("omschrijving"), 1000),
        "specs": {k: tekst((pd.get("specs") or {}).get(k), 40) for k in ("schoten", "kruit", "kaliber", "duur")},
        "effecten": schoon_tekstlijst(pd.get("effecten")),
        "kleuren": schoon_tekstlijst(pd.get("kleuren")),
        "prijs": getal(pd.get("prijs"), 0, 100000, leeg_ok=not pd.get("verkoopbaar")),
        "adviesprijs": getal(pd.get("adviesprijs"), 0, 100000, leeg_ok=True),
        "staffels": schoon_staffels(pd.get("staffels")),
        "reserve": getal(pd.get("reserve"), 0, 100000, geheel=True),
        "verkoopLimiet": getal(pd.get("verkoopLimiet"), 0, 100000, leeg_ok=True, geheel=True),
        "verkoopbaar": bool(pd.get("verkoopbaar")),
        "aanbieding": bool(pd.get("aanbieding")),
        "inkoop": {
            "levering": getal(inkoop.get("levering"), 0, 100, leeg_ok=True, geheel=True),
            "aantal": getal(inkoop.get("aantal"), 0, 100000, leeg_ok=True),
            "soort": tekst(inkoop.get("soort"), 20) or "st",
            "prijs": getal(inkoop.get("prijs"), 0, 1000000, leeg_ok=True),
            "stuksTotaal": getal(inkoop.get("stuksTotaal"), 0, 1000000, leeg_ok=True, geheel=True),
        },
        "videos": schoon_videos(pd.get("videos")),
        "opmerking": tekst(pd.get("opmerking"), 1000),
    })
    if not bestaand:
        start = getal(pd.get("voorraad"), 0, 100000, geheel=True)
        p["voorraad"] = start
        if start:
            mutatie(s, p["id"], start, "bijboeking", "Nieuw product")


def actie_product_verwijderen(s: dict, d: dict) -> None:
    pid = d.get("id")
    p = product_map(s).get(pid)
    if not p:
        raise Fout("Product niet gevonden.", HTTPStatus.NOT_FOUND)
    if any(o["id"] == pid for pk in s["pakketten"] for o in pk.get("onderdelen", [])):
        raise Fout("Dit product zit nog in een pakket. Haal het daar eerst uit.")
    if any(i["id"] == pid for t in s["cadeauTrappen"] for i in t.get("items", [])):
        raise Fout("Dit product wordt nog als cadeau gegeven. Haal het daar eerst uit.")
    if any(r.get("id") == pid or any(o["id"] == pid for o in r.get("onderdelen", []))
           for b in s["bestellingen"] if b.get("status") != "geannuleerd" for r in b.get("regels", [])):
        raise Fout("Dit product staat in een bestelling. Zet het liever op 'niet te koop'.")
    s["producten"] = [x for x in s["producten"] if x["id"] != pid]


def actie_voorraad(s: dict, d: dict) -> None:
    p = product_map(s).get(d.get("id"))
    if not p:
        raise Fout("Product niet gevonden.", HTTPStatus.NOT_FOUND)
    nieuw = getal(d.get("voorraad"), 0, 1000000, geheel=True)
    verschil = nieuw - int(p["voorraad"])
    if verschil == 0:
        return
    p["voorraad"] = nieuw
    reden = "bijboeking" if d.get("soort") == "bijboeking" and verschil > 0 else "correctie"
    mutatie(s, p["id"], verschil, reden, tekst(d.get("notitie"), 200))


def schoon_regels(s: dict, regels) -> list:
    pm = product_map(s)
    uit = []
    for r in lijst(regels, 200):
        if not isinstance(r, dict):
            raise Fout("Ongeldige bestelregel.")
        soort = r.get("type")
        aantal = getal(r.get("aantal"), 1, 100000, geheel=True)
        if soort in ("product", "cadeau"):
            p = pm.get(r.get("id"))
            if not p:
                raise Fout("Een product in de bestelling bestaat niet meer.")
            stukprijs = 0 if soort == "cadeau" else getal(r.get("stukprijs"), 0, 100000)
            uit.append({"type": soort, "id": p["id"], "naam": p["naam"], "aantal": aantal, "stukprijs": stukprijs,
                        "totaal": r2(stukprijs * aantal)})
        elif soort == "pakket":
            onderdelen = []
            for o in lijst(r.get("onderdelen"), 50):
                if not isinstance(o, dict) or o.get("id") not in pm:
                    raise Fout("Een pakket bevat een onbekend product.")
                onderdelen.append({"id": o["id"], "aantal": getal(o.get("aantal"), 1, 10000, geheel=True)})
            if not onderdelen:
                raise Fout("Een pakket in de bestelling is leeg.")
            stukprijs = getal(r.get("stukprijs"), 0, 100000)
            uit.append({"type": "pakket", "id": tekst(r.get("id"), 60), "naam": tekst(r.get("naam"), 120, leeg_ok=False),
                        "aantal": aantal, "stukprijs": stukprijs, "totaal": r2(stukprijs * aantal), "onderdelen": onderdelen})
        else:
            raise Fout("Onbekend soort bestelregel.")
    return uit


def afboekingen_van(regels: list) -> list:
    nodig: dict[str, int] = {}
    for r in regels:
        if r["type"] == "pakket":
            for o in r["onderdelen"]:
                nodig[o["id"]] = nodig.get(o["id"], 0) + o["aantal"] * r["aantal"]
        else:
            nodig[r["id"]] = nodig.get(r["id"], 0) + r["aantal"]
    return [{"id": k, "aantal": v} for k, v in nodig.items()]


def zoek_bestelling(s: dict, bid) -> dict:
    for b in s["bestellingen"]:
        if b["id"] == bid:
            return b
    raise Fout("Bestelling niet gevonden.", HTTPStatus.NOT_FOUND)


def actie_bestelling_opslaan(s: dict, d: dict) -> dict:
    bd = d.get("bestelling") or {}
    if bd.get("id"):
        b = zoek_bestelling(s, bd["id"])
        if b["status"] != "concept":
            raise Fout("Alleen een concept kan nog worden aangepast.")
    else:
        s["teller"]["bestelling"] = int(s["teller"].get("bestelling", 0)) + 1
        b = {
            "id": secrets.token_hex(6),
            "nummer": s["teller"]["bestelling"],
            "status": "concept",
            "aangemaakt": nu_iso(),
        }
        s["bestellingen"].append(b)
    klant = bd.get("klant") or {}
    regels = schoon_regels(s, bd.get("regels"))
    subtotaal = r2(sum(r["totaal"] for r in regels))
    korting = getal(bd.get("korting") or 0, 0, subtotaal)
    b.update({
        "klant": {"naam": tekst(klant.get("naam"), 120), "telefoon": tekst(klant.get("telefoon"), 40), "email": tekst(klant.get("email"), 120)},
        "notitie": tekst(bd.get("notitie"), 1000),
        "code": tekst(bd.get("code"), 300),
        "cadeausAutomatisch": bool(bd.get("cadeausAutomatisch", True)),
        "regels": regels,
        "subtotaal": subtotaal,
        "korting": korting,
        "totaal": r2(subtotaal - korting),
        "bijgewerkt": nu_iso(),
    })
    return {"bestellingId": b["id"]}


def tekorten(s: dict, afboekingen: list, forceer: bool) -> list:
    pm = product_map(s)
    verkocht = verkocht_per_product(s)
    problemen = []
    for a in afboekingen:
        p = pm[a["id"]]
        voorraad = int(p["voorraad"])
        if a["aantal"] > voorraad:
            problemen.append({"id": p["id"], "naam": p["naam"], "nodig": a["aantal"], "voorraad": voorraad,
                              "beschikbaar": beschikbaar(p, verkocht.get(p["id"], 0)), "hard": True})
            continue
        vrij = beschikbaar(p, verkocht.get(p["id"], 0))
        if a["aantal"] > vrij and not forceer:
            problemen.append({"id": p["id"], "naam": p["naam"], "nodig": a["aantal"], "voorraad": voorraad,
                              "beschikbaar": vrij, "hard": False, "nietTeKoop": not p.get("verkoopbaar")})
    return problemen


def actie_doordrukken(s: dict, d: dict) -> None:
    b = zoek_bestelling(s, d.get("id"))
    if b["status"] != "concept":
        raise Fout("Deze bestelling is al verwerkt.")
    if not b.get("regels"):
        raise Fout("De bestelling is leeg.")
    afb = afboekingen_van(b["regels"])
    problemen = tekorten(s, afb, bool(d.get("forceer")))
    if problemen:
        hard = any(x["hard"] for x in problemen)
        raise Fout(
            "Niet genoeg voorraad." if hard else "Hiermee ga je onder de reserve of verkooplimiet.",
            HTTPStatus.CONFLICT,
            {"problemen": problemen, "forceerbaar": not hard},
        )
    pm = product_map(s)
    for a in afb:
        pm[a["id"]]["voorraad"] = int(pm[a["id"]]["voorraad"]) - a["aantal"]
        mutatie(s, a["id"], -a["aantal"], "bestelling", f"Bestelling #{b['nummer']}", b["id"])
    b.update({"status": "afgerond", "afboekingen": afb, "afgerond": nu_iso(), "bijgewerkt": nu_iso()})


def zet_voorraad_terug(s: dict, b: dict, notitie: str) -> None:
    pm = product_map(s)
    for a in b.get("afboekingen", []):
        if a["id"] in pm:
            pm[a["id"]]["voorraad"] = int(pm[a["id"]]["voorraad"]) + a["aantal"]
            mutatie(s, a["id"], a["aantal"], "annulering", notitie, b["id"])


def actie_annuleren(s: dict, d: dict) -> None:
    b = zoek_bestelling(s, d.get("id"))
    if b["status"] == "concept":
        s["bestellingen"] = [x for x in s["bestellingen"] if x["id"] != b["id"]]
        return
    if b["status"] != "afgerond":
        raise Fout("Deze bestelling is al geannuleerd.")
    zet_voorraad_terug(s, b, f"Bestelling #{b['nummer']} geannuleerd")
    b.update({"status": "geannuleerd", "geannuleerd": nu_iso(), "bijgewerkt": nu_iso()})


def actie_terug_naar_concept(s: dict, d: dict) -> None:
    """Afgeronde bestelling terugzetten naar concept (voorraad komt terug) om aan te passen."""
    b = zoek_bestelling(s, d.get("id"))
    if b["status"] != "afgerond":
        raise Fout("Alleen een afgeronde bestelling kan terug naar concept.")
    zet_voorraad_terug(s, b, f"Bestelling #{b['nummer']} terug naar concept")
    b.update({"status": "concept", "afboekingen": [], "afgerond": None, "bijgewerkt": nu_iso()})


def actie_aanbiedingen(s: dict, d: dict) -> None:
    pm = product_map(s)
    pakketten = []
    gezien = set()
    for pk in lijst(d.get("pakketten"), 30):
        if not isinstance(pk, dict):
            raise Fout("Ongeldig pakket.")
        naam = tekst(pk.get("naam"), 80, leeg_ok=False)
        pid = tekst(pk.get("id"), 60) or "pakket-" + maak_slug(naam)
        if pid in gezien or pid in pm:
            pid = f"{pid}-{secrets.token_hex(2)}"
        gezien.add(pid)
        onderdelen = []
        for o in lijst(pk.get("onderdelen"), 30):
            if not isinstance(o, dict) or o.get("id") not in pm:
                raise Fout(f"Pakket '{naam}' bevat een onbekend product.")
            onderdelen.append({"id": o["id"], "aantal": getal(o.get("aantal"), 1, 1000, geheel=True)})
        if not onderdelen:
            raise Fout(f"Pakket '{naam}' heeft nog geen inhoud.")
        pakketten.append({
            "id": pid,
            "code": tekst(pk.get("code"), 5).upper(),
            "naam": naam,
            "omschrijving": tekst(pk.get("omschrijving"), 500),
            "prijs": getal(pk.get("prijs"), 0, 100000),
            "actief": bool(pk.get("actief")),
            "onderdelen": onderdelen,
        })
    codes = [pk["code"] for pk in pakketten] + [p.get("code") for p in s["producten"]]
    for pk in pakketten:
        if not CODE_RE.match(pk["code"]):
            raise Fout(f"Geef pakket '{pk['naam']}' een bestelcode (hoofdletters/cijfers, max. 5).")
        if codes.count(pk["code"]) > 1:
            raise Fout(f"Bestelcode {pk['code']} wordt dubbel gebruikt.")
    trappen = []
    for t in lijst(d.get("cadeauTrappen"), 20):
        if not isinstance(t, dict):
            raise Fout("Ongeldige cadeau-regel.")
        items = []
        for i in lijst(t.get("items"), 20):
            if not isinstance(i, dict) or i.get("id") not in pm:
                raise Fout("Een cadeau verwijst naar een onbekend product.")
            items.append({"id": i["id"], "aantal": getal(i.get("aantal"), 1, 1000, geheel=True)})
        trappen.append({"vanaf": getal(t.get("vanaf"), 1, 100000), "items": items})
    trappen.sort(key=lambda t: t["vanaf"])
    if len({t["vanaf"] for t in trappen}) != len(trappen):
        raise Fout("Twee cadeau-regels met hetzelfde bedrag.")
    s["pakketten"] = pakketten
    s["cadeauTrappen"] = trappen


def actie_instellingen(s: dict, d: dict) -> None:
    i = d.get("instellingen") or {}
    whatsapp = re.sub(r"[^\d]", "", str(i.get("whatsapp") or ""))
    if whatsapp.startswith("06") and len(whatsapp) == 10:
        whatsapp = "31" + whatsapp[1:]
    if whatsapp and not 8 <= len(whatsapp) <= 15:
        raise Fout("Vul het WhatsApp-nummer internationaal in, bijvoorbeeld 31612345678.")
    email = tekst(i.get("email"), 120)
    if email and not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
        raise Fout("Ongeldig e-mailadres.")
    s["instellingen"] = {
        "winkelnaam": tekst(i.get("winkelnaam"), 60, leeg_ok=False),
        "ondertitel": tekst(i.get("ondertitel"), 120),
        "intro": tekst(i.get("intro"), 600),
        "whatsapp": whatsapp,
        "email": email,
        "afhaalinfo": tekst(i.get("afhaalinfo"), 600),
        "voettekst": tekst(i.get("voettekst"), 400),
    }


def actie_backup_terugzetten(s: dict, d: dict) -> None:
    nieuw = d.get("state")
    if not isinstance(nieuw, dict) or not isinstance(nieuw.get("producten"), list):
        raise Fout("Dit is geen geldige back-up van de winkel.")
    if len(json.dumps(nieuw)) > MAX_BODY:
        raise Fout("Back-up is te groot.")
    for p in nieuw["producten"]:
        if not isinstance(p, dict) or not isinstance(p.get("id"), str) or not isinstance(p.get("naam"), str):
            raise Fout("De back-up bevat een ongeldig product.")
        for k in ("verkocht", "beschikbaar"):
            p.pop(k, None)
    s.clear()
    s.update(nieuw)
    normaliseer_state(s)


ACTIES = {
    "product-opslaan": actie_product_opslaan,
    "product-verwijderen": actie_product_verwijderen,
    "voorraad": actie_voorraad,
    "bestelling-opslaan": actie_bestelling_opslaan,
    "bestelling-doordrukken": actie_doordrukken,
    "bestelling-annuleren": actie_annuleren,
    "bestelling-naar-concept": actie_terug_naar_concept,
    "aanbiedingen-opslaan": actie_aanbiedingen,
    "instellingen-opslaan": actie_instellingen,
    "backup-terugzetten": actie_backup_terugzetten,
}


def csv_export(s: dict) -> str:
    verkocht = verkocht_per_product(s)
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";", lineterminator="\r\n")
    n = lambda v: "" if v is None else str(r2(v)).replace(".", ",")  # noqa: E731
    w.writerow(["Naam", "Lijstnaam", "Code", "Categorie", "Inhoud", "Levering", "Inkoop aantal", "Soort", "Inkoop", "Totaal inkoop",
                "Incl. btw", "Stuks ingekocht", "Kostprijs p/st", "Verkoopprijs", "Voorraad", "Reserve", "Te koop", "Verkocht", "Niet te koop"])
    for p in s["producten"]:
        ink = p.get("inkoop") or {}
        totaal = (ink.get("aantal") or 0) * (ink.get("prijs") or 0)
        kost = totaal * 1.21 / ink["stuksTotaal"] if ink.get("stuksTotaal") else None
        w.writerow([p["naam"], p.get("lijstnaam", ""), p.get("code", ""), p.get("categorie", ""), p.get("inhoud", ""), ink.get("levering") or "",
                    n(ink.get("aantal")), ink.get("soort", ""), n(ink.get("prijs")), n(totaal), n(totaal * 1.21), ink.get("stuksTotaal") or "",
                    n(kost), n(p.get("prijs")), p.get("voorraad", 0), p.get("reserve", 0), beschikbaar(p, verkocht.get(p["id"], 0)),
                    verkocht.get(p["id"], 0), "" if p.get("verkoopbaar") else "ja"])
    return "﻿" + buf.getvalue()


# ───────────────────────── account & sessies ─────────────────────────
class Account:
    def __init__(self) -> None:
        self.slot = threading.Lock()
        self.sessies: dict[str, dict] = {}
        self.pogingen: dict[str, list[float]] = {}

    def gegevens(self) -> dict | None:
        try:
            return json.loads(ACCOUNT_BESTAND.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None

    def stel_in(self, gebruiker: str, wachtwoord: str) -> None:
        if not gebruiker or len(gebruiker) > 60:
            raise Fout("Kies een gebruikersnaam (max. 60 tekens).")
        if len(wachtwoord) < 10:
            raise Fout("Kies een wachtwoord van minstens 10 tekens.")
        zout = secrets.token_bytes(16)
        sleutel = hashlib.pbkdf2_hmac("sha256", wachtwoord.encode(), zout, PBKDF2_ITERATIES)
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        tijdelijk = ACCOUNT_BESTAND.with_suffix(".tmp")
        tijdelijk.write_text(json.dumps({
            "gebruiker": gebruiker, "zout": zout.hex(), "sleutel": sleutel.hex(),
            "iteraties": PBKDF2_ITERATIES, "gewijzigd": nu_iso(),
        }), encoding="utf-8")
        try:
            os.chmod(tijdelijk, 0o600)
        except OSError:
            pass
        os.replace(tijdelijk, ACCOUNT_BESTAND)
        with self.slot:
            self.sessies.clear()  # overal opnieuw inloggen

    def klopt(self, gebruiker: str, wachtwoord: str) -> bool:
        g = self.gegevens()
        if not g:
            hashlib.pbkdf2_hmac("sha256", b"x", b"y" * 16, PBKDF2_ITERATIES)  # zelfde rekentijd
            return False
        sleutel = hashlib.pbkdf2_hmac("sha256", wachtwoord.encode(), bytes.fromhex(g["zout"]), int(g["iteraties"]))
        naam_ok = hmac.compare_digest(gebruiker.encode(), g["gebruiker"].encode())
        return hmac.compare_digest(sleutel.hex(), g["sleutel"]) and naam_ok

    def geblokkeerd(self, ip: str) -> bool:
        grens = time.time() - POGING_VENSTER
        with self.slot:
            lijst_ = [t for t in self.pogingen.get(ip, []) if t > grens]
            self.pogingen[ip] = lijst_
            alle = sum(len([t for t in v if t > grens]) for v in self.pogingen.values())
            return len(lijst_) >= MAX_POGINGEN or alle >= 50

    def mislukt(self, ip: str) -> None:
        with self.slot:
            self.pogingen.setdefault(ip, []).append(time.time())

    def gelukt(self, ip: str) -> None:
        with self.slot:
            self.pogingen.pop(ip, None)

    def nieuwe_sessie(self, gebruiker: str) -> str:
        token = secrets.token_urlsafe(32)
        with self.slot:
            nu = time.time()
            self.sessies = {k: v for k, v in self.sessies.items() if v["verloopt"] > nu}
            self.sessies[token] = {"gebruiker": gebruiker, "verloopt": nu + SESSIE_DUUR}
        return token

    def sessie(self, token: str | None) -> dict | None:
        if not token:
            return None
        with self.slot:
            s = self.sessies.get(token)
            if s and s["verloopt"] > time.time():
                return s
            self.sessies.pop(token, None)
        return None

    def stop_sessie(self, token: str | None) -> None:
        with self.slot:
            self.sessies.pop(token or "", None)


account = Account()


# ───────────────────────── HTTP ─────────────────────────
PRIVE_NETTEN = [ipaddress.ip_network(n) for n in ("127.0.0.0/8", "::1/128", "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "fc00::/7")]
CSP = ("default-src 'self'; img-src 'self' data: https://i.ytimg.com; frame-src https://www.youtube-nocookie.com; "
       "style-src 'self' 'unsafe-inline'; script-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'none'; "
       "form-action 'self'; frame-ancestors 'none'")
PAGINAS = {"/": "index.html", "/index.html": "index.html", "/admin": "admin.html", "/admin/": "admin.html"}
TOEGESTANE_BESTANDEN = {".html", ".js", ".css", ".svg", ".png", ".ico", ".webmanifest", ".txt"}


class Handler(SimpleHTTPRequestHandler):
    server_version = "VuurwerkWinkel"
    sys_version = ""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(SITE), **kwargs)

    # ── hulpfuncties ──
    def client_ip(self) -> str:
        peer = self.client_address[0]
        try:
            vertrouwd = any(ipaddress.ip_address(peer) in n for n in PRIVE_NETTEN)
        except ValueError:
            vertrouwd = False
        if vertrouwd:
            doorgestuurd = self.headers.get("CF-Connecting-IP") or (self.headers.get("X-Forwarded-For") or "").split(",")[0].strip()
            if doorgestuurd:
                return doorgestuurd
        return peer

    def is_https(self) -> bool:
        return (self.headers.get("X-Forwarded-Proto") or "").lower() == "https" or '"https"' in (self.headers.get("Cf-Visitor") or "")

    def host_ok(self) -> bool:
        host = (self.headers.get("Host") or "").lower()
        host = host.rsplit(":", 1)[0] if not host.endswith("]") else host
        if host in LOKALE_HOSTS:
            return True
        return not publieke_domeinen or host in publieke_domeinen

    def beveiligingsheaders(self) -> None:
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Security-Policy", CSP)
        self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        if self.is_https():
            self.send_header("Strict-Transport-Security", "max-age=31536000")

    def stuur_json(self, status: int, payload, extra_headers: list[tuple[str, str]] | None = None) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in extra_headers or []:
            self.send_header(k, v)
        self.beveiligingsheaders()
        self._headers_gezet = True
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def stuur_bestand(self, inhoud: str, naam: str, soort: str) -> None:
        body = inhoud.encode("utf-8")
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", soort)
        self.send_header("Content-Disposition", f'attachment; filename="{naam}"')
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.beveiligingsheaders()
        self._headers_gezet = True
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def lees_json(self):
        try:
            lengte = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            lengte = -1
        if lengte < 0 or lengte > MAX_BODY:
            raise Fout("Ongeldige grootte.", HTTPStatus.REQUEST_ENTITY_TOO_LARGE)
        try:
            data = json.loads(self.rfile.read(lengte).decode("utf-8") or "{}")
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise Fout("Ongeldige JSON.") from None
        if not isinstance(data, dict):
            raise Fout("Verwacht een object.")
        return data

    def cookie(self, naam: str) -> str | None:
        for deel in (self.headers.get("Cookie") or "").split(";"):
            k, _, v = deel.strip().partition("=")
            if k == naam:
                return v
        return None

    def sessie(self) -> dict | None:
        return account.sessie(self.cookie(SESSIE_COOKIE))

    def zelfde_herkomst(self) -> bool:
        """Bescherming tegen verzoeken vanaf andere websites (CSRF)."""
        if self.headers.get("X-Vuurwerk") != "1":
            return False
        origin = self.headers.get("Origin")
        if origin:
            host = (self.headers.get("Host") or "").lower()
            if urlsplit(origin).netloc.lower() != host:
                return False
        return True

    def sessie_cookie(self, token: str, max_age: int) -> str:
        delen = [f"{SESSIE_COOKIE}={token}", "Path=/", "HttpOnly", "SameSite=Strict", f"Max-Age={max_age}"]
        if self.is_https():
            delen.append("Secure")
        return "; ".join(delen)

    # ── routes ──
    def do_HEAD(self):  # noqa: N802
        self.do_GET()

    def do_GET(self):  # noqa: N802
        if not self.host_ok():
            return self.stuur_json(HTTPStatus.FORBIDDEN, {"fout": "Onbekend domein."})
        pad = urlsplit(self.path).path
        if pad == "/api/winkel":
            with opslag.slot:
                return self.stuur_json(HTTPStatus.OK, publieke_catalogus(opslag.state))
        if pad == "/api/admin/sessie":
            g = account.gegevens()
            s = self.sessie()
            return self.stuur_json(HTTPStatus.OK, {"ingelogd": bool(s), "gebruiker": s["gebruiker"] if s else None, "accountIngesteld": bool(g)})
        if pad.startswith("/api/admin/"):
            if not self.sessie():
                return self.stuur_json(HTTPStatus.UNAUTHORIZED, {"fout": "Log opnieuw in."})
            with opslag.slot:
                if pad == "/api/admin/data":
                    return self.stuur_json(HTTPStatus.OK, admin_data(opslag.state))
                stempel = date.today().isoformat()
                if pad == "/api/admin/export.json":
                    return self.stuur_bestand(json.dumps(opslag.state, ensure_ascii=False, indent=1), f"vuurwerk-backup-{stempel}.json", "application/json; charset=utf-8")
                if pad == "/api/admin/export.csv":
                    return self.stuur_bestand(csv_export(opslag.state), f"vuurwerk-voorraad-{stempel}.csv", "text/csv; charset=utf-8")
            return self.stuur_json(HTTPStatus.NOT_FOUND, {"fout": "Niet gevonden."})
        if pad.startswith("/api/"):
            return self.stuur_json(HTTPStatus.NOT_FOUND, {"fout": "Niet gevonden."})
        if pad in PAGINAS:
            self.path = "/" + PAGINAS[pad]
        elif Path(pad).suffix.lower() not in TOEGESTANE_BESTANDEN or "/." in pad:
            return self.stuur_json(HTTPStatus.NOT_FOUND, {"fout": "Niet gevonden."})
        return super().do_HEAD() if self.command == "HEAD" else super().do_GET()

    def do_POST(self):  # noqa: N802
        if not self.host_ok():
            return self.stuur_json(HTTPStatus.FORBIDDEN, {"fout": "Onbekend domein."})
        pad = urlsplit(self.path).path
        if not pad.startswith("/api/admin/"):
            return self.stuur_json(HTTPStatus.NOT_FOUND, {"fout": "Niet gevonden."})
        if not self.zelfde_herkomst():
            return self.stuur_json(HTTPStatus.FORBIDDEN, {"fout": "Verzoek geweigerd."})
        try:
            data = self.lees_json()
            if pad == "/api/admin/login":
                return self.login(data)
            if pad == "/api/admin/logout":
                account.stop_sessie(self.cookie(SESSIE_COOKIE))
                return self.stuur_json(HTTPStatus.OK, {"ok": True}, [("Set-Cookie", self.sessie_cookie("", 0))])
            sessie = self.sessie()
            if not sessie:
                return self.stuur_json(HTTPStatus.UNAUTHORIZED, {"fout": "Log opnieuw in."})
            if pad == "/api/admin/wachtwoord":
                return self.wachtwoord(data, sessie)
            if pad == "/api/admin/actie":
                naam = data.get("actie")
                if naam not in ACTIES:
                    raise Fout("Onbekende actie.")
                with opslag.slot:
                    werkkopie = copy.deepcopy(opslag.state)
                    resultaat = ACTIES[naam](werkkopie, data) or {}
                    opslag.state = werkkopie
                    opslag.bewaar()
                    return self.stuur_json(HTTPStatus.OK, {"ok": True, **resultaat, "data": admin_data(opslag.state)})
            return self.stuur_json(HTTPStatus.NOT_FOUND, {"fout": "Niet gevonden."})
        except Fout as f:
            return self.stuur_json(f.status, {"fout": f.melding, **f.extra})

    def login(self, data: dict):
        ip = self.client_ip()
        if account.geblokkeerd(ip):
            return self.stuur_json(HTTPStatus.TOO_MANY_REQUESTS, {"fout": "Te veel mislukte pogingen. Probeer het over een kwartier opnieuw."})
        if not account.gegevens():
            return self.stuur_json(HTTPStatus.FORBIDDEN, {"fout": "Er is nog geen admin-account ingesteld. Doe dit op de server: python3 server.py --stel-login"})
        gebruiker = str(data.get("gebruiker") or "")[:100]
        wachtwoord = str(data.get("wachtwoord") or "")[:200]
        if not account.klopt(gebruiker, wachtwoord):
            account.mislukt(ip)
            time.sleep(0.5)
            return self.stuur_json(HTTPStatus.UNAUTHORIZED, {"fout": "Gebruikersnaam of wachtwoord klopt niet."})
        account.gelukt(ip)
        token = account.nieuwe_sessie(gebruiker)
        return self.stuur_json(HTTPStatus.OK, {"ok": True, "gebruiker": gebruiker}, [("Set-Cookie", self.sessie_cookie(token, SESSIE_DUUR))])

    def wachtwoord(self, data: dict, sessie: dict):
        ip = self.client_ip()
        if account.geblokkeerd(ip):
            return self.stuur_json(HTTPStatus.TOO_MANY_REQUESTS, {"fout": "Te veel mislukte pogingen. Probeer het later opnieuw."})
        if not account.klopt(sessie["gebruiker"], str(data.get("huidig") or "")[:200]):
            account.mislukt(ip)
            raise Fout("Je huidige wachtwoord klopt niet.", HTTPStatus.FORBIDDEN)
        nieuw_gebruiker = tekst(data.get("gebruiker"), 60) or sessie["gebruiker"]
        nieuw = str(data.get("nieuw") or "")
        if len(nieuw) > 200:
            raise Fout("Wachtwoord is te lang.")
        account.stel_in(nieuw_gebruiker, nieuw)
        token = account.nieuwe_sessie(nieuw_gebruiker)
        return self.stuur_json(HTTPStatus.OK, {"ok": True, "gebruiker": nieuw_gebruiker}, [("Set-Cookie", self.sessie_cookie(token, SESSIE_DUUR))])

    def list_directory(self, path):  # geen mapoverzichten
        self.stuur_json(HTTPStatus.NOT_FOUND, {"fout": "Niet gevonden."})
        return None

    def end_headers(self):
        if not getattr(self, "_headers_gezet", False):
            self._headers_gezet = True
            self.send_header("Cache-Control", "no-cache")
            self.beveiligingsheaders()
        super().end_headers()

    def log_message(self, fmt, *args):
        if "/api/" in (self.path or "") and str(args[1] if len(args) > 1 else "").startswith(("2", "3")):
            return
        sys.stderr.write("  %s %s\n" % (self.client_ip(), fmt % args))


class Server(ThreadingHTTPServer):
    allow_reuse_address = os.name != "nt"
    daemon_threads = True


def stel_login_in_cli() -> None:
    print("Admin-login instellen voor de vuurwerkwinkel.")
    gebruiker = input("Gebruikersnaam: ").strip()
    while True:
        w1 = getpass.getpass("Wachtwoord (min. 10 tekens): ")
        w2 = getpass.getpass("Herhaal wachtwoord: ")
        if w1 != w2:
            print("De wachtwoorden zijn niet gelijk, probeer opnieuw.")
            continue
        try:
            account.stel_in(gebruiker, w1)
        except Fout as f:
            print(f.melding)
            if "gebruikersnaam" in f.melding.lower():
                gebruiker = input("Gebruikersnaam: ").strip()
            continue
        break
    print(f"Opgeslagen in {ACCOUNT_BESTAND}. Je kunt nu inloggen op /admin als '{gebruiker}'.")
    print("Draait de server al? Dan werkt het nieuwe wachtwoord meteen; bestaande sessies blijven tot een herstart geldig.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Vuurwerkwinkel met beheer.")
    parser.add_argument("--host", default=os.environ.get("VUURWERK_HOST", "127.0.0.1"))
    parser.add_argument("--poort", type=int, default=int(os.environ.get("PORT", 8000)))
    parser.add_argument("--domein", default=os.environ.get("VUURWERK_DOMEIN", ""), help="publieke domeinnaam, bijv. vuurwerk.enshrouded.site")
    parser.add_argument("--stel-login", action="store_true", help="admin-gebruikersnaam en -wachtwoord instellen")
    parser.add_argument("--geen-browser", action="store_true", help="open niet automatisch de browser")
    args = parser.parse_args()

    if args.stel_login:
        stel_login_in_cli()
        return

    publieke_domeinen.update(d.strip().lower() for d in args.domein.split(",") if d.strip())
    opslag.laad()

    if not account.gegevens():
        gebruiker = os.environ.get("ADMIN_GEBRUIKER", "").strip()
        wachtwoord = os.environ.get("ADMIN_WACHTWOORD", "")
        if gebruiker and wachtwoord:
            try:
                account.stel_in(gebruiker, wachtwoord)
                print(f"  Admin-account '{gebruiker}' aangemaakt uit ADMIN_GEBRUIKER/ADMIN_WACHTWOORD.")
            except Fout as f:
                print("  Admin-account niet aangemaakt:", f.melding)
        else:
            print("  Let op: er is nog geen admin-account. Stel het in met: python3 server.py --stel-login")

    try:
        server = Server((args.host, args.poort), Handler)
    except OSError as fout:
        sys.exit(f"Kan niet starten op {args.host}:{args.poort}: {fout}")

    url = f"http://localhost:{server.server_address[1]}/"
    print("\n  ✦ Vuurwerkwinkel draait op", url, " (beheer:", url + "admin)")
    if publieke_domeinen:
        print("    Publiek domein:", ", ".join(sorted(publieke_domeinen)))
    elif args.host not in ("127.0.0.1", "localhost"):
        print("    Let op: geen --domein opgegeven, elk domein wordt geaccepteerd.")
    print("    Gegevens:", WINKEL_BESTAND, "\n")
    if not args.geen_browser and args.host in ("127.0.0.1", "localhost"):
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n  Gestopt.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
