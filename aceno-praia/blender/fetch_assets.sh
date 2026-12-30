#!/usr/bin/env bash
# Baixa os assets externos do aceno-praia com URL fixa e checagem SHA-256 (hashes conferidos em 2026-12-30).
# Nada binario vai para o repositorio: o workflow roda isto com actions/cache em $ASSETS_DIR.
#   ASSETS_DIR=~/.cache/aceno-assets bash blender/fetch_assets.sh
set -euo pipefail
ASSETS_DIR="${ASSETS_DIR:-$(cd "$(dirname "$0")" && pwd)/_assets}"
mkdir -p "$ASSETS_DIR"

# arquivo | sha256 | url principal | url espelho
ASSETS=(
  "noordhoek_sunset_4k.hdr|7922209afff8731df0c9f67e284c9ead8c090012889f41f7eaa305401edcd2ad|https://dl.polyhaven.org/file/ph-assets/HDRIs/hdr/4k/noordhoek_sunset_4k.hdr|"
  "add-on-mpfb-v2.0.18.zip|c075b3e9b94b8e5556a5f03f4653602d02ea306de08126e8f55ed6dee28a2dad|https://extensions.blender.org/download/sha256:c075b3e9b94b8e5556a5f03f4653602d02ea306de08126e8f55ed6dee28a2dad/add-on-mpfb-v2.0.18.zip|"
  "makehuman_system_assets_cc0.zip|b542127a8e25547c7c29c19f2d1d2adb9a664c80396ecd694095dbc8028a0107|https://files.makehumancommunity.org/asset_packs/makehuman_system_assets/makehuman_system_assets_cc0.zip|https://files1.makehumancommunity.org/asset_packs/makehuman_system_assets/makehuman_system_assets_cc0.zip"
  "faceunits01.zip|d113107bd7eb59f3af4df6fc0ec29bfcc593f496d0b336aec14f086a80ce7146|https://files.makehumancommunity.org/functional/faceunits01.zip|https://files1.makehumancommunity.org/functional/faceunits01.zip"
  "visemes02.zip|a69ab6fb95ddd5f56f70acc7e859f5f9c6ae613c527d577ea1571eff2183d29e|https://files.makehumancommunity.org/functional/visemes02.zip|https://files1.makehumancommunity.org/functional/visemes02.zip"
)
# Licencas: HDRI Poly Haven CC0; MPFB GPL-3.0 (ferramenta, nao entra no render); packs MakeHuman CC0.

ok() { [ -f "$1" ] && echo "$2  $1" | sha256sum -c --status; }

for entry in "${ASSETS[@]}"; do
  IFS='|' read -r name sha url mirror <<<"$entry"
  dest="$ASSETS_DIR/$name"
  if ok "$dest" "$sha"; then echo "ok (cache): $name"; continue; fi
  rm -f "$dest"
  for u in "$url" "$mirror"; do
    [ -z "$u" ] && continue
    echo "baixando $name <- $u"
    if curl -fL --retry 3 --retry-delay 5 -o "$dest.part" "$u"; then
      mv "$dest.part" "$dest"
      if ok "$dest" "$sha"; then echo "ok: $name"; break; fi
      echo "hash errado em $name (de $u)"; rm -f "$dest"
    fi
  done
  ok "$dest" "$sha" || { echo "FALHA: $name"; exit 1; }
done
echo "assets prontos em $ASSETS_DIR"
