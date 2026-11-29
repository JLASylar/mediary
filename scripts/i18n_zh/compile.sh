#!/bin/sh
# Compile the Chinese catalogs (msgfmt --check fails on any placeholder / header error).
set -eu
cd "$(dirname "$0")/../../src/locale"
for f in zh_Hans/LC_MESSAGES/*.po zh_Hant/LC_MESSAGES/*.po; do
  msgfmt --check -o "${f%.po}.mo" "$f"
done
echo "compiled zh_Hans + zh_Hant"
