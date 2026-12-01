import pathlib

import app as app_module


def test_snap_foreground_mode_flag():
    """ClipboardApp stores background_mode cleanly."""
    app = app_module.ClipboardApp(background_mode=False)
    assert app._background_mode is False

    bg_app = app_module.ClipboardApp(background_mode=True)
    assert bg_app._background_mode is True


def test_deb_build_includes_prerm(tmp_path, monkeypatch):
    """build_deb.py generates an executable DEBIAN/prerm script for clean upgrades."""
    import importlib.util

    monkeypatch.setenv("KLIPORA_DIST_DIR", str(tmp_path))
    spec = importlib.util.spec_from_file_location(
        "klipora_build_deb",
        pathlib.Path(__file__).resolve().parent.parent / "packaging" / "build_deb.py",
    )
    build_deb = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(build_deb)

    deb_path = build_deb.build_deb()
    assert deb_path.is_file()
    prerm = pathlib.Path(build_deb.BUILD_DIR) / "DEBIAN" / "prerm"
    assert prerm.is_file()
    assert "pkill -TERM -x klipora" in prerm.read_text(encoding="utf-8")

    systemd_unit = pathlib.Path(build_deb.BUILD_DIR) / "usr" / "lib" / "systemd" / "user" / "klipora.service"
    assert systemd_unit.is_file()
    assert "ExecStart=/usr/bin/klipora --background" in systemd_unit.read_text(encoding="utf-8")

    dbus_svc = pathlib.Path(build_deb.BUILD_DIR) / "usr" / "share" / "dbus-1" / "services" / "com.kashyap.Klipora.Picker.service"
    assert dbus_svc.is_file()
    assert "Exec=/usr/bin/klipora --background" in dbus_svc.read_text(encoding="utf-8")


def test_ensure_autostart_installs_autostart_systemd_and_dbus(tmp_path, monkeypatch):
    """ensure_autostart creates XDG autostart, systemd user unit, and D-Bus activation service."""
    from clipboard import autostart

    fake_home = tmp_path / "home"
    fake_home.mkdir()
    config_home = fake_home / ".config"
    data_home = fake_home / ".local" / "share"

    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(config_home))
    monkeypatch.setenv("XDG_DATA_HOME", str(data_home))
    monkeypatch.setenv("XDG_CONFIG_DIRS", str(tmp_path / "no_xdg"))
    monkeypatch.delenv("KLIPORA_NO_AUTOSTART", raising=False)
    monkeypatch.delenv("SNAP", raising=False)
    monkeypatch.setattr(autostart, "_system_systemd_unit_exists", lambda: False)
    monkeypatch.setattr(autostart, "_system_dbus_service_exists", lambda: False)
    monkeypatch.setattr(autostart.pathlib.Path, "home", classmethod(lambda cls: fake_home))

    autostart.ensure_autostart()

    desktop = config_home / "autostart" / autostart.AUTOSTART_FILE_NAME
    unit = config_home / "systemd" / "user" / autostart.SYSTEMD_SERVICE_NAME
    dbus = data_home / "dbus-1" / "services" / autostart.DBUS_SERVICE_NAME

    assert desktop.is_file()
    assert "--background" in desktop.read_text(encoding="utf-8")
    assert unit.is_file()
    assert "Restart=on-failure" in unit.read_text(encoding="utf-8")
    assert dbus.is_file()
    assert "Name=com.kashyap.Klipora.Picker" in dbus.read_text(encoding="utf-8")


def test_snapcraft_declares_autostart():
    """snapcraft.yaml declares autostart so Snapd launches Klipora at login."""
    snap_yaml = pathlib.Path(__file__).resolve().parent.parent / "snap" / "snapcraft.yaml"
    content = snap_yaml.read_text(encoding="utf-8")
    assert "autostart: com.kashyap.Klipora.autostart.desktop" in content


def test_clipboard_monitor_resilient_poll_and_late_display(tmp_path, monkeypatch):
    """ClipboardMonitor keeps polling on exceptions and retries when GDK display is initially None."""
    from unittest.mock import MagicMock

    from clipboard.database import ClipboardDatabase
    from clipboard.monitor import ClipboardMonitor

    db = ClipboardDatabase(db_path=tmp_path / "mon.db")
    db.initialize()
    try:
        monitor = ClipboardMonitor(database=db)
        # Simulate GDK display unavailable at startup
        monkeypatch.setattr("clipboard.monitor.Gdk.Display.get_default", lambda: None)
        timeouts = []
        monkeypatch.setattr(
            "clipboard.monitor.GLib.timeout_add",
            lambda interval, fn: timeouts.append((interval, fn)) or len(timeouts),
        )
        monkeypatch.setattr("clipboard.monitor.GLib.source_remove", lambda _id: True)

        monitor.start()
        assert monitor._poll_timer_id is not None
        assert monitor._display_retry_id is not None

        # Simulate exception inside check_clipboard; _on_poll must catch and return True
        monkeypatch.setattr(monitor, "check_clipboard", MagicMock(side_effect=RuntimeError("boom")))
        assert monitor._on_poll() is True

        # Simulate 3 consecutive get_formats errors resetting _clipboard so it can re-attach
        fake_cb = MagicMock()
        fake_cb.get_formats.side_effect = RuntimeError("wayland glitch")
        monitor._clipboard = fake_cb
        monitor._changed_handler_id = 42
        monkeypatch.setattr(monitor, "check_clipboard", ClipboardMonitor.check_clipboard.__get__(monitor))
        for _ in range(3):
            monitor.check_clipboard()
        assert monitor._clipboard is None
        assert monitor._changed_handler_id is None

        monitor.stop()
    finally:
        db.close()
