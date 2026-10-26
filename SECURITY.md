# Security Policy

## Supported Versions

We provide security fixes and updates for the following versions of Klipora:

| Version | Supported          |
| ------- | ------------------ |
| 1.1.x   | :white_check_mark: |
| < 1.1.0 | :x:                |

---

## Reporting a Vulnerability

If you discover a security vulnerability or sensitive data exposure issue in Klipora, please report it responsibly:

1. **Do not** file a public GitHub issue.
2. Email the maintainer directly at `kashyappatadiya240@gmail.com` with:
   - A clear description of the vulnerability.
   - Step-by-step reproduction instructions or a proof-of-concept.
   - Affected platforms / Linux desktop environment (GNOME, Wayland, X11).
   - Any suggested mitigations or patches.
3. You will receive an initial response within 48 hours acknowledging receipt of your report.
4. We will coordinate a fix and release a security advisory before public disclosure.

---

## Security & Privacy Posture

Klipora runs as a local Linux desktop application. Its security and privacy architecture adheres to the following principles:

1. **Zero External Network Exfiltration**:
   - Klipora does not phone home, make outbound network requests, or send telemetry.
   - All clipboard history and screenshots are stored exclusively on your local filesystem.

2. **Filesystem Isolation**:
   - History database (`~/.local/share/klipora/clipboard.db`) is created with strict file permissions `0600` (`-rw-------`).
   - Image storage directory (`~/.local/share/klipora/images/`) is created with strict directory permissions `0700` (`drwx------`).
   - Other local unprivileged users cannot read your clipboard history or cached images.

3. **Password Manager Secret Protection**:
   - Klipora automatically respects standard desktop password manager hints:
     - `x-kde-passwordManagerHint = "secret"`
     - `application/x-vnd.passwordmanager-hint`
     - `application/x-keepassxc-selection`
   - Clipboard items bearing these MIME flags (e.g. copied from Bitwarden, 1Password, KeePassXC) are discarded immediately and never written to disk or shown in the history.

4. **IPC / D-Bus Hardening**:
   - The D-Bus picker service operates on the local session bus (`org.gnome.Klipora`).
   - All IPC input is validated, bounded, and sanitized against denial-of-service payloads.
   - Copying items by ID queries the database directly by primary key, without unbounded queries or memory exhaustion.

5. **Image Processing Defenses**:
   - Image dimensions and total pixel counts are capped (`MAX_TOTAL_PIXELS = 16,777,216`) to protect against image decompression bombs and out-of-memory denial of service.

6. **Process & Concurrency Protection**:
   - Kernel-level advisory locking (`fcntl.flock(LOCK_EX | LOCK_NB)`) prevents concurrent database corruption across multiple app instances or session races.
   - Lock files are created with strict permissions `0600` (`-rw-------`) and automatically released by the operating system kernel upon process termination or crash.
