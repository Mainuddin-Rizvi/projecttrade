#!/usr/bin/env bash
###############################################################################
# go-live.sh — Start (or restart) the SMA Trading & Co stack and expose it
# publicly via a free Cloudflare quick tunnel.
#
# Safe to re-run any time — e.g. after the laptop sleeps/wakes and the
# previous public URL has died. It will:
#   1. Install cloudflared if missing (no sudo needed).
#   2. Start the Docker stack (postgres + backend + frontend) if not running.
#   3. Wait for the backend health check and the frontend to respond.
#   4. Kill any stale tunnel process and start a brand-new one.
#   5. Wait for the new public URL, verify it's actually reachable, print it,
#      and save it to LIVE_URL.txt.
#
# Usage:   ./scripts/go-live.sh
###############################################################################
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
CLOUDFLARED_BIN="${CLOUDFLARED_BIN:-$HOME/.local/bin/cloudflared}"
LOCAL_PORT="${LOCAL_PORT:-8080}"
LOG_FILE="/tmp/sma-cloudflared.log"
PID_FILE="/tmp/sma-cloudflared.pid"
URL_FILE="$PROJECT_DIR/LIVE_URL.txt"

log() { echo "==> $*"; }

# ---- 1. cloudflared binary ---------------------------------------------------
if [ ! -x "$CLOUDFLARED_BIN" ]; then
  log "Installing cloudflared (no sudo needed)..."
  mkdir -p "$(dirname "$CLOUDFLARED_BIN")"
  curl -fsSL -o "$CLOUDFLARED_BIN" \
    https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64
  chmod +x "$CLOUDFLARED_BIN"
fi

# ---- 2. App stack -------------------------------------------------------------
log "Starting Docker stack..."
cd "$PROJECT_DIR"
docker compose up -d

log "Waiting for backend health..."
status="starting"
for _ in $(seq 1 30); do
  status="$(docker inspect -f '{{.State.Health.Status}}' sma_backend 2>/dev/null || echo starting)"
  if [ "$status" = "healthy" ]; then
    break
  fi
  sleep 2
done
if [ "$status" != "healthy" ]; then
  echo "Backend never became healthy. Check: docker compose logs backend"
  exit 1
fi
log "Backend healthy."

log "Waiting for frontend on localhost:$LOCAL_PORT..."
code="000"
for _ in $(seq 1 15); do
  code="$(curl -s -o /dev/null -w '%{http_code}' "http://localhost:$LOCAL_PORT/" || echo 000)"
  if [ "$code" = "200" ]; then
    break
  fi
  sleep 2
done
if [ "$code" != "200" ]; then
  echo "Frontend not responding on :$LOCAL_PORT (HTTP $code)."
  exit 1
fi
log "Frontend OK."

# ---- 3. Reset any previous tunnel ---------------------------------------------
log "Stopping any previous tunnel..."
pkill -9 -f "cloudflared tunnel --url http://localhost:$LOCAL_PORT" 2>/dev/null || true
sleep 1
rm -f "$LOG_FILE"

# ---- 4. Start a fresh, fully-detached tunnel ----------------------------------
log "Starting a new Cloudflare quick tunnel..."
setsid "$CLOUDFLARED_BIN" tunnel --url "http://localhost:$LOCAL_PORT" \
  --no-autoupdate --protocol http2 </dev/null >"$LOG_FILE" 2>&1 &
TUNNEL_PID=$!
disown
echo "$TUNNEL_PID" > "$PID_FILE"

# ---- 5. Capture the public URL -------------------------------------------------
log "Waiting for the public URL to be issued..."
URL=""
for _ in $(seq 1 30); do
  URL="$(grep -oE 'https://[a-zA-Z0-9.-]+\.trycloudflare\.com' "$LOG_FILE" 2>/dev/null | head -n1 || true)"
  if [ -n "$URL" ]; then
    break
  fi
  sleep 1
done
if [ -z "$URL" ]; then
  echo "Tunnel URL did not appear within 30s. Check $LOG_FILE"
  exit 1
fi

log "Verifying public reachability (can take ~10-20s to propagate)..."
reachable=""
for _ in $(seq 1 15); do
  code="$(curl -s -o /dev/null -w '%{http_code}' "$URL/" || echo 000)"
  if [ "$code" = "200" ]; then
    reachable=1
    break
  fi
  sleep 2
done

echo "$URL" > "$URL_FILE"

echo ""
echo "================================================================"
if [ -n "$reachable" ]; then
  echo " SMA Trading & Co is LIVE:"
else
  echo " Tunnel started but not verified reachable yet (HTTP $code)."
  echo " It may still be propagating -- try the URL below in ~30s."
fi
echo ""
echo "   $URL"
echo ""
echo " URL saved to: $URL_FILE"
echo " Tunnel PID:   $TUNNEL_PID   (log: $LOG_FILE)"
echo "================================================================"
echo ""
echo "NOTE: this URL changes every time this script (re)starts the tunnel"
echo "(e.g. after sleep or a network drop). Re-run this script any time"
echo "the link stops working to get a fresh one."
