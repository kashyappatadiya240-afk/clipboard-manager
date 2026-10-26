#!/usr/bin/env python3
"""Build script for Klipora Debian (.deb) package."""

import os
import pathlib
import shutil
import subprocess
import sys

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
from clipboard.__version__ import __version__  # noqa: E402

DIST_DIR = pathlib.Path(os.environ.get("KLIPORA_DIST_DIR", PROJECT_ROOT / "dist"))
BUILD_DIR = PROJECT_ROOT / "build" / "deb_pkg"


def build_deb() -> pathlib.Path:
    print("=== Building Klipora Debian Package ===", flush=True)

    # 1. Clean previous build dirs
    if BUILD_DIR.exists():
        shutil.rmtree(BUILD_DIR)
    DIST_DIR.mkdir(parents=True, exist_ok=True)

    # 2. Setup standard debian layout
    debian_dir = BUILD_DIR / "DEBIAN"
    usr_bin = BUILD_DIR / "usr" / "bin"
    usr_share_app = BUILD_DIR / "usr" / "share" / "klipora"
    usr_share_desktop = BUILD_DIR / "usr" / "share" / "applications"
    etc_xdg_autostart = BUILD_DIR / "etc" / "xdg" / "autostart"
    usr_share_icons = BUILD_DIR / "usr" / "share" / "icons"
    usr_share_metainfo = BUILD_DIR / "usr" / "share" / "metainfo"

    for d in [
        debian_dir,
        usr_bin,
        usr_share_app,
        usr_share_desktop,
        usr_share_icons,
        usr_share_metainfo,
        etc_xdg_autostart,
    ]:
        d.mkdir(parents=True, exist_ok=True)

    # Detect native architecture and target Ubuntu distribution
    dpkg_arch = (
        subprocess.check_output(["dpkg", "--print-architecture"], text=True).strip()
        if shutil.which("dpkg")
        else "amd64"
    )
    py_major = sys.version_info.major
    py_minor = sys.version_info.minor

    target_env = os.environ.get("KLIPORA_TARGET_DIST")
    if not target_env:
        os_release = pathlib.Path("/etc/os-release")
        if os_release.exists():
            for line in os_release.read_text(encoding="utf-8").splitlines():
                if line.startswith("VERSION_ID="):
                    target_env = "ubuntu" + line.split("=")[1].strip('"\'')
                    break
    if not target_env:
        target_env = f"ubuntu{py_major}.{py_minor}"

    # 3. Create DEBIAN/control
    control_content = f"""Package: klipora
Version: {__version__}
Section: utils
Priority: optional
Architecture: {dpkg_arch}
Maintainer: Kashyap Patadiya <kashyappatadiya240-afk@users.noreply.github.com>
Depends: python3 (>= {py_major}.{py_minor}), python3 (<< {py_major}.{py_minor + 1}), python3-gi (>= 3.42.0), gir1.2-gtk-4.0, gir1.2-adw-1, python3-setproctitle
Recommends: libglib2.0-bin
Description: Local clipboard history manager for Ubuntu and GNOME
 Klipora is a native, local-only clipboard history manager
 built with GTK4, Libadwaita, and SQLite for GNOME on Wayland.
 .
 Features:
  - Text and image clipboard history tracking
  - Super+V global shortcut activation
  - Compact cards with 3-line previews and aspect-ratio thumbnails
  - Instant live full-content search
  - Pinning support (up to 10 items) and FIFO limit (20 unpinned items)
  - 100% private, offline SQLite storage
"""
    (debian_dir / "control").write_text(control_content, encoding="utf-8")

    # 4. Create DEBIAN/postinst and DEBIAN/postrm
    postinst_content = """#!/bin/sh
set -e

if [ "$1" = "configure" ]; then
    if which update-desktop-database >/dev/null 2>&1; then
        update-desktop-database -q /usr/share/applications || true
    fi
    if which gtk-update-icon-cache >/dev/null 2>&1; then
        gtk-update-icon-cache -q -t -f /usr/share/icons/hicolor || true
    fi
fi

exit 0
"""
    postrm_content = """#!/bin/sh
set -e

if [ "$1" = "remove" ] || [ "$1" = "purge" ]; then
    if which update-desktop-database >/dev/null 2>&1; then
        update-desktop-database -q /usr/share/applications || true
    fi
    if which gtk-update-icon-cache >/dev/null 2>&1; then
        gtk-update-icon-cache -q -t -f /usr/share/icons/hicolor || true
    fi
fi

exit 0
"""
    postinst_file = debian_dir / "postinst"
    postinst_file.write_text(postinst_content, encoding="utf-8")
    postinst_file.chmod(0o755)

    postrm_file = debian_dir / "postrm"
    postrm_file.write_text(postrm_content, encoding="utf-8")
    postrm_file.chmod(0o755)

    # 5. Launcher binary in /usr/bin/klipora
    launcher_file = usr_bin / "klipora"
    launcher_content = """#!/bin/sh
export PYTHONPATH="/usr/share/klipora/vendor${PYTHONPATH:+:$PYTHONPATH}"
exec /usr/bin/python3 /usr/share/klipora/app.py "$@"
"""
    launcher_file.write_text(launcher_content, encoding="utf-8")
    launcher_file.chmod(0o755)

    # 6. Copy application code (excluding dev/cache artifacts)
    shutil.copy2(PROJECT_ROOT / "app.py", usr_share_app / "app.py")
    (usr_share_app / "app.py").chmod(0o755)

    for pkg in ["clipboard", "ui", "config"]:
        src_pkg = PROJECT_ROOT / pkg
        dest_pkg = usr_share_app / pkg
        shutil.copytree(
            src_pkg,
            dest_pkg,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo"),
        )

    # Vendor Pillow >= 13.0.0 to prevent loading unpatched system python3-pil
    vendor_dir = usr_share_app / "vendor"
    vendor_dir.mkdir(parents=True, exist_ok=True)
    venv_site = PROJECT_ROOT / ".venv" / "lib" / f"python{py_major}.{py_minor}" / "site-packages"
    if not (venv_site / "PIL").is_dir():
        venv_site = pathlib.Path(sys.prefix) / "lib" / f"python{py_major}.{py_minor}" / "site-packages"
    if not (venv_site / "PIL").is_dir():
        import site
        for sp in site.getsitepackages():
            if (pathlib.Path(sp) / "PIL").is_dir():
                venv_site = pathlib.Path(sp)
                break

    if (venv_site / "PIL").is_dir():
        shutil.copytree(venv_site / "PIL", vendor_dir / "PIL", dirs_exist_ok=True)
        if (venv_site / "pillow.libs").is_dir():
            shutil.copytree(venv_site / "pillow.libs", vendor_dir / "pillow.libs", dirs_exist_ok=True)
        for dist_info in venv_site.glob("pillow-*.dist-info"):
            shutil.copytree(dist_info, vendor_dir / dist_info.name, dirs_exist_ok=True)

    # 7. Copy desktop file and AppStream metainfo
    desktop_src = PROJECT_ROOT / "resources" / "com.kashyap.Klipora.desktop"
    shutil.copy2(desktop_src, usr_share_desktop / "com.kashyap.Klipora.desktop")
    (usr_share_desktop / "com.kashyap.Klipora.desktop").chmod(0o644)

    # System-wide autostart so the clipboard monitor runs from login onward
    autostart_src = PROJECT_ROOT / "resources" / "com.kashyap.Klipora.autostart.desktop"
    autostart_dest = etc_xdg_autostart / "com.kashyap.Klipora.desktop"
    shutil.copy2(autostart_src, autostart_dest)
    autostart_dest.write_text(
        autostart_dest.read_text(encoding="utf-8").replace("Exec=klipora", "Exec=/usr/bin/klipora"),
        encoding="utf-8",
    )
    autostart_dest.chmod(0o644)

    metainfo_src = PROJECT_ROOT / "resources" / "com.kashyap.Klipora.metainfo.xml"
    shutil.copy2(metainfo_src, usr_share_metainfo / "com.kashyap.Klipora.metainfo.xml")
    (usr_share_metainfo / "com.kashyap.Klipora.metainfo.xml").chmod(0o644)

    # 8. Copy icons
    icons_src = PROJECT_ROOT / "resources" / "icons"
    if icons_src.exists():
        for icon_path in icons_src.rglob("*.*"):
            if icon_path.is_file():
                rel_path = icon_path.relative_to(icons_src)
                target_path = usr_share_icons / rel_path
                target_path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(icon_path, target_path)
                target_path.chmod(0o644)

    # 9. Install Debian copyright and third-party notices
    usr_share_doc = BUILD_DIR / "usr" / "share" / "doc" / "klipora"
    usr_share_doc.mkdir(parents=True, exist_ok=True)
    klipora_license = (PROJECT_ROOT / "LICENSE").read_text(encoding="utf-8") if (PROJECT_ROOT / "LICENSE").exists() else "MIT License"
    pillow_lic_path = None
    for p in venv_site.glob("pillow-*.dist-info/licenses/LICENSE"):
        pillow_lic_path = p
        break
    if not pillow_lic_path:
        for p in venv_site.glob("pillow-*.dist-info/LICENSE*"):
            pillow_lic_path = p
            break
    pillow_license = pillow_lic_path.read_text(encoding="utf-8") if pillow_lic_path and pillow_lic_path.exists() else ""
    copyright_doc = f"""Format: https://www.debian.org/doc/packaging-manuals/copyright-format/1.0/
Upstream-Name: klipora
Source: https://github.com/kashyappatadiya240/ubuntu-clipboard

Files: *
Copyright: 2026 Kashyap Patadiya <kashyappatadiya240@gmail.com>
License: MIT
{klipora_license}

Files: usr/share/klipora/vendor/*
Copyright: 2010-2026 by Jeffrey A. Clark (Alex) and contributors
           1995-2011 by Fredrik Lundh and contributors
License: HPND and others
{pillow_license}
"""
    (usr_share_doc / "copyright").write_text(copyright_doc, encoding="utf-8")
    (usr_share_doc / "copyright").chmod(0o644)

    # 10. Build .deb with dpkg-deb matching target and architecture
    deb_output_file = DIST_DIR / f"klipora_{__version__}_{target_env}_{dpkg_arch}.deb"
    if deb_output_file.exists():
        deb_output_file.unlink()

    dpkg_deb = shutil.which("dpkg-deb")
    if not dpkg_deb:
        print("Error: dpkg-deb executable not found in PATH", file=sys.stderr)
        sys.exit(1)

    print(f"Building {deb_output_file} using dpkg-deb...", flush=True)
    res = subprocess.run(
        [dpkg_deb, "--build", "--root-owner-group", str(BUILD_DIR), str(deb_output_file)],
        capture_output=True,
        text=True,
    )
    if res.returncode != 0:
        print(f"dpkg-deb failed: {res.stderr}", file=sys.stderr)
        sys.exit(1)

    print(f"Package created successfully: {deb_output_file}", flush=True)

    # Provide primary canonical package file for direct user download on this architecture
    if not os.environ.get("KLIPORA_TARGET_DIST") or os.environ.get("KLIPORA_TARGET_DIST") == "ubuntu26.04":
        canonical_deb = DIST_DIR / f"klipora_{__version__}_{dpkg_arch}.deb"
        shutil.copy2(deb_output_file, canonical_deb)
        print(f"Canonical download package created: {canonical_deb}", flush=True)

    return deb_output_file


if __name__ == "__main__":
    deb = build_deb()
    print("\nPackage contents:")
    dpkg_deb = shutil.which("dpkg-deb") or "dpkg-deb"
    subprocess.run([dpkg_deb, "-c", str(deb)], check=False)
