#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python tools/android_template.py "$@"
digest="$(sha256sum build/pulso-flet-template.zip | cut -c1-16)"
template="$PWD/build/pulso-flet-template-$digest.zip"
cp build/pulso-flet-template.zip "$template"
flet build apk --yes --arch arm64-v8a --build-number 12 \
  --bundle-id com.mercury.lector_guia_bloque_0 --template "$template" \
  --log-format plain -v --skip-flutter-doctor
