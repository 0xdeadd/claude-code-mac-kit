#!/bin/zsh
# Remove claude-code-mac-kit. Leaves this folder in place.
set -u
DOMAIN="gui/$(id -u)"
for L in com.claude-code-mac-kit.hands com.claude-code-mac-kit.cr-auto; do
  launchctl bootout "$DOMAIN/$L" 2>/dev/null
  rm -f "$HOME/Library/LaunchAgents/$L.plist"
done
rm -f "$HOME/.local/bin/hands" "$HOME/.local/bin/cr"
rm -rf "$HOME/.local/share/mac-hands" "$HOME/.config/mac-hands" "$HOME/.cache/mac-hands"
echo "Removed the services, commands, stable binary and token."
echo "Last step by hand: System Settings > Privacy & Security > Accessibility and"
echo "Screen & System Audio Recording, select mac-hands and click the minus button."
