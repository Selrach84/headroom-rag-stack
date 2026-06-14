#!/usr/bin/env bash
# headroom-rag-stack installer — installs Headroom, starts a persistent proxy.
# macOS (launchd) + Linux (systemd user). Idempotent-ish; safe to re-run.
set -euo pipefail

PORT="${HEADROOM_PORT:-8788}"
PY="${PYTHON:-python3}"

echo "==> 1/3  Installing headroom-ai[proxy,code]  (Python: $($PY --version 2>&1))"
# Python 3.13+ has a PyO3 build trap; the forward-compat flag makes the source build work.
PYO3_USE_ABI3_FORWARD_COMPATIBILITY=1 "$PY" -m pip install --upgrade "headroom-ai[proxy,code]"

HR="$(command -v headroom || true)"
[ -z "$HR" ] && { echo "headroom not on PATH after install — check pip scripts dir"; exit 1; }
echo "    headroom: $HR ($("$HR" --version))"

OS="$(uname -s)"
echo "==> 2/3  Setting up persistent proxy on port $PORT  (OS: $OS)"

if [ "$OS" = "Darwin" ]; then
  PLIST="$HOME/Library/LaunchAgents/com.headroom.proxy.plist"
  mkdir -p "$HOME/Library/LaunchAgents" "$HOME/Library/Logs"
  sed -e "s|__HEADROOM__|$HR|g" -e "s|__PORT__|$PORT|g" -e "s|__HOME__|$HOME|g" \
      "$(dirname "$0")/proxy/com.headroom.proxy.plist.template" > "$PLIST"
  launchctl bootout "gui/$(id -u)/com.headroom.proxy" 2>/dev/null || true
  launchctl bootstrap "gui/$(id -u)" "$PLIST"
  launchctl enable   "gui/$(id -u)/com.headroom.proxy"
  launchctl kickstart -k "gui/$(id -u)/com.headroom.proxy"
elif [ "$OS" = "Linux" ]; then
  UNIT="$HOME/.config/systemd/user/headroom.service"
  mkdir -p "$HOME/.config/systemd/user"
  sed -e "s|__HEADROOM__|$HR|g" -e "s|__PORT__|$PORT|g" \
      "$(dirname "$0")/proxy/headroom.service.template" > "$UNIT"
  systemctl --user daemon-reload
  systemctl --user enable --now headroom.service
  loginctl enable-linger "$USER" 2>/dev/null || true
else
  echo "    Unknown OS — starting detached (no auto-restart):"
  nohup "$HR" proxy --port "$PORT" --code-aware --intercept-tool-results >/tmp/headroom.log 2>&1 &
fi

echo "==> 3/3  Health check"
for i in $(seq 1 20); do
  if curl -fsS "http://127.0.0.1:$PORT/health" >/dev/null 2>&1; then
    echo "    ✅ proxy healthy on http://127.0.0.1:$PORT"; break
  fi; sleep 1
  [ "$i" = 20 ] && { echo "    ⚠️ proxy not healthy yet — check logs"; }
done

cat <<EOF

Done. Now route an agent through the proxy:

  Claude Code / Codex:   headroom init --global --port $PORT claude
                         headroom init --global --port $PORT codex
  opencode:              add provider.anthropic.options.baseURL = "http://127.0.0.1:$PORT"
  any Anthropic CLI:     export ANTHROPIC_BASE_URL=http://127.0.0.1:$PORT
  OpenAI-compatible:     export OPENAI_BASE_URL=http://127.0.0.1:$PORT/v1

Then RESTART the agent. Prove savings/quality:  python3 scripts/ab_quality.py
EOF
