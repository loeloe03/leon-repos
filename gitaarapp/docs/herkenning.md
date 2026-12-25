# Herkenning: cijfers en keuzes

Testset: alle 10 patronen op alle 11 akkoordschema's, 60 en 90 bpm, met ruis (-62 dB), galm,
wisselende aanslagsterkte (7 dB), plukplaats, kleine ontstemming en een menselijke spreiding van
±10 ms. Gemeten met andere toevalsgetallen dan waarop is afgesteld. Stand Normaal.

Twee klankbronnen:
- **Synthetisch**: Karplus-Strong met nageltik. Draait altijd mee.
- **Echte noten**: losse opnames van een akoestische gitaar, door de testset achter elkaar gezet.
  Dit is echte snaarklank, maar geen echte speler, kamer of telefoon.

| Meting | Doel | Eerste proef | Synthetisch | Echte noten |
|---|---|---|---|---|
| Juiste noten als goed | ≥ 95% | 93,8% | 97,7% | 97,0% |
| Juiste noten als onzeker | | 6,0% | 2,2% | 2,6% |
| Juiste noten onterecht fout | ≤ 2% | 0,2% | 0,1% | 0,3% |
| Weggelaten noten die als goed doorglippen | | 9,8% | 0,5% | 1,7% |
| Verkeerde noten die als goed doorglippen | | 8,2% | 1,2% | 1,9% |
| 60 ms verschoven, als vroeg of laat herkend | | | 97,4% | 95,8% |
| 120 ms verschoven, als gemist (buiten venster) | | | 98,8% | 95,7% |

De eerste proef gebruikte andere simulaties, dus die kolom is geen zuivere vergelijking.

Buiten het schema (dat tot 92 bpm gaat) wordt het lastiger: op 160 bpm is 87% van de echte noten
goed, 11,5% onzeker en 2% onterecht fout.

| Overig | Synthetisch | Echte noten |
|---|---|---|
| Akkoordcheck, schone snaar goed | 100% | 97% |
| Akkoordcheck, doffe snaar als dof / onzeker / goed | 30 / 6 / 0 | 25 / 11 / 0 |
| Schone akkoordwissels geteld | 97 van 99 | 92 van 99 |
| Drieklanken, juiste noot goed / onzeker | 97% / 2% | 97% / 3% |
| Drieklanken, verkeerde noot toch goed | 0 van 88 | 3 van 88 |
| Speelquiz, juiste vorm herkend en goedgekeurd | 30 van 32 | 30 van 32 |
| Speelquiz, majeur en mineur verward | 0 | 0 |
| Eén aanslag: schone snaar onterecht dof | 0 van 261 | 0 van 261 |
| Eén aanslag: doffe snaar gevonden | 12 van 27 | 8 van 27 |

De snelle controle met één aanslag vindt dus minder dan de helft van de doffe snaren: hoge snaren
vallen samen met boventonen van de bas. De check snaar voor snaar is de betrouwbare.

## Hoe een noot wordt beoordeeld

1. Aanslag zoeken binnen het venster; de aanslag waarbij de verwachte noten het duidelijkst nieuw zijn wint.
2. Per noot 4 (laag: 6) boventonen meten van 12 tot 162 ms na de aanslag, tegen 90 ms ervoor.
   Bewijs = gestegen én hoger dan de halve tonen ernaast.
3. Een buurnoot die gemiddeld 6 dB sterker is: andere noot. Vanaf 2 dB: onzeker.
4. Noot 14 dB zachter dan de rest van de knijp: onzeker (de klankkast dreunt mee).
5. Octaaf dat geheel in de basnoot valt: alleen goed als de gedeelde boventonen 3,5 dB uitsteken.
6. Dezelfde noot klonk minder dan 0,45 s geleden en klinkt nog: onzeker, niet gemist.
