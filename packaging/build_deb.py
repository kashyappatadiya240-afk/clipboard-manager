#!/usr/bin/env python3
"""Build script for Klipora Debian (.deb) package."""

import importlib.util
import os
import pathlib
import shutil
import subprocess
import sys

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent
_ver_spec = importlib.util.spec_from_file_location(
    "klipora_version", PROJECT_ROOT / "clipboard" / "__version__.py"
)
_ver_mod = importlib.util.module_from_spec(_ver_spec)
assert _ver_spec and _ver_spec.loader
_ver_spec.loader.exec_module(_ver_mod)
__version__ = _ver_mod.__version__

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

    # 4. Create DEBIAN/prerm, DEBIAN/postinst, and DEBIAN/postrm
    prerm_content = """#!/bin/sh
set -e

if [ "$1" = "upgrade" ] || [ "$1" = "remove" ] || [ "$1" = "deconfigure" ]; then
    if command -v pkill >/dev/null 2>&1; then
        pkill -TERM -x klipora || true
    fi
fi

exit 0
"""
    prerm_file = debian_dir / "prerm"
    prerm_file.write_text(prerm_content, encoding="utf-8")
    prerm_file.chmod(0o755)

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

    # System-wide autostart, systemd user service, and D-Bus activation so the monitor runs from login onward
    autostart_src = PROJECT_ROOT / "resources" / "com.kashyap.Klipora.autostart.desktop"
    autostart_dest = etc_xdg_autostart / "com.kashyap.Klipora.desktop"
    shutil.copy2(autostart_src, autostart_dest)
    autostart_dest.write_text(
        autostart_dest.read_text(encoding="utf-8").replace("Exec=klipora", "Exec=/usr/bin/klipora"),
        encoding="utf-8",
    )
    autostart_dest.chmod(0o644)

    usr_lib_systemd_user = BUILD_DIR / "usr" / "lib" / "systemd" / "user"
    usr_lib_systemd_user.mkdir(parents=True, exist_ok=True)
    systemd_unit = usr_lib_systemd_user / "klipora.service"
    systemd_unit.write_text(
        """[Unit]
Description=Klipora Clipboard History Background Service
PartOf=graphical-session.target
After=graphical-session.target

[Service]
Type=simple
ExecStart=/usr/bin/klipora --background
Restart=on-failure
RestartSec=2

[Install]
WantedBy=graphical-session.target
""",
        encoding="utf-8",
    )
    systemd_unit.chmod(0o644)

    usr_share_dbus = BUILD_DIR / "usr" / "share" / "dbus-1" / "services"
    usr_share_dbus.mkdir(parents=True, exist_ok=True)
    dbus_service = usr_share_dbus / "com.kashyap.Klipora.Picker.service"
    dbus_service.write_text(
        """[D-BUS Service]
Name=com.kashyap.Klipora.Picker
Exec=/usr/bin/klipora --background
""",
        encoding="utf-8",
    )
    dbus_service.chmod(0o644)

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
    pillow_license_full = pillow_lic_path.read_text(encoding="utf-8") if pillow_lic_path and pillow_lic_path.exists() else ""
    pillow_core_license = pillow_license_full.split("----\n\n")[0].strip() if pillow_license_full else "MIT-CMU License"

    def _dep5_indent(text: str) -> str:
        lines = []
        for line in text.strip().splitlines():
            if line.strip():
                lines.append(f" {line}")
            else:
                lines.append(" .")
        return "\n".join(lines)

    mit_text = _dep5_indent(klipora_license)
    mit_cmu_text = _dep5_indent(pillow_core_license)

    bsd_2_text = _dep5_indent("""Redistribution and use in source and binary forms, with or without
modification, are permitted provided that the following conditions are met:

1. Redistributions of source code must retain the above copyright notice,
   this list of conditions and the following disclaimer.
2. Redistributions in binary form must reproduce the above copyright notice,
   this list of conditions and the following disclaimer in the documentation
   and/or other materials provided with the distribution.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
DISCLAIMED.""")

    bsd_3_text = _dep5_indent("""Redistribution and use in source and binary forms, with or without
modification, are permitted provided that the following conditions are met:

1. Redistributions of source code must retain the above copyright notice,
   this list of conditions and the following disclaimer.
2. Redistributions in binary form must reproduce the above copyright notice,
   this list of conditions and the following disclaimer in the documentation
   and/or other materials provided with the distribution.
3. Neither the name of the copyright holder nor the names of its contributors
   may be used to endorse or promote products derived from this software
   without specific prior written permission.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
DISCLAIMED.""")

    ijg_text = _dep5_indent("""This software is based in part on the work of the Independent JPEG Group.
.
The authors make NO WARRANTY or representation, either express or implied,
with respect to this software, its quality, accuracy, merchantability, or
fitness for a particular purpose. This software is provided "AS IS", and you,
its user, assume the entire risk as to its quality and accuracy.

Permission is hereby granted to use, copy, modify, and distribute this
software (or portions thereof) for any purpose, without fee, subject to these
conditions:
(1) If any part of the source code for this software is distributed, then this
README file must be included, with this copyright and no-warranty notice
unaltered; and any additions, deletions, or changes to the original files
must be clearly indicated in accompanying documentation.
(2) If only executable code is distributed, then the accompanying
documentation must state that "this software is based in part on the work of
the Independent JPEG Group".
(3) Permission for use of this software is granted only if the user accepts
full responsibility for any undesirable consequences; the authors accept
NO LIABILITY for damages of any kind.""")

    ftl_text = _dep5_indent("""Portions of this software are copyright (C) 1996-2024 The FreeType Project
(www.freetype.org). All rights reserved.
.
The FreeType 2 font engine is copyright (C) 1996-2024 by David Turner,
Robert Wilhelm, and Werner Lemberg.

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

- Redistribution of source code must retain this license file ('FTL.TXT')
  unaltered; any additions, deletions or changes to the original files must
  be clearly indicated in accompanying documentation. The copyright notices
  of the unaltered, original files must be preserved in all copies of source
  files.

- Redistribution in binary form must provide a disclaimer that states that
  the software is based in part of the work of the FreeType Team, in the
  distribution documentation. We also encourage you to put an URL to the
  FreeType web page in your documentation, though this isn't mandatory.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT.""")

    png_text = _dep5_indent("""PNG Reference Library License version 2
.
* Copyright (c) 1995-2024 The PNG Reference Library Authors.
* Copyright (c) 2018-2024 Cosmin Truta.
* Copyright (c) 2000-2002, 2004, 2006-2018 Glenn Randers-Pehrson.
* Copyright (c) 1996-1997 Andreas Dilger.
* Copyright (c) 1995-1996 Guy Eric Schalnat, Group 42, Inc.

The software is supplied "as is", without warranty of any kind,
express or implied, including, without limitation, the warranties
of merchantability, fitness for a particular purpose, title, and
non-infringement.

Permission is hereby granted to use, copy, modify, and distribute
this software, or portions hereof, for any purpose, without fee,
subject to the following restrictions:
1. The origin of this software must not be misrepresented.
2. Altered source versions must be plainly marked as such.
3. This Copyright notice may not be removed or altered from any source.""")

    tiff_text = _dep5_indent("""Copyright (c) 1988-1997 Sam Leffler
Copyright (c) 1991-1997 Silicon Graphics, Inc.

Permission to use, copy, modify, distribute, and sell this software and
its documentation for any purpose is hereby granted without fee, provided
that (i) the above copyright notices and this permission notice appear in
all copies of the software and related documentation, and (ii) the names of
Sam Leffler and Silicon Graphics may not be used in any advertising or
publicity relating to the software without specific, prior written permission.

THE SOFTWARE IS PROVIDED "AS-IS" AND WITHOUT WARRANTY OF ANY KIND.""")

    lzma_text = _dep5_indent("""liblzma is in the public domain.

You can do whatever you want with the files that have been put into
the public domain. If you find public domain legally problematic,
take the previous sentence as a license grant.

As usual, this software is provided "as is", without any warranty.

This software includes code from XZ Utils <https://tukaani.org/xz/>.""")

    copyright_doc = f"""Format: https://www.debian.org/doc/packaging-manuals/copyright-format/1.0/
Upstream-Name: klipora
Upstream-Contact: Kashyap Patadiya <kashyappatadiya240@gmail.com>
Source: https://github.com/kashyappatadiya240-afk/clipboard-manager

Files: *
Copyright: 2026 Kashyap Patadiya <kashyappatadiya240@gmail.com>
License: MIT

Files: usr/share/klipora/vendor/PIL/*
Copyright: 2010-2026 by Jeffrey A. Clark (Alex) and contributors
           1995-2011 by Fredrik Lundh and contributors
License: MIT-CMU

Files: usr/share/klipora/vendor/pillow.libs/libXau*
       usr/share/klipora/vendor/pillow.libs/libbrotli*
       usr/share/klipora/vendor/pillow.libs/libharfbuzz*
       usr/share/klipora/vendor/pillow.libs/liblcms2*
       usr/share/klipora/vendor/pillow.libs/libxcb*
Copyright: 1988-1998 The Open Group
           2009-2016 The Brotli Authors
           2004-2012 Red Hat, Inc. and Google Inc.
           1998-2024 Marti Maria Saguer
           2001-2006 Bart Massey, Jamey Sharp, and Josh Triplett
License: MIT

Files: usr/share/klipora/vendor/pillow.libs/libavif*
       usr/share/klipora/vendor/pillow.libs/libopenjp2*
Copyright: 2019 Joe Drago, 2016 Alliance for Open Media
           2002-2014 Universite catholique de Louvain (UCL), Belgium
License: BSD-2-Clause

Files: usr/share/klipora/vendor/pillow.libs/libsharpyuv*
       usr/share/klipora/vendor/pillow.libs/libwebp*
       usr/share/klipora/vendor/pillow.libs/libzstd*
Copyright: 2010 Google Inc.
           2016-present Meta Platforms, Inc. and affiliates
License: BSD-3-Clause

Files: usr/share/klipora/vendor/pillow.libs/libjpeg*
Copyright: 1991-2022 Thomas G. Lane, Guido Vollbeding
           2009-2024 D. R. Commander
License: IJG-and-BSD-3-Clause

Files: usr/share/klipora/vendor/pillow.libs/libfreetype*
Copyright: 1996-2002, 2006 David Turner, Robert Wilhelm, and Werner Lemberg
License: FTL

Files: usr/share/klipora/vendor/pillow.libs/libpng16*
Copyright: 1995-2024 The PNG Reference Library Authors
           2018-2024 Cosmin Truta
License: libpng-2.0

Files: usr/share/klipora/vendor/pillow.libs/libtiff*
Copyright: 1988-1997 Sam Leffler
           1991-1997 Silicon Graphics, Inc.
License: libtiff

Files: usr/share/klipora/vendor/pillow.libs/liblzma*
Copyright: none (public domain)
           Lasse Collin and the XZ Utils authors <https://tukaani.org/xz/>
License: public-domain

License: MIT
{mit_text}

License: MIT-CMU
{mit_cmu_text}

License: BSD-2-Clause
{bsd_2_text}

License: BSD-3-Clause
{bsd_3_text}

License: IJG-and-BSD-3-Clause
{ijg_text}

License: FTL
{ftl_text}

License: libpng-2.0
{png_text}

License: libtiff
{tiff_text}

License: public-domain
{lzma_text}
"""
    (usr_share_doc / "copyright").write_text(copyright_doc, encoding="utf-8")
    (usr_share_doc / "copyright").chmod(0o644)

    tpn_source = PROJECT_ROOT / "THIRD_PARTY_NOTICES.md"
    if tpn_source.exists():
        shutil.copy2(tpn_source, usr_share_doc / "THIRD_PARTY_NOTICES.md")
        (usr_share_doc / "THIRD_PARTY_NOTICES.md").chmod(0o644)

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
