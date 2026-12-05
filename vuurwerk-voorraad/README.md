# ✦ Vuurwerk Voorraad

Lokale website voor het voorraadbeheer van je vuurwerk. Elk product heeft een eigen geanimeerde show en gekoppelde YouTube-productvideo's.
Alles draait op je eigen computer: geen account, geen cloud, geen extra pakketten.

## Starten

| Systeem | Hoe |
|---|---|
| **Windows** | Dubbelklik op `start.bat` |
| **macOS / Linux** | Dubbelklik op `start.command` (of `./start.command` in een terminal) |
| **Handmatig** | `python server.py` (poort kiezen: `python server.py --poort 8080`) |

De browser opent vanzelf op **http://localhost:8000**. Stoppen kan met Ctrl+C of door het venster te sluiten.
Je hebt alleen [Python 3](https://www.python.org/downloads/) nodig; de server gebruikt alleen de standaardbibliotheek.

> Je kunt `index.html` ook direct openen (dubbelklikken). De voorraad wordt dan in de browser bewaard,
> en video's openen in een nieuw tabblad op YouTube. YouTube laat video's niet afspelen in een pagina die als los bestand is geopend.

### In Claude (ook op je telefoon)

Dezelfde app draait ook als privépagina in Claude: **https://claude.ai/artifact/1c2dDJZjkgvePwR3MCzk75**

- De voorraad staat dan online in je Claude-account: op je telefoon en computer zie je dezelfde voorraad.
  Wijzigingen van een ander apparaat komen er vanzelf bij. Verkopen die je deed terwijl de verbinding even weg was,
  worden samengevoegd zodra de pagina weer verbinding heeft.
- Video's openen op YouTube zelf (Claude laat geen YouTube-speler in een pagina toe).
- Export (CSV) en back-up (JSON) gaan via de downloadknop van Claude.
- Deze online voorraad staat los van `data/voorraad.json` van de lokale versie. Overzetten kan met
  *Download back-up* in de ene versie en *Back-up terugzetten* in de andere.

## Wat kan het?

- **Showroom**: elke productkaart heeft een eigen vuurwerkanimatie in de kleuren en effecten van het product
  (waaier, I-shape, fontein, crackling, mortieren, …), met voorraadbalk, prijs, marge en snelknoppen *Verkoop 1* / *＋1*.
- **Productdetails**: grote animatie, YouTube-video('s) afspelen in de app, specificaties, effecten, prijzen en marge,
  verkopen registreren (aantal, prijs, notitie), bijboeken, tellen/corrigeren en de geschiedenis per product.
- **Tabel**: dezelfde opbouw als je Excel-lijst (per levering, met subtotalen en totaal) plus voorraad, verkocht en omzet.
- **Logboek**: alle verkopen en correcties, elke regel is ongedaan te maken.
- **Showmodus**: schermvullende show die elke 8 seconden naar het volgende product gaat (pijltjestoetsen werken ook).
- **Overzicht** bovenaan: voorraad, inkoop (excl./incl. btw), verkocht, winst tot nu toe en verwachte winst bij uitverkoop.
- Zoeken, filteren (categorie, levering, "alleen aandacht nodig") en sorteren.
- Producten toevoegen, bewerken en verwijderen; YouTube-links koppelen door ze te plakken.
- **Export** naar CSV (opent in Excel), **back-up** als JSON en back-up terugzetten (menu ⋯).

## Opslag

- Via de server: `data/voorraad.json`, plus elke dag automatisch één back-up in `data/backups/`.
- De map `data/` staat in `.gitignore`, zodat je voorraad niet per ongeluk in git belandt.
- Kostprijs per stuk = inkoopprijs × 1,21 (btw) ÷ stuks per doos. Marge = winkelprijs − kostprijs.

## Nog even nalopen

Een paar dingen stonden niet (eenduidig) in de inkooplijst. De app geeft dit aan met een blauw label:

| Product | Wat |
|---|---|
| Shockmania Xtreme Box, Multicolor Clouds, WCKD Winners, Crackling Shock, Conic Crackling Brothers | **Stuks per doos** onbekend: vul in op de kaart, dan wordt de voorraad berekend |
| Professional | Soort en **winkelprijs** ontbreken. Vermoedelijk de Geisha *Professional 64's* (art. 1727) |
| Big Box | Vermoedelijk de Rubro *Big Box XXL* (er bestaan meerdere "Big Box"-producten) |
| Multicolor clouds? | Stond met vraagteken in de lijst; gekoppeld aan Vuurwerkmania *Multicolor Clouds 108's* |
| The Five Legends | Gerekend als 1 doos = set van 5 cakes, verkocht per cake |
| Conic Crown Fountain | 12 per doos komt van een webshop-vermelding; controleer met je eigen doos |
| Super Selection, Jungle Viper Assault, Conic Crown Fountain | Geen YouTube-video gevonden: gebruik *Zoek op YouTube* in de details en plak de link |

## Bestanden

```
index.html          pagina
css/style.css       opmaak
js/producten.js     startvoorraad uit de inkooplijst + productinfo + video's
js/kunst.js         animatie-engine (canvas)
js/app.js           voorraadbeheer, weergaven, opslag
server.py           lokale server + opslag in data/voorraad.json
start.bat / start.command
```

De animaties zijn een artistieke impressie per producttype; de video's laten het echte vuurwerk zien.
