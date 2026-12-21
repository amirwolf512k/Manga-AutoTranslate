#!/usr/bin/env bash
set -euo pipefail
umask 077
: "${MANGA_SIGNING_B64:?Missing Android signing keystore}"
: "${MANGA_SIGNING_PASSWORD:?Missing Android signing password}"
(( $# > 0 )) || exit 1
tools=$(find "$ANDROID_HOME/build-tools" -type f -name apksigner | sort -V | tail -1)
test -x "$tools"
key=$(mktemp "$RUNNER_TEMP/manga-sign.XXXXXXXX")
trap 'rm -f "$key"' EXIT
printf '%s' "$MANGA_SIGNING_B64" | base64 --decode > "$key"
unset MANGA_SIGNING_B64
expected=d7e5a3c9c6ff07edb4b2cc5365714c5e9fba47f81cdc41055aff88aee141d47f
for apk in "$@"; do
  test -s "$apk"
  "$tools" sign --ks "$key" --ks-key-alias manga \
    --ks-pass env:MANGA_SIGNING_PASSWORD --key-pass env:MANGA_SIGNING_PASSWORD \
    --v1-signing-enabled true --v2-signing-enabled true \
    --v3-signing-enabled true --v4-signing-enabled false "$apk"
  info=$("$tools" verify --verbose --print-certs "$apk")
  grep -Fqx "Signer #1 certificate SHA-256 digest: $expected" <<< "$info"
  grep -F 'Verified using v2 scheme (APK Signature Scheme v2): true' <<< "$info"
  sha256sum "$apk"
done
