# Marco in de Medina

Een klein 3D-spel voor de telefoon. Marco loopt vrij door een medina in Marokko, koopt en dingt af bij Hassan, drinkt muntthee bij Omar en maakt foto's aan zee. Achter de deur van de riad begint **Five Nights with Marco**: Hendrik Jan ligt in bed en Marco wil hem wakker maken voor muntthee. Alles werkt zonder internet.

## Spelen

- **Alleen:** open `medina.html` in Chrome.
- **Nieuw in 1.4:** de woestijn (deur boven aan de trap): vier buggy's voor twee personen, een rally met tijden, schansen, een oase, een kasbah met een schat en Moha in het Berberkamp. Alles ook samen.
- **Nieuw in 1.3:** Leon en Justin als figuur, een keuzescherm voor vier figuren, voicechat over de hotspot, en sjaals, tulbanden, een strohoed en nieuwe djellaba's bij Hassan.
- **Nieuw in 1.2:** verkopers lopen achter je aan (de prijs zakt zolang je doorloopt) en een agent houdt je aan als je rent op het plein: boete, koffiegeld of wegrennen.
- **Samen, via een hotspot (Android, iPhone, laptop):**
  1. Installeer `medina.apk` op één Android-telefoon. Die telefoon is de gastheer.
  2. Zet de hotspot aan en open in het spel *Samen spelen*.
  3. Vrienden verbinden met de hotspot en scannen de QR-code. Het spel opent in hun browser; ze hoeven niets te installeren. Op een iPhone is iOS 16.4 of nieuwer nodig.
- **Een laptop als gastheer:** `java android/src/spel/medina/Server.java medina.html` (Java 11 of nieuwer).

Er kunnen acht spelers tegelijk meedoen. In de riad ligt de een in bed en is de ander Marco.

Besturing op de computer: WASD en muis, E voor een actie. In de riad: A/D deur en luik, Q/E licht, spatie camera's.

## Bouwen

| map | inhoud |
| --- | --- |
| `src/` | het spel (three.js) |
| `android/` | servertje, Android-app en `bouw.sh` |
| `tools/` | modellen, kleding, medina, riad en lichtberekening (Python met Blender als module `bpy`) |

De gezichtsmetingen, de gebouwde modellen en het spel zelf staan bewust **niet** in deze openbare repo, omdat ze echte mensen voorstellen. Zonder die bestanden (`tools/*_face.json`, `tools/*_snap.json`, `tools/hendrik.py`, `tools/fitface.py`) kun je de twee hoofdpersonen niet opnieuw bouwen.

    node tools/build.mjs <bouwmap> <npm-map> medina.html      # three, esbuild, qrcode-generator, @fontsource/reem-kufi
    bash android/bouw.sh medina.html medina.apk
    node tools/test_haggle.mjs && node tools/test_nights.mjs

`bouw.sh` ondertekent met een sleutel buiten de repo (`~/.medina-sleutel.jks`). Bewaar die: alleen met dezelfde sleutel installeer je een nieuwe versie over de oude heen.

## Met dank aan

MakeHuman (basislichaam en huid, CC0) · three.js (MIT) · qrcode-generator (MIT) · Reem Kufi (SIL OFL)
