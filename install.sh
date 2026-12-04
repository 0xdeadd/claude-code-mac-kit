#!/bin/zsh
# Install claude-code-mac-kit for the current user.
#
#   ./install.sh            mac-hands + the cr command + the automatic cr run
#   ./install.sh --no-auto  skip the automatic run (use `cr all` by hand)
#
# Idempotent. Re-run after moving this folder. Needs uv (https://docs.astral.sh/uv/).
set -euo pipefail

KIT="${0:A:h}"
AUTO=1
[[ "${1:-}" == "--no-auto" ]] && AUTO=0

HANDS_LABEL="com.claude-code-mac-kit.hands"
CR_LABEL="com.claude-code-mac-kit.cr-auto"
STABLE_DIR="$HOME/.local/share/mac-hands"
STABLE_BIN="$STABLE_DIR/mac-hands"      # a copy of uv; this name is what System Settings shows
AGENTS="$HOME/Library/LaunchAgents"
LOGS="$HOME/Library/Logs"
TOKEN_FILE="$HOME/.config/mac-hands/token"
PORT="${MAC_HANDS_PORT:-8472}"
BIN="$HOME/.local/bin"
DOMAIN="gui/$(id -u)"

command -v uv >/dev/null || { echo "uv is required: https://docs.astral.sh/uv/"; exit 1; }
mkdir -p "$STABLE_DIR" "$AGENTS" "$LOGS" "${TOKEN_FILE:h}" "$BIN"

# Private token. Anything that can read this file can drive the Mac.
if [[ ! -s "$TOKEN_FILE" ]]; then
  (umask 077; python3 -c "import secrets;print(secrets.token_hex(24))" > "$TOKEN_FILE")
fi
chmod 600 "$TOKEN_FILE"

# Stable binary. Copy only when missing: replacing the file is likely to mean
# granting the permissions again (the grants appear to follow the file).
if [[ ! -x "$STABLE_BIN" ]]; then
  cp "$(readlink -f "$(command -v uv)")" "$STABLE_BIN"
  chmod 755 "$STABLE_BIN"
  echo "copied uv -> $STABLE_BIN"
else
  echo "stable binary already present: $STABLE_BIN (left alone)"
fi

cat > "$AGENTS/$HANDS_LABEL.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$HANDS_LABEL</string>
  <key>ProgramArguments</key>
  <array>
    <string>$STABLE_BIN</string>
    <string>run</string>
    <string>--directory</string>
    <string>$KIT/mac-hands</string>
    <string>python</string>
    <string>server.py</string>
  </array>
  <key>EnvironmentVariables</key>
  <dict>
    <key>HOME</key><string>$HOME</string>
    <key>PATH</key><string>/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin</string>
    <key>MAC_HANDS_PORT</key><string>$PORT</string>
  </dict>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>ThrottleInterval</key><integer>5</integer>
  <key>StandardOutPath</key><string>$LOGS/mac-hands.log</string>
  <key>StandardErrorPath</key><string>$LOGS/mac-hands.log</string>
</dict>
</plist>
PLIST
launchctl bootout "$DOMAIN/$HANDS_LABEL" 2>/dev/null || true
launchctl bootstrap "$DOMAIN" "$AGENTS/$HANDS_LABEL.plist"
echo "service $HANDS_LABEL loaded (log: $LOGS/mac-hands.log)"

chmod 755 "$KIT/mac-hands/hands" "$KIT/cr/cr"
ln -sf "$KIT/mac-hands/hands" "$BIN/hands"
ln -sf "$KIT/cr/cr" "$BIN/cr"
echo "commands linked: $BIN/hands, $BIN/cr"

if (( AUTO )); then
  cat > "$AGENTS/$CR_LABEL.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$CR_LABEL</string>
  <key>ProgramArguments</key>
  <array>
    <string>$KIT/cr/cr</string>
    <string>all</string>
    <string>--settle</string>
    <string>20</string>
  </array>
  <key>EnvironmentVariables</key>
  <dict>
    <key>HOME</key><string>$HOME</string>
    <key>PATH</key><string>$BIN:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin</string>
    <key>CR_DETACHED</key><string>1</string>
  </dict>
  <key>StartInterval</key><integer>1800</integer>
  <key>RunAtLoad</key><true/>
  <key>StandardOutPath</key><string>$LOGS/cr.log</string>
  <key>StandardErrorPath</key><string>$LOGS/cr.log</string>
</dict>
</plist>
PLIST
  launchctl bootout "$DOMAIN/$CR_LABEL" 2>/dev/null || true
  launchctl bootstrap "$DOMAIN" "$AGENTS/$CR_LABEL.plist"
  echo "automatic run $CR_LABEL loaded: cr all --settle 20, every 30 minutes (log: $LOGS/cr.log)"
fi

cat <<NEXT

One step is left, and only you can do it:
  1. Run:  hands request
  2. In System Settings > Privacy & Security, switch on "mac-hands" under
     Accessibility and under Screen & System Audio Recording.
     Not in the list? Use +, press Cmd+Shift+G and paste: $STABLE_BIN
  3. Run:  launchctl kickstart -k $DOMAIN/$HANDS_LABEL
  4. Run:  hands check     (both should say true)
NEXT
