#!/usr/bin/env python3
import ctypes
import logging
import os
import pathlib
import signal
import socket
import sys

# Ensure application-specific vendor directory is prioritized before system packages
_vendor_dir = pathlib.Path(__file__).resolve().parent / "vendor"
if _vendor_dir.is_dir():
    sys.path.insert(0, str(_vendor_dir))

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gio, GLib

try:
    gi.require_version("GLibUnix", "2.0")
    from gi.repository import GLibUnix
except (ImportError, ValueError):
    GLibUnix = None

from clipboard.autostart import ensure_autostart
from clipboard.database import ClipboardDatabase, DatabaseLockError
from clipboard.models import ClipboardItem
from clipboard.monitor import ClipboardMonitor
from clipboard.picker_service import PickerDBusService
from clipboard.screenshot_monitor import ScreenshotMonitor
from clipboard.shortcut import register_global_shortcut
from ui.window import ClipboardWindow

logging.basicConfig(
    level=os.environ.get("KLIPORA_LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("klipora")


def set_process_title(title: str = "klipora") -> None:
    """Sets the process title and system process name so ps aux and pgrep can identify it."""
    try:
        import setproctitle

        setproctitle.setproctitle(title)
    except Exception as e:
        logger.debug("setproctitle failed: %s", e)

    try:
        libc = ctypes.CDLL(None)
        # PR_SET_NAME = 15
        libc.prctl(15, title.encode("utf-8"), 0, 0, 0)
    except Exception as e:
        logger.debug("prctl PR_SET_NAME failed: %s", e)


def _is_snap() -> bool:
    """Returns True when running inside a Snap sandbox."""
    return bool(os.environ.get("SNAP"))


def _get_ipc_socket_path() -> pathlib.Path:
    """Returns the Unix domain socket path for single-instance Snap IPC."""
    runtime_dir = os.environ.get("XDG_RUNTIME_DIR") or os.environ.get("SNAP_USER_DATA")
    base = pathlib.Path(runtime_dir) if runtime_dir else pathlib.Path.home() / ".local" / "share" / "klipora"
    base.mkdir(parents=True, exist_ok=True)
    return base / "klipora-ipc.sock"


def _try_activate_existing_instance(show_window: bool) -> bool:
    """Pings an existing Snap instance over Unix socket; returns True if active."""
    sock_path = _get_ipc_socket_path()
    if not sock_path.exists():
        return False
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
            client.settimeout(1.0)
            client.connect(str(sock_path))
            client.sendall(b"SHOW\n" if show_window else b"PING\n")
        return True
    except OSError:
        return False


class ClipboardApp(Adw.Application):
    def __init__(self, background_mode: bool = False):
        flags = Gio.ApplicationFlags.HANDLES_COMMAND_LINE | (
            Gio.ApplicationFlags.NON_UNIQUE
            if _is_snap()
            else Gio.ApplicationFlags.DEFAULT_FLAGS
        )
        super().__init__(
            application_id="com.kashyap.Klipora",
            flags=flags,
        )
        self._background_mode = background_mode
        self.window = None
        self.database = ClipboardDatabase()
        self.monitor = None
        self.screenshot_monitor = None
        self.picker_service = None
        self._ipc_socket: socket.socket | None = None
        self._ipc_watch_id: int = 0
        self._is_held = False
        self._startup_failed = False

    def do_startup(self):
        Adw.Application.do_startup(self)
        logger.info("Application starting up...")
        try:
            self.database.initialize()
        except DatabaseLockError as e:
            logger.error("Could not acquire database lock: %s", e)
            print(f"Error: {e}", file=sys.stderr)
            self._startup_failed = True
            self.quit()
            return

        ensure_autostart()
        self.monitor = ClipboardMonitor(
            database=self.database,
            on_new_item=self._on_new_clipboard_item,
        )
        self.monitor.start()

        self.screenshot_monitor = ScreenshotMonitor(
            database=self.database,
            on_new_item=self._on_new_clipboard_item,
            clipboard_monitor=self.monitor,
        )
        self.screenshot_monitor.start()

        # Start D-Bus Picker service for GNOME Shell Extension integration
        self.picker_service = PickerDBusService(
            database=self.database,
            monitor=self.monitor,
        )
        self.picker_service.start()

        # Hold application so it persists in the background when the launcher window hides.
        # Inside Snap, only the background daemon holds; a foreground fallback exits on close
        # so it never blocks Ubuntu App Center / snapd updates.
        if not _is_snap() or self._background_mode:
            self.hold()
            self._is_held = True

        # Register GNOME global keyboard shortcut (Super + V)
        register_global_shortcut()

        # Application GIO actions
        show_action = Gio.SimpleAction.new("show-history", None)
        show_action.connect("activate", lambda a, p: self.show_clipboard_history())
        self.add_action(show_action)

        quit_action = Gio.SimpleAction.new("quit", None)
        quit_action.connect("activate", lambda a, p: self.quit())
        self.add_action(quit_action)

        # Handle SIGINT and SIGTERM gracefully
        if GLibUnix and hasattr(GLibUnix, "signal_add"):
            GLibUnix.signal_add(GLib.PRIORITY_DEFAULT, signal.SIGINT, self._on_signal)
            GLibUnix.signal_add(GLib.PRIORITY_DEFAULT, signal.SIGTERM, self._on_signal)
        else:
            GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGINT, self._on_signal)
            GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGTERM, self._on_signal)

        if _is_snap() and self._background_mode:
            self._start_ipc_server()

    def _start_ipc_server(self) -> None:
        """Starts a local Unix socket listener for single-instance activation inside Snap."""
        sock_path = _get_ipc_socket_path()
        try:
            if sock_path.exists():
                sock_path.unlink()
            srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            srv.bind(str(sock_path))
            srv.setblocking(False)
            srv.listen(5)
            self._ipc_socket = srv
            self._ipc_watch_id = GLib.io_add_watch(
                srv.fileno(),
                GLib.IO_IN,
                self._on_ipc_accept,
            )
        except Exception as e:
            logger.warning("Could not start Snap IPC socket: %s", e)

    def _on_ipc_accept(self, _fd: int, _condition: GLib.IOCondition) -> bool:
        if not self._ipc_socket:
            return False
        try:
            conn, _ = self._ipc_socket.accept()
            with conn:
                data = conn.recv(64)
            if b"SHOW" in data:
                GLib.idle_add(self.show_clipboard_history)
        except Exception as e:
            logger.debug("Snap IPC accept error: %s", e)
        return True

    def do_activate(self):
        if self._startup_failed:
            return
        logger.info("Application activated, presenting clipboard history window...")
        self.show_clipboard_history()

    def do_command_line(self, command_line: Gio.ApplicationCommandLine) -> int:
        """Handles command line; --background starts the monitor without showing the window."""
        if self._startup_failed:
            return 1
        args = command_line.get_arguments()
        if not any(arg in ("--background", "-b") for arg in args[1:]):
            self.activate()
        return 0

    def show_clipboard_history(self):
        """Ensures the launcher window exists and brings it to foreground with keyboard focus."""
        if not self.window:
            logger.info("Creating new ClipboardWindow...")
            self.window = ClipboardWindow(
                application=self,
                database=self.database,
                monitor=self.monitor,
                quit_on_close=(_is_snap() and not self._background_mode),
            )
        self.window.present_history()

    def _on_new_clipboard_item(self, item: ClipboardItem):
        if self.window:
            self.window.add_clipboard_item(item)

    def _on_signal(self):
        logger.info("Termination signal received, shutting down...")
        self.quit()
        return GLib.SOURCE_REMOVE

    def do_shutdown(self):
        logger.info("Application shutting down...")
        if self._ipc_watch_id:
            GLib.source_remove(self._ipc_watch_id)
            self._ipc_watch_id = 0
        if self._ipc_socket:
            try:
                self._ipc_socket.close()
            except Exception:
                pass
            self._ipc_socket = None
            try:
                _get_ipc_socket_path().unlink(missing_ok=True)
            except Exception:
                pass
        if self._is_held:
            self.release()
            self._is_held = False
        if self.picker_service:
            self.picker_service.stop()
            self.picker_service = None
        if self.screenshot_monitor:
            self.screenshot_monitor.stop()
            self.screenshot_monitor = None
        if self.monitor:
            self.monitor.stop()
            self.monitor = None
        self.database.close()
        Adw.Application.do_shutdown(self)


def main():
    set_process_title("klipora")
    GLib.set_application_name("Klipora")
    GLib.set_prgname("com.kashyap.Klipora")
    background_mode = any(arg in ("--background", "-b") for arg in sys.argv[1:])
    if _is_snap():
        if _try_activate_existing_instance(not background_mode):
            print("Klipora is already running. Showing existing window.")
            return 0
    app = ClipboardApp(background_mode=background_mode)
    app.register(None)
    if app.get_is_remote():
        print("Klipora is already running. Showing existing window.")
    else:
        print("Klipora started. Press Super+V to open clipboard history.")
    status = app.run(sys.argv)
    if app._startup_failed:
        return 1
    return status


if __name__ == "__main__":
    sys.exit(main())
