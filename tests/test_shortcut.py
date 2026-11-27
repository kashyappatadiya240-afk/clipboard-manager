from unittest.mock import patch

from clipboard import shortcut


def test_get_default_app_command_in_snap(monkeypatch):
    monkeypatch.setenv("SNAP", "/snap/klipora/current")
    assert shortcut.get_default_app_command() == "/snap/bin/klipora"


def test_bundled_schema_fallback_loads_gnome_keybinding_schemas():
    with patch.object(shortcut.Gio.SettingsSchemaSource, "get_default", return_value=None):
        src = shortcut._get_schema_source()
        assert src is not None
        assert src.lookup(shortcut.MEDIA_KEYS_SCHEMA, True) is not None
        assert src.lookup(shortcut.CUSTOM_KEYBINDING_SCHEMA, True) is not None
        assert src.lookup(shortcut.SHELL_KEYBINDINGS_SCHEMA, True) is not None
