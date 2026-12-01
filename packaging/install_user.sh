#!/usr/bin/env bash
# User-level installation script for Klipora without requiring sudo/root.

set -e

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BIN_DIR="$HOME/.local/bin"
APP_DIR="$HOME/.local/share/klipora-app"
DESKTOP_DIR="$HOME/.local/share/applications"
ICONS_DIR="$HOME/.local/share/icons"

# Use system python3 to ensure access to system PyGObject / GTK4 / Libadwaita bindings
PYTHON_BIN="${PYTHON_BIN:-/usr/bin/python3}"
if [ ! -x "$PYTHON_BIN" ]; then
    PYTHON_BIN="$(command -v python3 || true)"
fi

if [ -z "$PYTHON_BIN" ]; then
    echo "ERROR: python3 is not installed." >&2
    exit 1
fi

# Check required system GTK4 / Libadwaita / PyGObject dependencies
if ! "$PYTHON_BIN" -c "import gi; gi.require_version('Gtk', '4.0'); gi.require_version('Adw', '1'); from gi.repository import Gtk, Adw" 2>/dev/null; then
    echo "ERROR: Required system GTK4 / Libadwaita / PyGObject packages are missing." >&2
    echo "Please install them via apt first:" >&2
    echo "    sudo apt-get install python3-gi gir1.2-gtk-4.0 gir1.2-adw-1" >&2
    exit 1
fi

echo "=== Installing Klipora to $HOME/.local ==="

mkdir -p "$BIN_DIR" "$APP_DIR" "$DESKTOP_DIR" "$ICONS_DIR"
chmod 700 "$APP_DIR" 2>/dev/null || true

# 0. Terminate any previous instance running specifically from this installation directory
CURRENT_UID="$(id -u)"
ESCAPED_APP="$(printf '%s' "$APP_DIR/app.py" | sed -e 's/[][\\.^$*+?(){}|]/\\&/g')"
pkill -u "$CURRENT_UID" -f "(^|[ /])python[0-9.]*([[:space:]]+-[a-zA-Z0-9]+)*[[:space:]]+$ESCAPED_APP([[:space:]]|$)" 2>/dev/null || true
ESCAPED_BIN="$(printf '%s' "$BIN_DIR/klipora" | sed -e 's/[][\\.^$*+?(){}|]/\\&/g')"
pkill -u "$CURRENT_UID" -f "(^|[ /])(bash[[:space:]]+|sh[[:space:]]+)?$ESCAPED_BIN([[:space:]]|$)" 2>/dev/null || true

# 1. Copy application files (preserve venv if it already exists)
for pkg in app.py clipboard ui config; do
    rm -rf "$APP_DIR/$pkg"
done
cp "$PROJECT_ROOT/app.py" "$APP_DIR/"
chmod 755 "$APP_DIR/app.py"

for pkg in clipboard ui config; do
    cp -r "$PROJECT_ROOT/$pkg" "$APP_DIR/"
    find "$APP_DIR/$pkg" -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
    find "$APP_DIR/$pkg" -name "*.pyc" -delete 2>/dev/null || true
done

# 2. Setup isolated user virtual environment for guaranteed ABI and dependency security
VENV_DIR="$APP_DIR/venv"
if [ ! -d "$VENV_DIR" ]; then
    "$PYTHON_BIN" -m venv --system-site-packages "$VENV_DIR"
fi

# Ensure pip is up to date and install isolated dependencies matching Python runtime
if "$PYTHON_BIN" -c 'import sys; sys.exit(0 if sys.version_info < (3, 11) else 1)'; then
    "$VENV_DIR/bin/pip" install --quiet "Pillow>=12.3.0,<13.0.0" "setproctitle>=1.3.0"
else
    "$VENV_DIR/bin/pip" install --quiet "Pillow>=13.0.0" "setproctitle>=1.3.0"
fi

# 3. Install executable launcher
cat << 'EOF' > "$BIN_DIR/klipora"
#!/bin/sh
exec "$HOME/.local/share/klipora-app/venv/bin/python3" "$HOME/.local/share/klipora-app/app.py" "$@"
EOF
chmod 755 "$BIN_DIR/klipora"

# Remove launchers from previous product names (ClipNova, ClipShelf, Ubuntu Clipboard).
rm -f "$BIN_DIR/clipnova" "$BIN_DIR/clipshelf" "$BIN_DIR/ubuntu-clipboard"
rm -f "$DESKTOP_DIR/com.kashyap.ClipNova.desktop" "$DESKTOP_DIR/com.kashyap.ClipShelf.desktop" "$DESKTOP_DIR/com.kashyap.UbuntuClipboard.desktop"

# 3. Install desktop launcher
sed "s|Exec=klipora|Exec=$BIN_DIR/klipora|" "$PROJECT_ROOT/resources/com.kashyap.Klipora.desktop" > "$DESKTOP_DIR/com.kashyap.Klipora.desktop"
chmod 644 "$DESKTOP_DIR/com.kashyap.Klipora.desktop"

# 4. Install icons
if [ -d "$PROJECT_ROOT/resources/icons" ]; then
    cp -r "$PROJECT_ROOT/resources/icons"/* "$ICONS_DIR/"
fi

# 5. Install autostart entry, systemd user service, and D-Bus activation so the monitor runs from login onward
AUTOSTART_DIR="$HOME/.config/autostart"
mkdir -p "$AUTOSTART_DIR"
sed "s|Exec=klipora|Exec=$BIN_DIR/klipora|" "$PROJECT_ROOT/resources/com.kashyap.Klipora.autostart.desktop" \
    > "$AUTOSTART_DIR/com.kashyap.Klipora.desktop"
chmod 644 "$AUTOSTART_DIR/com.kashyap.Klipora.desktop"

SYSTEMD_USER_DIR="$HOME/.config/systemd/user"
mkdir -p "$SYSTEMD_USER_DIR"
cat << EOF > "$SYSTEMD_USER_DIR/klipora.service"
[Unit]
Description=Klipora Clipboard History Background Service
PartOf=graphical-session.target
After=graphical-session.target

[Service]
Type=simple
ExecStart=$BIN_DIR/klipora --background
Restart=on-failure
RestartSec=2

[Install]
WantedBy=graphical-session.target
EOF
chmod 644 "$SYSTEMD_USER_DIR/klipora.service"

DBUS_SERVICE_DIR="$HOME/.local/share/dbus-1/services"
mkdir -p "$DBUS_SERVICE_DIR"
cat << EOF > "$DBUS_SERVICE_DIR/com.kashyap.Klipora.Picker.service"
[D-BUS Service]
Name=com.kashyap.Klipora.Picker
Exec=$BIN_DIR/klipora --background
EOF
chmod 644 "$DBUS_SERVICE_DIR/com.kashyap.Klipora.Picker.service"

REAL_HOME="$(getent passwd "$CURRENT_UID" 2>/dev/null | cut -d: -f6 || echo "")"
if [ -n "$REAL_HOME" ] && [ "$HOME" = "$REAL_HOME" ] && [ -n "${XDG_RUNTIME_DIR:-}" ] && [ -n "${DBUS_SESSION_BUS_ADDRESS:-}" ]; then
    if command -v systemctl >/dev/null 2>&1; then
        systemctl --user daemon-reload 2>/dev/null || true
        systemctl --user enable --now klipora.service 2>/dev/null || true
    fi
fi

# 6. Install GNOME Shell Extension
EXT_DIR="$HOME/.local/share/gnome-shell/extensions/klipora@kashyap.com"
if [ -d "$PROJECT_ROOT/gnome-shell-extension" ]; then
    mkdir -p "$EXT_DIR"
    cp -r "$PROJECT_ROOT/gnome-shell-extension"/* "$EXT_DIR/"
    if which glib-compile-schemas >/dev/null 2>&1 && [ -d "$EXT_DIR/schemas" ]; then
        glib-compile-schemas "$EXT_DIR/schemas" || true
    fi
    if [ -n "$REAL_HOME" ] && [ "$HOME" = "$REAL_HOME" ] && command -v gnome-extensions >/dev/null 2>&1; then
        gnome-extensions enable klipora@kashyap.com 2>/dev/null || true
    fi
fi

# 7. Update caches
if which update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$DESKTOP_DIR" || true
fi
if which gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -q -t -f "$ICONS_DIR/hicolor" || true
fi

echo "=== Klipora successfully installed to ~/.local ==="
echo "You can launch it with: ~/.local/bin/klipora"
