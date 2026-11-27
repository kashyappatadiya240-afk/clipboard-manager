"""GNOME / Wayland global keyboard shortcut manager for Klipora."""

import logging
import os
import pathlib
import sys

import gi

gi.require_version("Gio", "2.0")
from gi.repository import Gio

logger = logging.getLogger(__name__)

MEDIA_KEYS_SCHEMA = "org.gnome.settings-daemon.plugins.media-keys"
CUSTOM_KEYBINDING_SCHEMA = (
    "org.gnome.settings-daemon.plugins.media-keys.custom-keybinding"
)
CUSTOM_PATH = (
    "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/klipora/"
)
LEGACY_CUSTOM_PATHS = [
    "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/clipnova/",
    "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/clipshelf/",
    "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/ubuntu-clipboard/",
]
SHELL_KEYBINDINGS_SCHEMA = "org.gnome.shell.keybindings"
MESSAGE_TRAY_KEY = "toggle-message-tray"
TARGET_SHORTCUT = "<Super>v"
SHORTCUT_NAME = "Klipora History"


def get_default_app_command() -> str:
    """Returns the default executable command line to activate Klipora."""
    if os.environ.get("SNAP"):
        return "/snap/bin/klipora"
    project_root = pathlib.Path(__file__).resolve().parent.parent
    app_path = project_root / "app.py"
    python_bin = sys.executable
    return f"{python_bin} {app_path}"


def _get_schema_source() -> Gio.SettingsSchemaSource | None:
    """Returns a schema source with GNOME keybinding schemas, falling back to bundled schemas."""
    default_source = Gio.SettingsSchemaSource.get_default()
    if (
        default_source
        and default_source.lookup(MEDIA_KEYS_SCHEMA, True)
        and default_source.lookup(CUSTOM_KEYBINDING_SCHEMA, True)
        and default_source.lookup(SHELL_KEYBINDINGS_SCHEMA, True)
    ):
        return default_source

    bundled_dir = pathlib.Path(__file__).resolve().parent / "schemas"
    if (bundled_dir / "gschemas.compiled").is_file():
        try:
            return Gio.SettingsSchemaSource.new_from_directory(
                str(bundled_dir), default_source, False
            )
        except Exception as e:
            logger.warning("Failed to load bundled GSettings schemas: %s", e)

    return default_source


def _new_settings(
    source: Gio.SettingsSchemaSource, schema_id: str, path: str | None = None
) -> Gio.Settings | None:
    """Instantiates Gio.Settings from the given schema source."""
    schema = source.lookup(schema_id, True)
    if not schema:
        return None
    return Gio.Settings.new_full(schema, None, path)


def is_gnome_environment() -> bool:
    """Checks whether the current session is GNOME."""
    desktop = os.environ.get("XDG_CURRENT_DESKTOP", "").upper()
    session = os.environ.get("DESKTOP_SESSION", "").upper()
    return "GNOME" in desktop or "GNOME" in session or "UBUNTU" in desktop


def register_global_shortcut(
    command: str | None = None,
    shortcut: str = TARGET_SHORTCUT,
) -> bool:
    """Registers the Super+V global shortcut in GNOME media-keys."""
    try:
        source = _get_schema_source()
        if not source:
            logger.warning(
                "GSettings schema %s not available in this environment",
                MEDIA_KEYS_SCHEMA,
            )
            return False

        media_settings = _new_settings(source, MEDIA_KEYS_SCHEMA)
        binding_settings = _new_settings(
            source, CUSTOM_KEYBINDING_SCHEMA, CUSTOM_PATH
        )
        if not media_settings or not binding_settings:
            logger.warning(
                "GSettings schema %s not available in this environment",
                MEDIA_KEYS_SCHEMA,
            )
            return False

        if command is None:
            command = get_default_app_command()

        # 1. Configure the custom keybinding entry
        binding_settings.set_string("name", SHORTCUT_NAME)
        binding_settings.set_string("binding", shortcut)
        binding_settings.set_string("command", command)
        binding_settings.apply()

        # 2. Add to custom-keybindings list in media-keys if not present (and prune legacy paths)
        current_bindings: list[str] = list(
            media_settings.get_strv("custom-keybindings")
        )
        updated = False
        for legacy_path in LEGACY_CUSTOM_PATHS:
            if legacy_path in current_bindings:
                current_bindings.remove(legacy_path)
                updated = True
        if CUSTOM_PATH not in current_bindings:
            current_bindings.append(CUSTOM_PATH)
            updated = True
        if updated:
            media_settings.set_strv("custom-keybindings", current_bindings)
            media_settings.apply()

        # 3. Free up <Super>v in gnome-shell toggle-message-tray if bound there
        shell_settings = _new_settings(source, SHELL_KEYBINDINGS_SCHEMA)
        if shell_settings:
            tray_bindings = list(shell_settings.get_strv(MESSAGE_TRAY_KEY))
            has_conflict = any(
                b.lower() == shortcut.lower() for b in tray_bindings
            )
            if has_conflict:
                updated_tray = [
                    b for b in tray_bindings if b.lower() != shortcut.lower()
                ]
                shell_settings.set_strv(MESSAGE_TRAY_KEY, updated_tray)
                shell_settings.apply()
                logger.info(
                    "Reallocated %s from GNOME toggle-message-tray to Klipora",
                    shortcut,
                )

        logger.info(
            "Registered global shortcut '%s' -> '%s'", shortcut, command
        )
        return True
    except Exception as e:
        logger.error("Failed to register global shortcut: %s", e)
        return False


def unregister_global_shortcut() -> bool:
    """Removes the Klipora global shortcut from GNOME media-keys."""
    try:
        source = _get_schema_source()
        if not source:
            return False

        media_settings = _new_settings(source, MEDIA_KEYS_SCHEMA)
        binding_settings = _new_settings(
            source, CUSTOM_KEYBINDING_SCHEMA, CUSTOM_PATH
        )
        if not media_settings or not binding_settings:
            return False

        current_bindings = list(media_settings.get_strv("custom-keybindings"))
        changed = False
        for path_to_remove in [CUSTOM_PATH] + LEGACY_CUSTOM_PATHS:
            if path_to_remove in current_bindings:
                current_bindings.remove(path_to_remove)
                changed = True
        if changed:
            media_settings.set_strv("custom-keybindings", current_bindings)
            media_settings.apply()

        binding_settings.reset("name")
        binding_settings.reset("binding")
        binding_settings.reset("command")
        binding_settings.apply()

        logger.info("Unregistered global shortcut")
        return True
    except Exception as e:
        logger.error("Failed to unregister global shortcut: %s", e)
        return False


def is_shortcut_registered() -> bool:
    """Checks if the Klipora global shortcut is currently registered."""
    try:
        source = _get_schema_source()
        if not source:
            return False

        media_settings = _new_settings(source, MEDIA_KEYS_SCHEMA)
        binding_settings = _new_settings(
            source, CUSTOM_KEYBINDING_SCHEMA, CUSTOM_PATH
        )
        if not media_settings or not binding_settings:
            return False

        current_bindings = list(media_settings.get_strv("custom-keybindings"))
        if CUSTOM_PATH not in current_bindings:
            return False

        return (
            binding_settings.get_string("binding").lower()
            == TARGET_SHORTCUT.lower()
        )
    except Exception:
        return False
