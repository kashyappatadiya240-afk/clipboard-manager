import pathlib

import app as app_module
from clipboard.autostart import ensure_autostart


def test_ensure_autostart_skipped_in_snap(monkeypatch, tmp_path):
    """Inside Snap, snapd daemon-scope: user manages autostart; no .desktop file is written."""
    monkeypatch.setenv("SNAP", "/snap/klipora/current")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.delenv("KLIPORA_NO_AUTOSTART", raising=False)

    ensure_autostart()

    autostart_entry = tmp_path / "autostart" / "com.kashyap.Klipora.desktop"
    assert not autostart_entry.exists()


def test_snap_foreground_mode_does_not_hold():
    """In Snap foreground mode, ClipboardApp must not hold so closing exits cleanly."""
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
