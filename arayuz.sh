#!/usr/bin/env sh
# Web arayüzü sunucusunu başlatır (varsayılan port: 8000)
KOK="$(cd "$(dirname "$0")" && pwd)"
if command -v python3 >/dev/null 2>&1; then PY=python3; else PY=python; fi
PYTHONPATH="$KOK${PYTHONPATH:+:$PYTHONPATH}" exec "$PY" -m web.sunucu "$@"
