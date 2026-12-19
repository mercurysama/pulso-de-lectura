#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
bundle_id=com.mercury.lector_guia_bloque_0
extra=()
if [[ "${1:-}" == --debug ]]; then
  shift
  bundle_id="${PULSO_DEBUG_BUNDLE_ID:-com.mercury.pulso_lectura_debug}"
  extra=(--product "${PULSO_DEBUG_PRODUCT:-Pulso de Lectura (Pruebas)}" --output build/apk-debug --flutter-build-args=--debug)
fi
python tools/android_template.py "$@"
digest="$(sha256sum build/pulso-flet-template.zip | cut -c1-16)"
template="$PWD/build/pulso-flet-template-$digest.zip"
cp build/pulso-flet-template.zip "$template"
flet build apk --yes --arch arm64-v8a --build-number "${PULSO_BUILD_NUMBER:-20}" \
  --bundle-id "$bundle_id" --template "$template" \
  --log-format plain -v --skip-flutter-doctor "${extra[@]}"
