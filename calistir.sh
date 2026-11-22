#!/usr/bin/env sh
# Kullanım:
#   ./calistir.sh baslangic.json talepler.jsonl          > sonuclar.jsonl
#   ./calistir.sh baslangic.json talepler.jsonl --canli  > gunluk.jsonl
KOK="$(cd "$(dirname "$0")" && pwd)"
if command -v python3 >/dev/null 2>&1; then PY=python3; else PY=python; fi
PYTHONPATH="$KOK${PYTHONPATH:+:$PYTHONPATH}" exec "$PY" -m rezervasyon "$@"
