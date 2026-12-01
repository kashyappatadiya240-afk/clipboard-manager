<div align="center">

<img src="resources/icons/hicolor/scalable/apps/com.kashyap.Klipora.svg" width="108" height="108" alt="Klipora Icon"/>

# Klipora

**Native Clipboard History Manager for Ubuntu & GNOME**

[![klipora](https://snapcraft.io/klipora/badge.svg)](https://snapcraft.io/klipora)
[![Ubuntu](https://img.shields.io/badge/Ubuntu-22.04%20|%2024.04%20LTS-E95420?style=flat-square&logo=ubuntu&logoColor=white)](https://ubuntu.com)
[![GTK4](https://img.shields.io/badge/GTK4-Libadwaita-3584E4?style=flat-square&logo=gnome&logoColor=white)](https://gnome.pages.gitlab.gnome.org/libadwaita/)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://python.org)
[![Wayland](https://img.shields.io/badge/Wayland%20%26%20X11-supported-8B5CF6?style=flat-square)](https://wayland.freedesktop.org/)
[![Privacy](https://img.shields.io/badge/100%25%20Local-No%20Cloud-22C55E?style=flat-square&logo=shield)](https://github.com/kashyappatadiya240-afk/clipboard-manager)
[![License](https://img.shields.io/badge/License-MIT-64748B?style=flat-square)](LICENSE)

<br/>

![Klipora Banner](docs/assets/banner.png)

*Track everything you copy — text, code, and images — then find and paste it in seconds.*

<br/>

<a href="https://snapcraft.io/klipora">
  <img alt="Get it from the Snap Store" src="https://snapcraft.io/en/dark/install.svg" />
</a>

<br/>

[**Install**](#-installation) · [**Features**](#-features) · [**Usage**](#-usage) · [**Shortcuts**](#️-keyboard-shortcuts) · [**Troubleshooting**](#-troubleshooting) · [**Feedback**](#-feedback--reviews)

<br/>

> **Enjoying Klipora?** Give the repo a **⭐ Star** on GitHub or [share quick feedback](https://github.com/kashyappatadiya240-afk/clipboard-manager/issues/new?template=feedback.md) — it helps others discover the app and shapes what gets built next!

</div>

---

## ⚡ Quick Install

### From the Ubuntu App Center / Snap Store *(Recommended)*

<a href="https://snapcraft.io/klipora">
  <img alt="Get it from the Snap Store" src="https://snapcraft.io/en/dark/install.svg" />
</a>

Or install directly from any terminal:

```bash
sudo snap install klipora
```

### Via One-Command Script

```bash
curl -fsSL https://raw.githubusercontent.com/kashyappatadiya240-afk/clipboard-manager/main/install.sh | bash
```

> **To update** at any time, Snap updates automatically (or run `sudo snap refresh klipora`). If you used the script, run the same `curl` command again.

---

## ✨ Features

<table>
<tr>
<td width="50%">

**📋 Full History — Text & Images**  
Every piece of text, code snippet, and screenshot you copy is saved automatically. Nothing slips through.

**🔍 Real-Time Search**  
Start typing and your history filters instantly — even across thousands of entries.

**📌 Pin Important Clips**  
Pin up to 10 clips to keep them permanently at the top, safe from automatic cleanup.

</td>
<td width="50%">

**⚡ Global Shortcut — `Super + V`**  
Open your history from anywhere on the desktop with one key press.

**🔒 100% Private & Offline**  
All data is stored locally in a SQLite database. Zero telemetry, zero network calls, zero cloud.

**🎨 Native GNOME Look**  
Follows your system dark/light theme using GTK4 and Libadwaita.

</td>
</tr>
</table>

### What else Klipora does

- **Automatic FIFO cleanup** — keeps the 20 most recent unpinned clips and prunes older ones automatically
- **Deduplication** — identical clips or screenshots are never stored twice
- **Single-instance D-Bus architecture** — pressing the shortcut or running `klipora` again never creates duplicate processes
- **Autostart at login** — clipboard monitoring begins the moment you log in, before you even open the window
- **Persistent storage** — your history survives app restarts and reboots

---

## 🎨 Screenshots

<div align="center">

| Dark Mode | Light Mode |
| :---: | :---: |
| <img src="docs/assets/app_layout_dark.png" width="420" alt="Klipora Dark Mode"/> | <img src="docs/assets/app_layout_light.png" width="420" alt="Klipora Light Mode"/> |

</div>

---

## 🚀 Open Klipora

<div align="center">

### Press &nbsp;<kbd>Super</kbd> + <kbd>V</kbd>&nbsp; anywhere on your desktop

</div>

![Klipora Demo](docs/assets/demo.gif)

| Step | What happens |
| :---: | :--- |
| 1 | Press <kbd>Super</kbd> + <kbd>V</kbd> — the history window opens instantly, centered on screen |
| 2 | Type anything to filter — results update in real time |
| 3 | Use <kbd>↑</kbd> <kbd>↓</kbd> to navigate, then press <kbd>Enter</kbd> to copy |
| 4 | Press <kbd>Esc</kbd> to close — the background monitor keeps running |

---

## ⌨️ Keyboard Shortcuts

| Shortcut | Action |
| :--- | :--- |
| <kbd>Super</kbd> + <kbd>V</kbd> | Open / hide clipboard history |
| <kbd>↑</kbd> / <kbd>↓</kbd> | Navigate between items |
| <kbd>Enter</kbd> | Copy selected item (window stays open) |
| <kbd>Esc</kbd> | Close window |
| <kbd>Delete</kbd> | Delete the focused clip |
| <kbd>Ctrl</kbd> + <kbd>P</kbd> | Pin / unpin item |
| <kbd>Ctrl</kbd> + <kbd>F</kbd> | Jump to search bar |
| <kbd>Ctrl</kbd> + <kbd>M</kbd> / <kbd>F10</kbd> | Open item context menu |

---

## 📦 Installation

### 🟠 Option 1 — Snap Store / Ubuntu App Center *(Recommended)*

Search for **Klipora** in the **Ubuntu App Center**, click the button below, or run:

```bash
sudo snap install klipora
```

<a href="https://snapcraft.io/klipora">
  <img alt="Get it from the Snap Store" src="https://snapcraft.io/en/dark/install.svg" />
</a>

---

### ⚡ Option 2 — One-Command Install Script

```bash
curl -fsSL https://raw.githubusercontent.com/kashyappatadiya240-afk/clipboard-manager/main/install.sh | bash
```

The installer handles everything automatically:

| Step | What it does |
| :---: | :--- |
| 1 | Installs system packages (`python3-gi`, `gir1.2-gtk-4.0`, `gir1.2-adw-1`, etc.) via `apt` |
| 2 | Downloads the latest source to `~/.local/share/klipora-src/` |
| 3 | Installs Python dependencies (`Pillow`, `setproctitle`) via `pip --user` |
| 4 | Copies app files, creates `~/.local/bin/klipora`, registers desktop entry & icons |
| 5 | Installs & enables the GNOME Shell extension |
| 6 | Sets up autostart so Klipora launches at every login |
| 7 | Starts the daemon in the background immediately |

> **To update later** — run the same `curl` command again. It will `git pull` and reinstall cleanly.

---

### Option 3 — Manual Install from Source *(No root required)*

```bash
git clone https://github.com/kashyappatadiya240-afk/clipboard-manager.git
cd clipboard-manager
./packaging/install_user.sh
```

Installs to `~/.local/` — no `sudo` required.

---

### Option 3 — Debian Packages (`.deb`)

Klipora provides pre-built `.deb` packages for supported Ubuntu releases.

#### Architecture and Ubuntu Version Matching

The Debian/Ubuntu architecture identifier **`amd64`** refers to the industry-standard 64-bit x86 architecture (`x86_64`). It is fully compatible with both **Intel 64-bit** and **AMD 64-bit** processors (it is **not** exclusive to AMD processors).

> **⚠️ Critical Compatibility Note:**
> While `amd64` specifies the hardware CPU architecture, Debian packages containing compiled native Python extensions also depend strictly on the **Python ABI version** provided by your Ubuntu release:
> - **Ubuntu 22.04 LTS** provides **Python 3.10**.
> - **Ubuntu 24.04 LTS** provides **Python 3.12**.
> - **Ubuntu 26.04 LTS** provides **Python 3.14**.
>
> A `.deb` package compiled for Python 3.14 cannot be installed on Ubuntu 22.04 or Ubuntu 24.04. You **must** download and install the package corresponding to your specific Ubuntu release:

| Operating System | Processor | Correct `.deb` Package | Required Python ABI | Package Status |
| :--- | :--- | :--- | :--- | :--- |
| **Ubuntu 26.04 LTS** (*Resolute*) | Intel / AMD 64-bit | `dist/klipora_1.1.1_ubuntu26.04_amd64.deb` | Python 3.14 | **Verified & Available** |
| **Ubuntu 24.04 LTS** (*Noble*) | Intel / AMD 64-bit | `dist/klipora_1.1.1_ubuntu24.04_amd64.deb` | Python 3.12 | **Verified & Available** |
| **Ubuntu 22.04 LTS** (*Jammy*) | Intel / AMD 64-bit | `dist/klipora_1.1.1_ubuntu22.04_amd64.deb` | Python 3.10 | **Verified & Available** |
| **Ubuntu 26.10** (*Stonking*) | Intel / AMD 64-bit | `dist/klipora_1.1.1_ubuntu26.10_amd64.deb` | Python 3.14 | **Verified & Available** |
| **Ubuntu (Any release)** | ARM64 (`aarch64`) | *None (Pre-built .deb unverified)* | Python 3.10+ | **Install via Option 1 (`install.sh`)** |

*(Note: `dist/klipora_1.1.1_amd64.deb` is an alias provided for Ubuntu 26.04 LTS on x86_64 systems).*

> **How to check your system architecture and Ubuntu version:**
> ```bash
> # Check processor architecture:
> dpkg --print-architecture  # Expected: amd64 (Intel or AMD 64-bit) or arm64
>
> # Check Ubuntu release:
> lsb_release -a
> ```
> - If your architecture is `amd64`, download the package matching your Ubuntu release from the table above.
> - If your architecture is `arm64`, pre-compiled binary packages are currently unverified; install via **Option 1 (`install.sh`)**, which compiles native dependencies directly on your machine.

#### Installation Commands by Ubuntu Release

```bash
# On Ubuntu 26.04 LTS (Python 3.14):
sudo apt install ./dist/klipora_1.1.1_ubuntu26.04_amd64.deb

# On Ubuntu 24.04 LTS (Python 3.12):
sudo apt install ./dist/klipora_1.1.1_ubuntu24.04_amd64.deb

# On Ubuntu 22.04 LTS (Python 3.10):
sudo apt install ./dist/klipora_1.1.1_ubuntu22.04_amd64.deb
```

#### Package Verification & SHA-256 Checksums

To verify package integrity after download, compare its SHA-256 checksum:

```bash
sha256sum <downloaded-package>.deb
```

| Package Archive | Architecture | Target Ubuntu / Python | SHA-256 Checksum |
| :--- | :---: | :--- | :--- |
| `klipora_1.1.1_amd64.deb` | `amd64` | Ubuntu 26.04 LTS (Python 3.14) | `6b4a3eab5822d83b426be1b0195bb789c8252826865195d64405e8757ef06b25` |
| `klipora_1.1.1_ubuntu26.04_amd64.deb` | `amd64` | Ubuntu 26.04 LTS (Python 3.14) | `6b4a3eab5822d83b426be1b0195bb789c8252826865195d64405e8757ef06b25` |
| `klipora_1.1.1_ubuntu26.10_amd64.deb` | `amd64` | Ubuntu 26.10 (Python 3.14) | `9daba34b78fb3ef75eb49cb5a86d534fc8ddd5c504f0b0686c697bc79e104db0` |
| `klipora_1.1.1_ubuntu24.04_amd64.deb` | `amd64` | Ubuntu 24.04 LTS (Python 3.12) | `56b3d6f630b58bd4e81924f52aeed9d4295a250e7d099053dedc7f330af34b09` |
| `klipora_1.1.1_ubuntu22.04_amd64.deb` | `amd64` | Ubuntu 22.04 LTS (Python 3.10) | `ae89c2c607ba5090d4f666e175712077b17463ca05da687d94428e589b9c8fc4` |

> **ARM64 Notice:** Pre-built binary `.deb` packages for ARM64 (`aarch64`) are currently **UNVERIFIED** and not provided as pre-compiled binaries because no physical ARM64 build runner is available. Do not attempt to force-install an `amd64` package on ARM64 hardware. ARM64 users should install using Option 1 or Option 2.

---

## 🗑️ Uninstallation & User Data Safety

Klipora guarantees that uninstallation will **never** delete your personal clipboard history database or images.

* **User-mode uninstallation:**
  ```bash
  ./packaging/uninstall_user.sh
  ```
* **Debian package removal:**
  ```bash
  sudo apt remove klipora
  ```

Your private history database at `~/.local/share/klipora/clipboard.db` and cached images at `~/.local/share/klipora/images/` are kept safe. If you ever wish to completely purge your history data as well, manually delete that folder:
```bash
rm -rf ~/.local/share/klipora
```

---

## 🌐 Ubuntu & Platform Compatibility Matrix

| Ubuntu Release | Support Lifecycle | Default Python | Arch | Packaging Method | Test & Desktop Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Ubuntu 26.04 LTS** (*Resolute*) | Standard (2026–2031) | 3.14 | amd64 | Native `.deb` & User Venv | **PASS** (Full Live Wayland Desktop & All Tests) |
| **Ubuntu 24.04 LTS** (*Noble*) | Standard (2024–2029) | 3.12 | amd64 | Native `.deb` & User Venv | **PASS** (Container & Package Tests; Live Desktop Unverified) |
| **Ubuntu 22.04 LTS** (*Jammy*) | Standard (2022–2027) | 3.10 | amd64 | Native `.deb` & User Venv | **PASS** (Container & Package Tests; Live Desktop Unverified) |
| **Ubuntu 26.10** (*Stonking*) | Interim (Oct 2026–Jul 2027) | 3.14 | amd64 | Native `.deb` & User Venv | **PASS** (Dev Container Runtime Tests; Live Desktop Unverified) |
| **Ubuntu (All releases)** | - | 3.10+ | arm64 | User Venv (`install.sh`) | **UNVERIFIED / UNAVAILABLE** (Pre-built `.deb` unavailable) |

---

### Option 4 — Run from Source *(Developers)*

```bash
# Install system dependencies
sudo apt update
sudo apt install python3 python3-gi gir1.2-gtk-4.0 gir1.2-adw-1 python3-pil python3-setproctitle

# Clone and set up a virtual environment
git clone https://github.com/kashyappatadiya240-afk/clipboard-manager.git
cd clipboard-manager
python3 -m venv .venv --system-site-packages
source .venv/bin/activate
pip install -r requirements.txt

# Run
python3 app.py
```

---

## 💡 Usage

### Starting Klipora

Klipora starts automatically at login after installation. To start it manually:

```bash
klipora            # Open the window
klipora --background   # Start silently in the background
```

> **Tip:** Your history is only captured while Klipora is running. The autostart entry ensures the monitor is always active from login.

---

### Copying Multiple Items

1. Press <kbd>Super</kbd> + <kbd>V</kbd> to open
2. Click or navigate to any item and press <kbd>Enter</kbd>
3. A ✔ checkmark badge confirms it was copied to clipboard
4. **The window stays open** — switch apps, paste, come back, and copy another item without re-opening

---

### Pinning Clips

Click the pin button or press <kbd>Ctrl</kbd> + <kbd>P</kbd> on any item.

- Pinned items always appear at the **top** of the list
- They are protected from automatic cleanup
- Up to **10 items** can be pinned at once

---

### Searching

Type in the search bar to filter instantly. Press <kbd>Esc</kbd> or click the × to clear.

---

## 🏗️ Architecture

```
~/.local/share/klipora/
├── clipboard.db    # SQLite database — history, types, timestamps, hashes
└── images/         # Lossless PNG cache for copied images
```

### Tech Stack

| Layer | Technology |
| :--- | :--- |
| UI | GTK4 — `Gtk.ListBox`, `Gtk.SearchEntry`, `Gtk.Picture` |
| Styling | Libadwaita — `Adw.Application`, `Adw.ApplicationWindow` |
| Database | SQLite3 with thread-safe connection pooling & auto-migration |
| Images | Pillow (PIL) — thumbnail normalization & SHA-256 deduplication |
| IPC | D-Bus single-instance via `GApplication` + `Gio.DBusExportedObject` |
| Shortcut | GNOME Settings Daemon Media Keys via GSettings API |
| Extension | GNOME Shell extension for always-on-top Wayland layer |

### Database Schema

```sql
CREATE TABLE clipboard_items (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    content      TEXT,
    content_type TEXT    NOT NULL DEFAULT 'text',  -- 'text' or 'image'
    created_at   TEXT    NOT NULL,                 -- ISO 8601 UTC
    is_pinned    INTEGER NOT NULL DEFAULT 0,       -- 0 = regular, 1 = pinned
    image_path   TEXT,                             -- path to cached PNG
    image_hash   TEXT                              -- SHA-256 for deduplication
);
```

### Database Ownership & Corruption Recovery Policy

- **Single-Process Session Ownership**: Klipora's SQLite database is designed for local, single-process desktop session ownership. Klipora enforces single-instance execution via D-Bus IPC; concurrent writes from external uncoordinated processes or multi-session file shares are unsupported.
- **Automated Quarantine on Corruption**: If SQLite reports corruption or disk image errors during initialization, Klipora automatically quarantines the corrupted database and all sidecars (`-wal`, `-shm`, `-journal`) with matching timestamps to `clipboard.corrupt.<timestamp>.db` with restrictive `0600` permissions (`rw-------`).
- **Data Salvage Limitations**: Klipora attempts conservative row salvage into a fresh active database. However, in cases of severe structural corruption (such as corrupted headers, damaged schema b-trees, or uncommitted/uncheckpointed WAL states), prior records cannot be automatically salvaged. Quarantining safely preserves the physical backup on disk for manual inspection, but preservation does not guarantee clipboard-history recovery. A one-time notification dialog will alert the user to the backup path.

---

## 🛡️ Privacy & Security

| Guarantee | Details |
| :--- | :--- |
| **Zero network calls** | No sockets are ever opened — history never leaves your device |
| **No telemetry** | No analytics, tracking, or background reporting of any kind |
| **Filesystem isolation** | Strict permissions: `0700` (`rwx------`) on directories and `0600` (`rw-------`) on database & cached images |
| **Password manager protection** | Automatically ignores clips with sensitive MIME hints (`x-kde-passwordManagerHint`, KeepassXC, 1Password) |
| **Sanitized logs** | Logs only record metadata (byte counts, item IDs) — never raw clipboard content |
| **DoS & bomb defenses** | Total image pixels capped (`MAX_TOTAL_PIXELS = 16,777,216`) and D-Bus payload size bounded |
| **Native APIs only** | Uses GDK/Wayland clipboard APIs directly — no insecure shell utilities |

For our complete disclosure policy, see [SECURITY.md](SECURITY.md).

---

## 🔧 Troubleshooting

<details>
<summary><b>Super + V doesn't open the window</b></summary>
<br/>

1. Check that the background process is running:
   ```bash
   pgrep -af klipora
   ```
2. If it's not running, start it:
   ```bash
   klipora --background
   ```
3. Verify the shortcut is registered in GSettings:
   ```bash
   gsettings get org.gnome.settings-daemon.plugins.media-keys custom-keybindings
   ```
4. Running `klipora` once in a terminal automatically re-registers the keybinding.

</details>

<details>
<summary><b>"Klipora is already running" message</b></summary>
<br/>

This is expected. Klipora enforces a **single-instance model**. Running the command a second time simply signals the existing process to bring up the window — it doesn't start a new one.

</details>

<details>
<summary><b>How to change the global shortcut</b></summary>
<br/>

1. Open **Settings** → **Keyboard** → **Keyboard Shortcuts** → **Custom Shortcuts**
2. Find **Klipora History**
3. Click it and press your new key combination

</details>

<details>
<summary><b>Completely reset all clipboard data</b></summary>
<br/>

```bash
pkill -f klipora
rm -rf ~/.local/share/klipora
klipora --background
```

This wipes the database and image cache and restarts with a clean slate.

</details>

<details>
<summary><b>~/.local/bin is not in my PATH</b></summary>
<br/>

Add this line to your `~/.bashrc` (or `~/.zshrc`):
```bash
export PATH="$HOME/.local/bin:$PATH"
```

Then reload your shell:
```bash
source ~/.bashrc
```

</details>

---

## 🗑️ Uninstall

**If installed via the one-command or manual installer:**
```bash
bash ~/.local/share/klipora-src/packaging/uninstall_user.sh
```

**If installed via the `.deb` package:**
```bash
sudo apt remove klipora
```

---

## 💬 Feedback & Reviews

Like using Klipora? Here's how you can support the project and help make it better:

- **⭐ Star this repository** on GitHub so more Ubuntu users can find it
- **📝 Share feedback or request a feature** using the [Feedback](https://github.com/kashyappatadiya240-afk/clipboard-manager/issues/new?template=feedback.md) or [Feature Request](https://github.com/kashyappatadiya240-afk/clipboard-manager/issues/new?template=feature_request.md) templates
- **🐛 Report a bug** via the [Bug Report](https://github.com/kashyappatadiya240-afk/clipboard-manager/issues/new?template=bug_report.md) template
- **⭐ Rate & review in Ubuntu App Center / [Snap Store](https://snapcraft.io/klipora)** if you installed via Snap

---

## 🤝 Contributing

Contributions are welcome! Please read [CONTRIBUTING.md](CONTRIBUTING.md) for local development setup, code quality tools, and PR guidelines.

To run the automated test suite locally:
```bash
pytest -v
```

1. Fork the repository
2. Create a feature branch: `git checkout -b feat/your-feature`
3. Verify tests and linting: `pytest -v && ruff check .`
4. Commit your changes: `git commit -m "feat: add your feature"`
5. Push and open a Pull Request

---

## 📄 License

Released under the [MIT License](LICENSE) — free to use, modify, and distribute.

<div align="center">
<br/>
<img src="resources/icons/hicolor/scalable/apps/com.kashyap.Klipora.svg" width="48" height="48" alt="Klipora"/>
<br/><br/>
<sub>Built with ❤️ for the Ubuntu & GNOME open-source community</sub>
</div>
