#!/usr/bin/env bash
# Run as the unprivileged rendering account. Cache only the two Noto collections.
set -euo pipefail
cd "$(dirname "$0")"
cache="$HOME/.local/share/kpop-whatif/fonts"
available() {
  [[ -s "$1/NotoSansCJK-Regular.ttc" && -s "$1/NotoSansCJK-Bold.ttc" ]]
}
if ! available "$cache" && ! available /usr/share/fonts/opentype/noto; then
  tmp=$(mktemp -d)
  trap 'rm -rf "$tmp"' EXIT
  (
    cd "$tmp"
    apt-get -o Acquire::Retries=3 download fonts-noto-cjk
    dpkg-deb -x fonts-noto-cjk_*.deb unpacked
    mkdir -p "$cache"
    install -m 644 unpacked/usr/share/fonts/opentype/noto/NotoSansCJK-{Regular,Bold}.ttc "$cache/"
  )
fi
"${1:-python3}" - <<'PY'
from render import font
for bold in (False, True):
    f=font(44,bold,"민주 윤아 원희")
    print("Korean glyphs verified:",*f.getname())
PY
