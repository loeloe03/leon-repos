# Gitaarapp

Native Android-oefenapp voor akoestische gitaar (vingerstijl). Eén gebruiker, geen server, geen
INTERNET-recht. Alle tekst in de app is Nederlands; namen in de code zijn ook Nederlands.

## Opbouw

- `kern/`: pure Kotlin zonder Android, alles wat te testen is op de computer.
  - `inhoud/` akkoorden, patronen, 12 weken. Letterlijk uit de beschrijving; niet "verbeteren".
  - `maat/` `Maatmotor` rendert en telt in samples; `Tijdlijn` geeft achtsten door aan UI en luisteren;
    `Klok` koppelt luidspreker en microfoon via tijdstempels.
  - `geluid/` tik en Karplus-Strong. Noten worden vooraf gemaakt (`Notenvoorraad.bereidVoor`).
  - `luisteren/` aanslagen, noten controleren, oordelen, stemmen, akkoordcheck, ijking.
  - `regels/` tempo, tempotrap, rapport, verbeterpunt, oefentimer, logboek als JSON.
  - `hals/` drieklanken en quiz.
- `app/`: Android. Compose, Room, DataStore, AudioTrack en AudioRecord.
  - `audio/` `AudioEngine` en `Microfoon` (echt geluid, niet te testen op de computer), daarboven
    `Luisterpost` (één plek die luistert, met de ijking) en `Oefenmotor` (maat plus beoordeling).
  - `oefenen/` `Oefenregie` zet een oefening klaar, `Sessiebeheer` houdt de vier blokken en de tijd bij.
  - `opslag/` Room voor sessies, DataStore (één JSON-bestand) voor voorkeuren, WAV voor testopnames.
  - `ui/` thema, onderdelen en schermen. Elk scherm is `XScherm(model)` plus `XInhoud(stand)` zonder
    model, zodat het te tekenen is in `SchermTest`.
  - `GitaarApplicatie.Onderdelen` bindt alles; tests vervangen geluid en microfoon door `Nabootsing`.

## Regels die niet mogen breken

- De maat komt uit samples. Geen `delay`, `Timer` of `Handler` voor timing; de UI volgt de engine.
- Op de audiothread: niets genereren, niet wachten, geen bestanden.
- De app controleert verwachte noten en schrijft niet uit wat er klinkt.
- **Onzeker telt nooit als fout.** Bij twijfel onzeker.
- Een scherm zet de microfoon alleen uit als het zelf luistert; er kan nog een patroon
  van een ander scherm doorspelen.
- Beweer nergens dat de app hoort welke snaar of vinger er gebruikt is.
- Audio wordt niet bewaard, behalve de testopnames die de gebruiker zelf maakt.
- Keystore en wachtwoorden nooit in git. Elke release met dezelfde sleutel en een hogere `versionCode`.
- Room: elke schemawijziging krijgt een migratie, nooit destructief. Het logboek moet blijven.

## Commando's

```
./gradlew :kern:test                               # regels, motor en herkenning (ongeveer 1 minuut)
./gradlew :kern:test -Dgitaar.samples=map          # ook met losse noten van een echte gitaar: <midi>.wav
./gradlew :kern:test -Dgitaar.opnames=map          # eigen testopnames uit de app beoordelen
./gradlew :app:testDebugUnitTest                   # opslag, sessie, hele app; beelden in app/build/schermen
./gradlew :app:lintDebug                           # Android-controle, hoort zonder fouten te zijn
./gradlew :app:assembleRelease -Pgitaar.keystore=pad/naar/keystore.properties   # ondertekende APK
```

Losse noten: `nbrosowsky/tonejs-instruments` op GitHub, map `samples/guitar-acoustic` (CC-BY 3.0),
omgezet naar 48 kHz mono 16 bit met het MIDI-nummer als naam. Niet in de repo.

`SchermTest` tekent elk scherm (licht, donker, letters op 150%) en controleert daarbij dat alles wat
aantikbaar is een naam heeft voor TalkBack en minstens 48 dp groot is. Bekijk de beelden na een wijziging.

De keystore staat niet in de repo. De gebruiker heeft `gitaarapp.jks` en `keystore.properties`; vraag
erom als er een release nodig is en maak nooit een nieuwe sleutel.

## Drempels van de herkenning aanpassen

De constanten in `PatroonLuisteraar` en `Nootmeter` zijn afgesteld op de testset; zie
`docs/herkenning.md` voor cijfers en redenen. Draai na elke wijziging `HerkenningTest` met én zonder
`-Dgitaar.samples` en werk de cijfers bij. Testnamen in ASCII houden (anders breekt het rapport).
