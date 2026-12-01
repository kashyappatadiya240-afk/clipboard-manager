# Changelog

All notable changes to the Klipora clipboard manager will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [1.1.5] - 2026-12-01

### Fixed
- **Background Clipboard Monitor Resilience**: Prevented `ClipboardMonitor` from silently stopping on transient `GLib`/`Gdk` errors during screen lock, suspend/resume, or Wayland display resets; added automatic display re-attachment and startup retry when `Gdk.Display.get_default()` is not ready yet.
- **Window Open Sync**: Fixed `_deferred_sync()` in `ClipboardWindow.present_history()` so opening the history window always triggers a fresh clipboard and screenshot sync.
- **GNOME Shell Extension**: Fixed `_onClipboardOwnerChanged()` caching `_lastCopiedText` before `StoreTextRemote` succeeded, and added D-Bus proxy recovery on error.

### Added
- **Always-On Startup & Auto-Restart**: Added `systemd --user` service (`klipora.service`, `Restart=on-failure`) and D-Bus activation (`com.kashyap.Klipora.Picker.service`) across runtime `ensure_autostart()`, user installers, and `.deb` packaging, plus `autostart` in `snap/snapcraft.yaml` so Klipora starts automatically at device login.
- **Community Feedback**: Added GitHub issue templates (`.github/ISSUE_TEMPLATE/`) for feedback, feature requests, and bug reports, plus feedback & star call-to-action in `README.md`.

---

## [1.1.1] - 2026-10-26

### Added
- **Dual-Layer Concurrency & Single-Instance Protection**: Enforced kernel-level POSIX advisory file locking (`fcntl.flock(LOCK_EX | LOCK_NB)`) on `clipboard.db.lock` alongside GApplication D-Bus single-instance registration.
- **SQLite Recovery Quarantine Collision Resistance**: Incremental suffix generation (`_1`, `_2`, etc.) ensures existing corrupt backups and sidecars are never overwritten during successive recovery runs.
- **Partial Data Loss Recovery Warning Policy**: Alerts the user when corruption prevents full row salvaging (`had_salvage_loss = (salvaged_items == 0 or had_row_error)`), preserving the exact quarantine path until explicit acknowledgement.
- **Multi-Ubuntu Debian Packaging**: Pre-built `.deb` archives with C-ABI matched vendored Pillow binaries for Ubuntu 22.04 LTS (Python 3.10), 24.04 LTS (Python 3.12), and 26.04 LTS / 26.10 (Python 3.14).
- **Password Manager Privacy Protection**: Automatic suppression of clipboard captures when password managers set standard sensitive hints (`x-kde-passwordManagerHint`, `application/x-vnd.passwordmanager-hint`, `application/x-keepassxc-selection`).
- **Primary-Key Direct Lookup**: Introduced `get_item_by_id(item_id)` in `ClipboardDatabase` for instant and accurate D-Bus item copying.
- **Headless Continuous Integration**: Automated GitHub Actions CI workflow (`.github/workflows/test.yml`) running the full unit test suite under `xvfb-run`.
- **Test Suite Expansion**: Added unit and regression tests for database permission verification, primary key lookup, and D-Bus copy limit safety.
- **Packaging & Uninstallation Hardening**: User uninstaller now terminates active daemon processes (`pkill -f klipora`) and cleanly disables and removes GNOME Shell extension files.
- **Terminal Redirection in Installer**: Enhanced piped `curl | bash` installation with `/dev/tty` redirection for safe `sudo` credential prompting.

### Changed
- **Filesystem Permissions**: Enforced strict `0700` (`rwx------`) permissions on configuration and data directories (`~/.local/share/klipora`, `images/`) and `0600` (`rw-------`) on database and image cache files.
- **Image Bomb Defenses**: Hardened image ingestion by capping total pixel allocations (`MAX_TOTAL_PIXELS = 16,777,216`) to protect against decompression memory exhaustion.
- **D-Bus Safety Limits**: Enforced maximum history result limits (50 items) and text payload size boundaries (250,000 characters) across D-Bus IPC methods.
- **Debian Package Metadata**: Updated RFC-2822 maintainer format in packaging metadata.

### Fixed
- Fixed bug where copying items via D-Bus failed silently if the item fell outside the first 100 entries.
- Fixed uninstaller leaving running daemon and active GNOME extension in memory.
- Suppressed PyGObject upstream GLib override deprecation warnings in test runs.

---

## [1.1.0] - 2026-10-05

### Added
- Rebranding to Klipora (`com.kashyap.Klipora`) with refreshed visual assets.
- Persistent picker feedback and GNOME Shell extension tray indicator integration.
- D-Bus service enhancements and Wayland compatibility updates.

---

## [1.0.0] - 2026-10-06

### Added
- Initial release of Klipora.
- Native GTK4 and Libadwaita user interface.
- Real-time clipboard text and image monitoring via GdkClipboard.
- GNOME Shell extension with top-bar tray indicator.
- Instant search and filtering across clipboard history.
- Screenshot directory monitoring and auto-indexing.
- SQLite-backed persistent storage with deduplication.
- One-click terminal installer and `.deb` packaging.
