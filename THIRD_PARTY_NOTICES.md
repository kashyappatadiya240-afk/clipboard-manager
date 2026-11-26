# Klipora — Third-Party Software Notices & Licenses

This document contains licensing, copyright, and attribution notices for third-party software, libraries, and bundled components utilized, distributed with, or dynamically linked by Klipora.

Klipora itself is released under the **MIT License** (see [LICENSE](LICENSE)).

---

## Table of Contents

1. [Overview & Distribution Channels](#1-overview--distribution-channels)
2. [Direct Python Dependencies](#2-direct-python-dependencies)
3. [Bundled Native Libraries (Debian Packages)](#3-bundled-native-libraries-debian-packages)
4. [Mandatory Upstream Attribution Statements](#4-mandatory-upstream-attribution-statements)
5. [System Runtime Libraries (Dynamically Linked)](#5-system-runtime-libraries-dynamically-linked)
6. [Full License Texts](#6-full-license-texts)

---

## 1. Overview & Distribution Channels

Klipora is distributed across two primary channels:
- **Source / User Installation (`install.sh`, `pip`, Git):** Python dependencies are installed into an isolated user virtual environment (`~/.local/share/klipora-app/venv`) using official PyPI wheels and system packages. System bindings (`PyGObject`) are dynamically linked from the host OS.
- **Debian Binary Packages (`.deb`):** To ensure guaranteed C-ABI stability and native Wayland performance on target Ubuntu LTS releases without requiring pip or network access at install time, Debian packages vendor a pre-compiled Pillow binary wheel and associated native shared libraries under `/usr/share/klipora/vendor/`.

---

## 2. Direct Python Dependencies

### Klipora (Application)
- **License:** MIT License
- **Copyright:** Copyright © 2026 Kashyap Patadiya <kashyappatadiya240@gmail.com>
- **Repository:** https://github.com/kashyappatadiya240-afk/clipboard-manager

### Pillow (PIL Fork)
- **Version:** 13.0.0 (Python >= 3.11) / 12.3.0 (Python < 3.11)
- **Project URL:** https://github.com/python-pillow/Pillow
- **SPDX License Identifier:** `MIT-CMU` (Upstream `License-Expression: MIT-CMU`; historically also classified under the `HPND` family)
- **Copyright:**
  - Copyright © 2010 by Jeffrey 'Alex' Clark and contributors
  - Copyright © 1997-2011 by Secret Labs AB
  - Copyright © 1995-2011 by Fredrik Lundh and contributors
- **Distribution:** Installed via pip in source venv; vendored under `/usr/share/klipora/vendor/PIL/` in Debian binary packages.

### setproctitle
- **Version:** >= 1.3.0
- **Project URL:** https://github.com/dvarrazzo/py-setproctitle
- **SPDX License Identifier:** `BSD-3-Clause` AND `PostgreSQL`
- **Copyright:**
  - Copyright © 2009-2024 Daniele Varrazzo <daniele.varrazzo@gmail.com>
  - Portions Copyright © 1996-2009, PostgreSQL Global Development Group
  - Portions Copyright © 1994, The Regents of the University of California
  - Portions Copyright © 1998 Todd C. Miller <Todd.Miller@courtesan.com>
- **Distribution:** Installed in source venv or via host package `python3-setproctitle`.

### PyGObject
- **Version:** >= 3.42.0
- **Project URL:** https://gitlab.gnome.org/GNOME/pygobject
- **SPDX License Identifier:** `LGPL-2.1-or-later` AND `MIT`
- **Copyright:**
  - Copyright © 1998-2003 James Henstridge
  - Copyright © 2004-2009 Johan Dahlin
  - Copyright © 2010 Collabora Ltd.
  - Copyright © 2012 Canonical Ltd.
  - Copyright © 2018 Christoph Reiter
- **Distribution:** Dynamically loaded at runtime via the host operating system package `python3-gi`. **Not bundled** in Klipora distribution packages.

---

## 3. Bundled Native Libraries (Debian Packages)

The pre-built Debian packages (`.deb`) vendor Pillow pre-compiled shared libraries located in `/usr/share/klipora/vendor/pillow.libs/`. These 18 shared libraries are built by upstream Pillow using `auditwheel` (manylinux/musllinux) and are redistributed under their respective open-source licenses:

| Shared Library File | Upstream Component | Version (SBOM) | Primary License | Copyright Holder / Upstream Project |
| :--- | :--- | :--- | :--- | :--- |
| `libXau-*.so.6.0.0` | **libXau** | 1.0.9 | MIT / X11 | X.Org Foundation, Keith Packard |
| `libavif-*.so.16.4.2` | **libavif** | 1.4.2 | BSD-2-Clause | Joe Drago, Google LLC, AOMedia |
| `libbrotlicommon-*.so.1.2.0` | **Brotli** | 1.2.0 | MIT License | Google LLC / Brotli Authors |
| `libbrotlidec-*.so.1.2.0` | **Brotli** | 1.2.0 | MIT License | Google LLC / Brotli Authors |
| `libfreetype-*.so.6.20.6` | **FreeType 2** | 2.14.3 | FreeType Project License (FTL) | David Turner, Robert Wilhelm, Werner Lemberg |
| `libharfbuzz-*.so.0.61450.0` | **HarfBuzz** | 14.5.0 | MIT License | Behdad Esfahbod, Red Hat, Google LLC |
| `libjpeg-*.so.62.4.0` | **libjpeg-turbo** | 3.2.0 | IJG & BSD-3-Clause | Independent JPEG Group, D. R. Commander |
| `liblcms2-*.so.2.0.19` | **Little CMS 2** | 2.19.1 | MIT License | Marti Maria Saguer |
| `liblzma-*.so.5.8.4` | **liblzma (XZ Utils)** | 5.8.4 | Public Domain | Lasse Collin and the XZ Utils authors |
| `libopenjp2-*.so.2.5.4` | **OpenJPEG** | 2.5.4 | BSD-2-Clause | Université catholique de Louvain (UCL) |
| `libpng16-*.so.16.58.0` | **libpng** | 1.6.58 | PNG Reference Library License v2 | Glenn Randers-Pehrson, Cosmin Truta |
| `libsharpyuv-*.so.0.1.2` | **libsharpyuv (WebP)** | 1.6.0 | BSD-3-Clause | Google LLC |
| `libtiff-*.so.6.3.0` | **libtiff** | 4.7.2 | libtiff (HPND-style) | Sam Leffler, Silicon Graphics, Inc. |
| `libwebp-*.so.7.2.0` | **libwebp** | 1.6.0 | BSD-3-Clause | Google LLC |
| `libwebpdemux-*.so.2.0.17` | **libwebp** | 1.6.0 | BSD-3-Clause | Google LLC |
| `libwebpmux-*.so.3.1.2` | **libwebp** | 1.6.0 | BSD-3-Clause | Google LLC |
| `libxcb-*.so.1.1.0` | **libxcb** | 1.17.0 | MIT / X11 | Bart Massey, Jamey Sharp |
| `libzstd-*.so.1.5.7` | **zstd** | 1.5.7 | BSD-3-Clause | Meta Platforms, Inc. |

### Reconciliation of Component Counts (18 Physical Files vs 22 Wheel License Entries vs 24 SBOM Items)
The inventory differences across sources are explained by the packaging and static/dynamic linking architecture:
- **18 Physical Files in `pillow.libs/` (14 Projects):** The 18 `.so` files listed in the table above represent the exact binary libraries distributed in the package. Several projects ship multiple shared objects: Brotli ships 2 (`libbrotlicommon`, `libbrotlidec`), and WebP ships 4 (`libwebp`, `libwebpdemux`, `libwebpmux`, and `libsharpyuv`).
- **22 Third-Party Entries in `licenses/LICENSE`:** Upstream Pillow maintains a cumulative multi-platform license file for all 22 possible external C dependencies (`AOM`, `BROTLI`, `BZIP2`, `DAV1D`, `FREETYPE2`, `HARFBUZZ`, `LCMS2`, `LIBAVIF`, `LIBJPEG`, `LIBLZMA`, `LIBPNG`, `LIBTIFF`, `LIBWEBP`, `LIBYUV`, `OPENJPEG`, `RAQM`, `TCL_TK`, `XAU`, `XCB`, `XDMCP`, `ZLIB`, `ZSTD`).
  - *Statically encapsulated:* `AOM`, `DAV1D`, and `LIBYUV` are compiled directly inside `libavif.so`.
  - *System linked:* `ZLIB` is dynamically linked at runtime against the host system's `libz.so.1`.
  - *Omitted from this Linux wheel build:* `BZIP2`, `TCL_TK`, `XDMCP`, and `RAQM` have no standalone `.so` binaries in `pillow.libs/`.
- **24 Components in `pillow-13.0.0.cdx.json`:** Includes 8 internal C-extension modules (`PIL._imaging`, etc.), 3 build-time shims (`fribidi-shim`, `pythoncapi_compat`, `pybind11`), and 13 external library declarations.

---

## 4. Mandatory Upstream Attribution Statements

In accordance with the respective upstream licenses of redistributed components, the following attribution notices are expressly provided:

1. **Independent JPEG Group (IJG):**
   > *This software is based in part on the work of the Independent JPEG Group.*

2. **The FreeType Project:**
   > *Portions of this software are copyright © 1996-2024 The FreeType Project (www.freetype.org). All rights reserved.*

3. **libpng Authors:**
   > *Copyright © 1995-2024 The PNG Reference Library Authors.*
   > *Copyright © 2018-2024 Cosmin Truta.*

---

## 5. System Runtime Libraries (Dynamically Linked)

Klipora executes in user space and utilizes standard Linux desktop system libraries provided by the host operating system via GObject Introspection. **These libraries are not bundled or redistributed by Klipora:**

- **GTK 4 (`libgtk-4` / `gir1.2-gtk-4.0`):** GNU Lesser General Public License v2.1 or later (`LGPL-2.1-or-later`).
- **Libadwaita (`libadwaita-1` / `gir1.2-adw-1`):** GNU Lesser General Public License v2.1 or later (`LGPL-2.1-or-later`).
- **GLib & GIO (`libglib-2.0` / `gir1.2-glib-2.0`):** GNU Lesser General Public License v2.1 or later (`LGPL-2.1-or-later`).
- **SQLite 3 (`sqlite3` standard library):** Public Domain.

---

## 6. Full License Texts

### MIT License
*Applicable to: Klipora, Brotli, HarfBuzz, Little CMS 2, libXau, libxcb*

```
Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE USE OR PERFORMANCE OF THIS SOFTWARE.
```

---

### MIT-CMU License (Historical PIL Software License)
*Applicable to: Pillow (PIL)*

```
The Python Imaging Library (PIL) is

    Copyright © 1997-2011 by Secret Labs AB
    Copyright © 1995-2011 by Fredrik Lundh and contributors

Pillow is the friendly PIL fork. It is

    Copyright © 2010 by Jeffrey 'Alex' Clark and contributors

Like PIL, Pillow is licensed under the open source MIT-CMU License:

By obtaining, using, and/or copying this software and/or its associated
documentation, you agree that you have read, understood, and will comply
with the following terms and conditions:

Permission to use, copy, modify and distribute this software and its
documentation for any purpose and without fee is hereby granted,
provided that the above copyright notice appears in all copies, and that
both that copyright notice and this permission notice appear in supporting
documentation, and that the name of Secret Labs AB or the author not be
used in advertising or publicity pertaining to distribution of the software
without specific, written prior permission.

SECRET LABS AB AND THE AUTHOR DISCLAIMS ALL WARRANTIES WITH REGARD TO THIS
SOFTWARE, INCLUDING ALL IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS.
IN NO EVENT SHALL SECRET LABS AB OR THE AUTHOR BE LIABLE FOR ANY SPECIAL,
INDIRECT OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES WHATSOEVER RESULTING FROM
LOSS OF USE, DATA OR PROFITS, WHETHER IN AN ACTION OF CONTRACT, NEGLIGENCE
OR OTHER TORTIOUS ACTION, ARISING OUT OF OR IN CONNECTION WITH THE USE OR
PERFORMANCE OF THIS SOFTWARE.
```

---

### BSD-3-Clause License
*Applicable to: setproctitle, libwebp, libsharpyuv, zstd, libjpeg-turbo (portions)*

```
Redistribution and use in source and binary forms, with or without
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
DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE
FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL
DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR
SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER
CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY,
OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
```

---

### BSD-2-Clause License
*Applicable to: libavif, OpenJPEG*

```
Redistribution and use in source and binary forms, with or without
modification, are permitted provided that the following conditions are met:

1. Redistributions of source code must retain the above copyright notice,
   this list of conditions and the following disclaimer.
2. Redistributions in binary form must reproduce the above copyright notice,
   this list of conditions and the following disclaimer in the documentation
   and/or other materials provided with the distribution.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE
FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL
DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR
SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER
CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY,
OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
```

---

### Independent JPEG Group (IJG) License
*Applicable to: libjpeg-turbo / libjpeg*

```
The authors make NO WARRANTY or representation, either express or implied,
with respect to this software, its quality, accuracy, merchantability, or
fitness for a particular purpose. This software is provided "AS IS", and you,
its user, assume the entire risk as to its quality and accuracy.

This software is copyright (C) 1991-2022, Thomas G. Lane, Guido Vollbeding.
All Rights Reserved except as specified below.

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
NO LIABILITY for damages of any kind.
```

---

### FreeType Project License (FTL)
*Applicable to: libfreetype*

```
The FreeType 2 font engine is copyright (C) 1996-2024 by
David Turner, Robert Wilhelm, and Werner Lemberg. All rights reserved.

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
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT WILL ANY
OF THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY DAMAGES CAUSED BY THE
USE OR THE INABILITY TO USE, OF THE FREETYPE PROJECT.
```

---

### libtiff License (HPND-style)
*Applicable to: libtiff*

```
Copyright (c) 1988-1997 Sam Leffler
Copyright (c) 1991-1997 Silicon Graphics, Inc.

Permission to use, copy, modify, distribute, and sell this software and 
its documentation for any purpose is hereby granted without fee, provided
that (i) the above copyright notices and this permission notice appear in
all copies of the software and related documentation, and (ii) the names of
Sam Leffler and Silicon Graphics may not be used in any advertising or
publicity relating to the software without the specific, prior written
permission of Sam Leffler and Silicon Graphics.

THE SOFTWARE IS PROVIDED "AS-IS" AND WITHOUT WARRANTY OF ANY KIND, 
EXPRESS, IMPLIED OR OTHERWISE, INCLUDING WITHOUT LIMITATION, ANY 
WARRANTY OF MERCHANTABILITY OR FITNESS FOR A PARTICULAR PURPOSE.  

IN NO EVENT SHALL SAM LEFFLER OR SILICON GRAPHICS BE LIABLE FOR
ANY SPECIAL, INCIDENTAL, INDIRECT OR CONSEQUENTIAL DAMAGES OF ANY KIND,
OR ANY DAMAGES WHATSOEVER RESULTING FROM LOSS OF USE, DATA OR PROFITS,
WHETHER OR NOT ADVISED OF THE POSSIBILITY OF DAMAGE, AND ON ANY THEORY OF 
LIABILITY, ARISING OUT OF OR IN CONNECTION WITH THE USE OR PERFORMANCE 
OF THIS SOFTWARE.
```

---

### PNG Reference Library License version 2
*Applicable to: libpng*

```
* Copyright (c) 1995-2024 The PNG Reference Library Authors.
* Copyright (c) 2018-2024 Cosmin Truta.
* Copyright (c) 2000-2002, 2004, 2006-2018 Glenn Randers-Pehrson.
* Copyright (c) 1996-1997 Andreas Dilger.
* Copyright (c) 1995-1996 Guy Eric Schalnat, Group 42, Inc.

The software is supplied "as is", without warranty of any kind,
express or implied, including, without limitation, the warranties
of merchantability, fitness for a particular purpose, title, and
non-infringement.  In no event shall the Copyright owners, or
anyone distributing the software, be liable for any damages or
other liability, whether in contract, tort or otherwise, arising
from, out of, or in connection with the software, or the use or
other dealings in the software, even if advised of the possibility
of such damage.

Permission is hereby granted to use, copy, modify, and distribute
this software, or portions hereof, for any purpose, without fee,
subject to the following restrictions:

1. The origin of this software must not be misrepresented; you
   must not claim that you wrote the original software.  If you
   use this software in a product, an acknowledgment in the product
   documentation would be appreciated, but is not required.

2. Altered source versions must be plainly marked as such, and must
   not be misrepresented as being the original software.

3. This Copyright notice may not be removed or altered from any
   source or altered source distribution.
```

---

### Public Domain Notice (XZ Utils / liblzma)
*Applicable to: liblzma*

```
liblzma is in the public domain.

You can do whatever you want with the files that have been put into
the public domain. If you find public domain legally problematic,
take the previous sentence as a license grant.

As usual, this software is provided "as is", without any warranty.

This software includes code from XZ Utils <https://tukaani.org/xz/>.
```

---

### GNU Lesser General Public License v2.1 (LGPL-2.1) Notice
*Applicable to (dynamically linked system dependencies only): PyGObject, GTK 4, Libadwaita, GLib*

```
This library is free software; you can redistribute it and/or modify it
under the terms of the GNU Lesser General Public License as published by
the Free Software Foundation; either version 2.1 of the License, or (at
your option) any later version.

This library is distributed in the hope that it will be useful, but
WITHOUT ANY WARRANTY; without even the implied warranty of MERCHANTABILITY
or FITNESS FOR A PARTICULAR PURPOSE. See the GNU Lesser General Public
License for more details.

On Debian and Ubuntu systems, the full text of the GNU Lesser General Public
License version 2.1 can be found in /usr/share/common-licenses/LGPL-2.1.
```
