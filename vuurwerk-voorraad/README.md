# Vuurwerkwinkel met beheer

Een webwinkel voor de vuurwerkvoorraad (zonder online betalen) met een beheerpagina.

- **Winkel** (`/`): alle producten met prijs, inhoud, specificaties en YouTube-video's. Klanten zetten
  producten en voordeelpakketten in een winkelmand, zien het totaal (met staffelkorting en gratis
  cadeaus) en maken een **bestellijst** die ze via WhatsApp, e-mail, kopiëren, printen/PDF of als
  bestand doorsturen. De lijst bevat een bestelcode, bijvoorbeeld `3SM-10CS-1KP`, en een link
  die de winkelmand opnieuw opent.
- **Beheer** (`/admin`, met login): voorraad, inkoop- en kostprijs, marge, wat er verkocht is,
  bestellingen samenstellen en **doordrukken** (de voorraad wordt dan afgeboekt), annuleren
  (de voorraad komt terug), aanbiedingen, logboek, instellingen, back-ups en CSV-export.

Alleen de Python-standaardbibliotheek, geen database en geen extra pakketten nodig.
Alle gegevens staan in `data/winkel.json`, en elke dag maakt de server een back-up in `data/backups/`.

## Lokaal starten

```sh
python3 server.py --stel-login   # eenmalig: gebruikersnaam + wachtwoord voor /admin
python3 server.py                # http://localhost:8000  en  http://localhost:8000/admin
```

Op Windows dubbelklik je `start.bat`, op macOS `start.command`.

## Online zetten op vuurwerk.enshrouded.site (Cloudflare Tunnel)

Met een Cloudflare Tunnel hoeft er op je server geen poort open en hoef je geen certificaat te
regelen. Voorwaarde: het domein `enshrouded.site` staat in je Cloudflare-account.

### Met Docker (aanbevolen)

1. **Tunnel maken.** Ga in het Cloudflare-dashboard naar **Zero Trust → Networks → Tunnels →
   Create a tunnel** en kies *Cloudflared*. Geef hem een naam (bijv. `vuurwerk`). Kies bij de
   installatie *Docker* en kopieer het token, dat is alles na `--token`.
2. **Publieke hostname.** Voeg in dezelfde tunnel een *Public hostname* toe:
   - Subdomain `vuurwerk`, Domain `enshrouded.site`
   - Service **HTTP** → `vuurwerk:8000`

   Cloudflare maakt het DNS-record zelf aan.
3. **Op de server:**
   ```sh
   git clone <deze repository> vuurwerk && cd vuurwerk/vuurwerk-voorraad
   cp .env.example .env          # zet je TUNNEL_TOKEN in .env
   docker compose up -d --build
   docker compose exec vuurwerk python server.py --stel-login
   ```
4. Open **https://vuurwerk.enshrouded.site**. Het beheer staat op
   **https://vuurwerk.enshrouded.site/admin**.

Draait er op de server al een `cloudflared` voor andere sites (bijv. je Enshrouded-server)?
Dan kun je de `cloudflared`-service uit `docker-compose.yml` weghalen. Zet de regels bij `ports:`
aan (`127.0.0.1:8000:8000`) en laat de bestaande tunnel naar `http://localhost:8000` wijzen.

Bijwerken naar een nieuwe versie: `git pull && docker compose up -d --build`. De gegevens staan in
het Docker-volume `vuurwerk-data` en blijven bewaard.

### Zonder Docker (systemd)

Zie `deploy/vuurwerk.service`. Bovenin dat bestand staan de commando's. Installeer daarna
`cloudflared` op de server (`cloudflared service install <token>`) en laat de public hostname
naar `http://localhost:8000` wijzen.

## Admin-login

- Instellen of vergeten: `python3 server.py --stel-login`, of in Docker
  `docker compose exec vuurwerk python server.py --stel-login`. Dit overschrijft de bestaande login.
- Wijzigen kan ook in het beheer onder **Instellingen → Login wijzigen**.
- Het wachtwoord wordt alleen als hash bewaard (PBKDF2, 600.000 rondes) in `data/admin.json`.
- Na 5 foute pogingen wordt een IP-adres een kwartier geblokkeerd. Je sessie blijft 7 dagen geldig.
- Extra slot (optioneel): zet in Cloudflare Zero Trust een **Access-application** op
  `vuurwerk.enshrouded.site/admin` én `vuurwerk.enshrouded.site/api/admin`. Alleen jouw
  e-mailadres komt dan nog bij de inlogpagina.

## Verkoopregels

Per product stel je in het beheer in:

| Instelling | Betekenis | Nu ingesteld |
|---|---|---|
| **Reserve** | Zoveel blijft er altijd over en wordt niet verkocht | 1 bij elk product ("alles op één na") |
| **Max. te verkopen totaal** | Verkooplimiet, ook als er meer op voorraad is | Event Scorpion Box: 1 |
| **Te koop** | Uit = niet zichtbaar in de winkel | Uit: Jungle Viper Assault, Big Box XXL, Super Selection |

*Te koop* = voorraad − reserve, binnen de verkooplimiet. Dat aantal zien klanten in de winkel.
Bij het doordrukken waarschuwt het beheer als een bestelling buiten deze regels valt. Je kunt dan
bewust "toch doordrukken", maar nooit meer dan er op voorraad is.

## Aanbiedingen

Alles is aan te passen onder **Beheer → Aanbiedingen**. Daar zie je per pakket en per cadeautrap
ook de kostprijs en de marge.

- **Staffelprijzen:** Shockmania (3+ € 8, 6+ € 7), Crackling Shock (5+ € 3, 10+ € 2,50, 20+ € 2,25),
  Conic Crown Fountain (2+ € 18, 4+ € 16,50), Conic Crackling Brothers (5+ € 4, 10+ € 3,50).
- **Voordeelpakketten:** Knetterpakket € 65 (los € 107), Fonteinfeest € 49 (los € 70),
  Shock & Crackle Box € 65 (los € 115).
- **Gratis vanaf** € 50 / € 100 / € 200 / € 350: oplopend van 5 Crackling Shock tot
  20 Crackling Shock + 10 Crackling Brothers + 4 Shockmania + 2 Crown Fountains.
  De klant krijgt de hoogste trap die hij haalt, beperkt tot wat er nog te koop is.

## Zo loopt een bestelling

1. De klant stelt in de winkel zijn mand samen en stuurt de bestellijst, bijvoorbeeld via WhatsApp.
   Vul onder *Instellingen* je WhatsApp-nummer in, dan gaat het bericht direct naar jou.
2. In het beheer klik je **Nieuwe bestelling** en plak je het bericht onder *Bestellijst van een
   klant overnemen*. Producten, aantallen, naam en telefoon worden automatisch ingevuld.
3. Pas aan wat nodig is: aantallen, een eigen prijs per regel, extra korting of handmatige cadeaus.
   Daarna kies je **Doordrukken**. De voorraad wordt afgeboekt, ook de losse onderdelen van
   pakketten en de cadeaus, en alles komt in het logboek.
4. Een doorgedrukte bestelling kun je **annuleren** (de voorraad komt terug) of terugzetten naar
   concept om hem aan te passen.

## Bestanden

```
server.py            webserver + API (winkel, beheer, login)
startdata.json       beginvoorraad (uit inkoop_vw.xlsx) en aanbiedingen; wordt eenmalig naar data/ gekopieerd
site/                winkel (index.html, winkel.js), beheer (admin.html, admin.js) en gedeelde rekenlogica (prijzen.js)
data/                gegevens, admin-login en dagelijkse back-ups (niet in git)
Dockerfile, docker-compose.yml, .env.example    hosting met Cloudflare Tunnel
deploy/vuurwerk.service                         alternatief zonder Docker
```
