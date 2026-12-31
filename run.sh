#!/usr/bin/env bash
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$DIR"

# Cek apakah server port 8000 sudah berjalan
if ! ss -tln 2>/dev/null | grep -q ":8000 "; then
  nohup python3 "$DIR/server.py" > "$DIR/server.log" 2>&1 &
  sleep 1
fi

# Buka langsung di browser (Chrome jika ada, fallback ke xdg-open)
if command -v google-chrome-stable >/dev/null 2>&1; then
  google-chrome-stable --app=http://localhost:8000 >/dev/null 2>&1 &
elif command -v chromium >/dev/null 2>&1; then
  chromium --app=http://localhost:8000 >/dev/null 2>&1 &
else
  xdg-open http://localhost:8000 >/dev/null 2>&1 &
fi
