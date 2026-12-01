"""Keeps Klipora running across logins by installing autostart, systemd user, and D-Bus entries.

A clipboard manager can only capture history while its process is alive, so
Klipora registers itself to start hidden at login and restart automatically
if it ever exits unexpectedly.
Set KLIPORA_NO_AUTOSTART=1 to opt out.
"""

import logging
import os
import pathlib
import shutil
import subprocess
import sys

logger = logging.getLogger(__name__)

AUTOSTART_FILE_NAME = "com.kashyap.Klipora.desktop"
SYSTEMD_SERVICE_NAME = "klipora.service"
DBUS_SERVICE_NAME = "com.kashyap.Klipora.Picker.service"

AUTOSTART_TEMPLATE = """[Desktop Entry]
Type=Application
Name=Klipora
Comment=Clipboard history manager (runs in the background)
Exec={exec_line} --background
Terminal=false
NoDisplay=true
X-GNOME-Autostart-enabled=true
"""

SYSTEMD_SERVICE_TEMPLATE = """[Unit]
Description=Klipora Clipboard History Background Service
PartOf=graphical-session.target
After=graphical-session.target

[Service]
Type=simple
ExecStart={exec_line} --background
Restart=on-failure
RestartSec=2

[Install]
WantedBy=graphical-session.target
"""

DBUS_SERVICE_TEMPLATE = """[D-BUS Service]
Name=com.kashyap.Klipora.Picker
Exec={exec_line} --background
"""


def _exec_line() -> str:
    """Picks the most stable launcher command for autostart and service entries."""
    launcher = pathlib.Path.home() / ".local" / "bin" / "klipora"
    if launcher.is_file():
        return str(launcher)

    app_py = pathlib.Path(__file__).resolve().parent.parent / "app.py"
    sys_launcher = pathlib.Path("/usr/bin/klipora")
    if sys_launcher.is_file() and str(app_py).startswith("/usr/share/klipora"):
        return str(sys_launcher)

    if app_py.is_file():
        return f'"{sys.executable}" "{app_py}"'

    return shutil.which("klipora") or "klipora"


def _system_autostart_exists() -> bool:
    """True when a system-wide autostart entry (e.g. from a deb) already exists."""
    config_dirs = os.environ.get("XDG_CONFIG_DIRS", "/etc/xdg")
    for base in config_dirs.split(":"):
        if (pathlib.Path(base) / "autostart" / AUTOSTART_FILE_NAME).is_file():
            return True
    return False


def _system_systemd_unit_exists() -> bool:
    """True when a system-wide systemd user unit (e.g. from a deb) already exists."""
    return (
        pathlib.Path("/usr/lib/systemd/user") / SYSTEMD_SERVICE_NAME
    ).is_file() or (
        pathlib.Path("/etc/systemd/user") / SYSTEMD_SERVICE_NAME
    ).is_file()


def _system_dbus_service_exists() -> bool:
    """True when a system-wide D-Bus activation service (e.g. from a deb) exists."""
    return (
        pathlib.Path("/usr/share/dbus-1/services") / DBUS_SERVICE_NAME
    ).is_file()


def _enable_systemd_user_service() -> None:
    """Reloads and enables the systemd user service when running inside a live user session."""
    if not shutil.which("systemctl"):
        return
    if not os.environ.get("XDG_RUNTIME_DIR") or not os.environ.get("DBUS_SESSION_BUS_ADDRESS"):
        return
    # Avoid touching the real user's systemd when HOME is overridden (e.g. in tests)
    if os.environ.get("HOME") and pathlib.Path(os.environ["HOME"]).resolve() != pathlib.Path(
        os.path.expanduser("~")
    ).resolve():
        return
    try:
        subprocess.run(
            ["systemctl", "--user", "daemon-reload"],
            check=False,
            capture_output=True,
            timeout=2,
        )
        subprocess.run(
            ["systemctl", "--user", "enable", SYSTEMD_SERVICE_NAME],
            check=False,
            capture_output=True,
            timeout=2,
        )
    except Exception as e:
        logger.debug("Could not enable systemd user service: %s", e)


def _write_if_changed(path: pathlib.Path, content: str) -> bool:
    """Writes content to path if missing or different; returns True if updated."""
    if path.is_file():
        try:
            if path.read_text(encoding="utf-8") == content:
                return False
        except OSError:
            pass
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    path.chmod(0o644)
    return True


def ensure_autostart() -> None:
    """Installs/updates login autostart, systemd user service, and D-Bus activation."""
    if os.environ.get("KLIPORA_NO_AUTOSTART") == "1":
        logger.debug("Autostart disabled via KLIPORA_NO_AUTOSTART")
        return

    # Inside Snap, XDG_CONFIG_HOME is sandboxed; Snap handles autostart via snapcraft.yaml.
    if os.environ.get("SNAP"):
        logger.debug("Running inside Snap; skipping user-level XDG/systemd autostart files")
        return

    exec_line = _exec_line()
    config_home = pathlib.Path(
        os.environ.get("XDG_CONFIG_HOME", pathlib.Path.home() / ".config")
    )
    data_home = pathlib.Path(
        os.environ.get("XDG_DATA_HOME", pathlib.Path.home() / ".local" / "share")
    )

    # 1. XDG desktop autostart entry (fallback for all desktop environments)
    if not _system_autostart_exists():
        entry = config_home / "autostart" / AUTOSTART_FILE_NAME
        try:
            if _write_if_changed(entry, AUTOSTART_TEMPLATE.format(exec_line=exec_line)):
                logger.info("Installed/updated autostart entry: %s", entry)
        except Exception as e:
            logger.warning("Could not install autostart entry: %s", e)

    # 2. Systemd user service (ensures automatic startup at login + restart on failure)
    if not _system_systemd_unit_exists():
        unit_file = config_home / "systemd" / "user" / SYSTEMD_SERVICE_NAME
        try:
            updated = _write_if_changed(
                unit_file, SYSTEMD_SERVICE_TEMPLATE.format(exec_line=exec_line)
            )
            if updated:
                logger.info("Installed/updated systemd user service: %s", unit_file)
            _enable_systemd_user_service()
        except Exception as e:
            logger.warning("Could not install systemd user service: %s", e)

    # 3. D-Bus service activation (auto-starts background daemon if Picker D-Bus is called)
    if not _system_dbus_service_exists():
        dbus_file = data_home / "dbus-1" / "services" / DBUS_SERVICE_NAME
        try:
            if _write_if_changed(
                dbus_file, DBUS_SERVICE_TEMPLATE.format(exec_line=exec_line)
            ):
                logger.info("Installed/updated D-Bus activation service: %s", dbus_file)
        except Exception as e:
            logger.warning("Could not install D-Bus activation service: %s", e)
