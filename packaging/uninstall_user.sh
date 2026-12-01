#!/usr/bin/env bash
# User-level uninstallation script for Klipora.
# Does NOT delete user clipboard history in ~/.local/share/klipora/

set -e

BIN_DIR="$HOME/.local/bin"
APP_DIR="$HOME/.local/share/klipora-app"
DESKTOP_DIR="$HOME/.local/share/applications"
ICONS_DIR="$HOME/.local/share/icons"

echo "=== Uninstalling Klipora from $HOME/.local ==="

# 0. Terminate running background processes belonging specifically to this installation
CURRENT_UID="$(id -u)"
ESCAPED_APP="$(printf '%s' "$APP_DIR/app.py" | sed -e 's/[][\\.^$*+?(){}|]/\\&/g')"
pkill -u "$CURRENT_UID" -f "(^|[ /])python[0-9.]*([[:space:]]+-[a-zA-Z0-9]+)*[[:space:]]+$ESCAPED_APP([[:space:]]|$)" 2>/dev/null || true
ESCAPED_BIN="$(printf '%s' "$BIN_DIR/klipora" | sed -e 's/[][\\.^$*+?(){}|]/\\&/g')"
pkill -u "$CURRENT_UID" -f "(^|[ /])(bash[[:space:]]+|sh[[:space:]]+)?$ESCAPED_BIN([[:space:]]|$)" 2>/dev/null || true

# 1. Remove binary (current and legacy names: clipnova, clipshelf, ubuntu-clipboard).
rm -f "$BIN_DIR/klipora" "$BIN_DIR/clipnova" "$BIN_DIR/clipshelf" "$BIN_DIR/ubuntu-clipboard"

# 2. Remove application files (current and legacy app dirs from previous product names).
rm -rf "$APP_DIR" "$HOME/.local/share/clipnova-app" "$HOME/.local/share/clipshelf-app" "$HOME/.local/share/ubuntu-clipboard-app"

# 3. Remove desktop entries (current and legacy names from previous product names).
rm -f "$DESKTOP_DIR/com.kashyap.Klipora.desktop" "$DESKTOP_DIR/com.kashyap.ClipNova.desktop" "$DESKTOP_DIR/com.kashyap.ClipShelf.desktop" "$DESKTOP_DIR/com.kashyap.UbuntuClipboard.desktop"

# 4. Remove autostart entry, systemd user service, and D-Bus activation service
rm -f "$HOME/.config/autostart/com.kashyap.Klipora.desktop"
REAL_HOME="$(getent passwd "$CURRENT_UID" 2>/dev/null | cut -d: -f6 || echo "")"
if [ -n "$REAL_HOME" ] && [ "$HOME" = "$REAL_HOME" ] && [ -n "${XDG_RUNTIME_DIR:-}" ] && [ -n "${DBUS_SESSION_BUS_ADDRESS:-}" ]; then
    if command -v systemctl >/dev/null 2>&1; then
        systemctl --user disable --now klipora.service 2>/dev/null || true
    fi
fi
rm -f "$HOME/.config/systemd/user/klipora.service"
rm -f "$HOME/.local/share/dbus-1/services/com.kashyap.Klipora.Picker.service"

# 5. Remove icons (current and legacy icon IDs from previous product names).
find "$ICONS_DIR" -name "com.kashyap.Klipora.*" -delete 2>/dev/null || true
find "$ICONS_DIR" -name "com.kashyap.ClipNova.*" -delete 2>/dev/null || true
find "$ICONS_DIR" -name "com.kashyap.ClipShelf.*" -delete 2>/dev/null || true
find "$ICONS_DIR" -name "com.kashyap.UbuntuClipboard.*" -delete 2>/dev/null || true

# 6. Disable and remove GNOME Shell extension
EXT_DIR="$HOME/.local/share/gnome-shell/extensions/klipora@kashyap.com"
if [ -d "$EXT_DIR" ]; then
    if which gnome-extensions >/dev/null 2>&1; then
        gnome-extensions disable klipora@kashyap.com 2>/dev/null || true
    fi
    rm -rf "$EXT_DIR"
fi

# 7. Update caches
if which update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$DESKTOP_DIR" || true
fi
if which gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -q -t -f "$ICONS_DIR/hicolor" || true
fi

echo "=== Klipora uninstalled cleanly ==="
echo "Note: Your saved clipboard history database at ~/.local/share/klipora/ was preserved."
