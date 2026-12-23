#!/bin/bash
# bouw.sh <medina.html> <uit.apk> [werkmap]  : maakt de Android-app
# nodig (Ubuntu): apt install aapt apksigner zipalign dalvik-exchange libandroid-23-java android-sdk-platform-23 en een JDK
set -e; D="$(cd "$(dirname "$0")" && pwd)"; HTML="$(realpath "$1")"; UIT="$(realpath -m "$2")"; W="${3:-$(mktemp -d)}"; J="${ANDROID_JAR:-/usr/lib/android-sdk/platforms/android-23/android.jar}"
rm -rf "$W/klas" "$W/assets" "$W/dex"; mkdir -p "$W/klas" "$W/assets" "$W/dex"; cp "$HTML" "$W/assets/medina.html"
javac -nowarn --release 8 -cp "$J" -d "$W/klas" "$D"/src/spel/medina/*.java 2> "$W/javac.txt" || { cat "$W/javac.txt"; exit 1; }
dalvik-exchange --dex --min-sdk-version=26 --output="$W/dex/classes.dex" "$W/klas"
# medina.html onverpakt (-0 html): dan is de lengte bekend en start het sneller
aapt package -f -M "$D/AndroidManifest.xml" -S "$D/res" -A "$W/assets" -I "$J" -0 html -F "$W/a.apk"
(cd "$W/dex" && aapt add "$W/a.apk" classes.dex > /dev/null); zipalign -f 4 "$W/a.apk" "$W/b.apk"
# eigen sleutel buiten de repo; bewaar hem om later over een oudere versie heen te kunnen installeren
S="${MEDINA_SLEUTEL:-$HOME/.medina-sleutel.jks}"; [ -f "$S" ] || keytool -genkeypair -keystore "$S" -storepass medina-lokaal -alias medina -keyalg RSA -keysize 2048 -validity 10000 -dname "CN=Medina" 2>/dev/null
apksigner sign --ks "$S" --ks-pass pass:medina-lokaal --min-sdk-version 26 --out "$UIT" "$W/b.apk"; rm -f "$UIT.idsig"; apksigner verify --min-sdk-version 26 "$UIT"; ls -la "$UIT"
