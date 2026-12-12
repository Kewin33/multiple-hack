#!/usr/bin/env bash
# Start the Workflow Copilot natively on Linux X11: backend plus Electron desktop shell
# (dot, tray icon, Spotlight, console). Closing the shell via the tray "Quit" or Ctrl+C
# stops the backend too. Logs: out/backend.log, out/electron.log
set -euo pipefail
cd "$(dirname "$0")/.."

[ "${XDG_SESSION_TYPE:-x11}" = "x11" ] && [ -n "${DISPLAY:-}" ] || { echo "Needs an X11 session with DISPLAY set." >&2; exit 1; }
for tool in uv xdotool import tesseract; do
  command -v "$tool" >/dev/null || { echo "Missing $tool, see README (Workflow Copilot nativ unter Linux)." >&2; exit 1; }
done
ELECTRON=web/node_modules/electron/dist/electron
if [ ! -x "$ELECTRON" ] || [ ! -f web/dist/index.html ]; then
  command -v npm >/dev/null || { echo "web/node_modules or web/dist missing and npm not installed (Node.js >= 20)." >&2; exit 1; }
  (cd web && npm install && npm run build)
fi

mkdir -p out
rm -f out/STOP
uv sync --frozen -q
[ -f "$HOME/.cache/marble/minilm/model.onnx" ] || uv run --frozen python -m copilot.semantic

COPILOT_DESKTOP=native uv run --frozen python -u -m copilot --background --no-open >out/backend.log 2>&1 &
backend=$!
stop() {
  touch out/STOP
  wait "$backend" 2>/dev/null || true
}
trap stop EXIT INT TERM

auth=""
for _ in $(seq 60); do
  auth=$(grep -o 'http://127.0.0.1:[0-9]*/api/v1/auth?code=[A-Za-z0-9_-]*' out/backend.log | tail -1 || true)
  [ -n "$auth" ] && break
  kill -0 "$backend" 2>/dev/null || { cat out/backend.log >&2; exit 1; }
  sleep 0.5
done
[ -n "$auth" ] || { echo "Backend did not start, see out/backend.log" >&2; exit 1; }

grep -v 'auth?code=' out/backend.log || true
echo "Dashboard: ${auth%%/api/*}/ (logged in via the Marble console)"
echo "Stop: quit Marble from the tray icon or press Ctrl+C."
MARBLE_AUTH_URL="$auth" "$ELECTRON" web/desktop.cjs >out/electron.log 2>&1
