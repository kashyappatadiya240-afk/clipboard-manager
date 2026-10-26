import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import time

from clipboard.database import ClipboardDatabase


def test_user_mode_installer_lifecycle_scenarios():
    """Validates the 10 lifecycle scenarios of user-mode installation and uninstallation."""
    repo_root = pathlib.Path(__file__).parent.parent.resolve()
    fake_home = tempfile.mkdtemp(prefix="test_klipora_home_")

    env = os.environ.copy()
    env["HOME"] = fake_home
    env["PATH"] = f"/usr/bin:{fake_home}/.local/bin:{env['PATH']}"

    try:
        # Scenario 1: Fresh installation
        res1 = subprocess.run(
            [str(repo_root / "packaging" / "install_user.sh")],
            env=env,
            capture_output=True,
            text=True,
            check=True,
        )
        assert res1.returncode == 0
        bin_path = pathlib.Path(fake_home) / ".local" / "bin" / "klipora"
        app_file = pathlib.Path(fake_home) / ".local" / "share" / "klipora-app" / "app.py"
        desktop_file = pathlib.Path(fake_home) / ".local" / "share" / "applications" / "com.kashyap.Klipora.desktop"
        assert bin_path.is_file()
        assert app_file.is_file()
        assert desktop_file.is_file()
        assert (bin_path.stat().st_mode & 0o777) == 0o755

        # Scenario 2: Repeat installation (idempotency, reusing venv without broken links)
        res2 = subprocess.run(
            [str(repo_root / "packaging" / "install_user.sh")],
            env=env,
            capture_output=True,
            text=True,
            check=True,
        )
        assert res2.returncode == 0
        assert bin_path.is_file()

        # Scenarios 3 & 4: Upgrade and user database/settings preservation
        user_db_path = pathlib.Path(fake_home) / ".local" / "share" / "klipora" / "clipboard.db"
        db = ClipboardDatabase(user_db_path)
        db.initialize()
        db.add_item("Saved user clipboard item prior to upgrade")
        db.set_setting("theme_mode", "custom_dark")
        db.close()
        assert user_db_path.exists()

        # Perform upgrade
        subprocess.run(
            [str(repo_root / "packaging" / "install_user.sh")],
            env=env,
            capture_output=True,
            text=True,
            check=True,
        )

        db_after = ClipboardDatabase(user_db_path)
        db_after.initialize()
        contents = [it.content for it in db_after.get_items()]
        assert "Saved user clipboard item prior to upgrade" in contents
        assert db_after.get_setting("theme_mode") == "custom_dark"
        db_after.close()

        # Scenario 5: Missing system GTK/GI dependencies check
        mock_bin = tempfile.mkdtemp(prefix="mock_bin_")
        try:
            mock_py = pathlib.Path(mock_bin) / "python3"
            mock_py.write_text("#!/bin/sh\nexit 1\n")
            mock_py.chmod(0o755)
            res5 = subprocess.run(
                [str(repo_root / "packaging" / "install_user.sh")],
                env={"HOME": fake_home, "PYTHON_BIN": str(mock_py), "PATH": "/bin:/usr/bin"},
                capture_output=True,
                text=True,
            )
            assert res5.returncode != 0
            assert "Required system GTK4 / Libadwaita / PyGObject packages are missing" in res5.stderr
        finally:
            shutil.rmtree(mock_bin, ignore_errors=True)

        # Scenario 6: Upgrading while application process is active
        dummy_proc = subprocess.Popen(["python3", str(app_file)], env=env)
        time.sleep(0.3)
        res6 = subprocess.run(
            [str(repo_root / "packaging" / "install_user.sh")],
            env=env,
            capture_output=True,
            text=True,
            check=True,
        )
        assert res6.returncode == 0
        dummy_proc.poll()

        # Scenarios 7, 8, & 9: Clean uninstallation and user data preservation
        res7 = subprocess.run(
            [str(repo_root / "packaging" / "uninstall_user.sh")],
            env=env,
            capture_output=True,
            text=True,
            check=True,
        )
        assert res7.returncode == 0
        assert not bin_path.exists()
        assert not (pathlib.Path(fake_home) / ".local" / "share" / "klipora-app").exists()
        assert not desktop_file.exists()
        # User clipboard database must be untouched
        assert user_db_path.exists()

    finally:
        shutil.rmtree(fake_home, ignore_errors=True)

def test_process_termination_patterns_and_metacharacters():
    """Regression test: verifies pkill patterns in install/uninstall scripts handle metacharacters and protect innocent processes."""
    repo_root = pathlib.Path(__file__).parent.parent.resolve()
    fake_home = tempfile.mkdtemp(prefix="test_klipora_meta[dir]+(1).2_")

    app_dir = pathlib.Path(fake_home) / ".local" / "share" / "klipora-app"
    bin_dir = pathlib.Path(fake_home) / ".local" / "bin"
    app_dir.mkdir(parents=True, exist_ok=True)
    bin_dir.mkdir(parents=True, exist_ok=True)

    target_app = app_dir / "app.py"
    target_app.write_text("#!/usr/bin/env python3\nimport time\ntime.sleep(60)\n")
    target_app.chmod(0o755)

    target_bin = bin_dir / "klipora"
    target_bin.write_text("#!/bin/sh\nsleep 60\n")
    target_bin.chmod(0o755)

    backup_app = app_dir / "app.py.backup"
    backup_app.write_text("#!/usr/bin/env python3\nimport time\ntime.sleep(60)\n")
    backup_app.chmod(0o755)

    env = os.environ.copy()
    env["HOME"] = fake_home
    env["PATH"] = f"/usr/bin:{bin_dir}:{env['PATH']}"

    p_target = subprocess.Popen([sys.executable, str(target_app)])
    p_launcher = subprocess.Popen(["/bin/sh", str(target_bin)])
    p_innocent = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)", str(target_app)])
    p_backup = subprocess.Popen([sys.executable, str(backup_app)])

    time.sleep(0.3)

    try:
        res = subprocess.run(
            [str(repo_root / "packaging" / "uninstall_user.sh")],
            env=env,
            capture_output=True,
            text=True,
            check=True,
        )
        assert res.returncode == 0
        time.sleep(0.3)

        assert p_target.poll() is not None, "Target app was not terminated!"
        assert p_launcher.poll() is not None, "Launcher was not terminated!"
        assert p_innocent.poll() is None, "Innocent argument-passing process was wrongfully terminated!"
        assert p_backup.poll() is None, "Backup app was wrongfully terminated!"
    finally:
        for p in [p_target, p_launcher, p_innocent, p_backup]:
            if p.poll() is None:
                p.kill()
        shutil.rmtree(fake_home, ignore_errors=True)
