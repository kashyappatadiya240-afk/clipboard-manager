# Contributing to Klipora

Thank you for your interest in contributing to Klipora! We welcome bug reports, feature suggestions, documentation enhancements, and pull requests.

---

## Code of Conduct

Please be respectful, collaborative, and constructive when participating in discussions and submitting contributions.

---

## Development Setup

### 1. Prerequisites (Ubuntu / Debian)

Ensure the required system development headers and tools are installed:

```bash
sudo apt-get update
sudo apt-get install -y \
  python3 \
  python3-pip \
  python3-venv \
  python3-gi \
  python3-gi-cairo \
  gir1.2-gtk-4.0 \
  gir1.2-adw-1 \
  libcairo2-dev \
  libgirepository1.0-dev \
  xvfb
```

### 2. Set Up Virtual Environment

```bash
git clone https://github.com/kashyappatadiya240-afk/clipboard-manager.git
cd clipboard-manager

# Create a virtual environment inheriting system site-packages (required for PyGObject system bindings)
python3 -m venv --system-site-packages .venv
source .venv/bin/activate

# Install Python requirements and dev dependencies
pip install -r requirements.txt
pip install pytest ruff bandit pip-audit
```

---

## Running the Application Locally

You can launch Klipora directly from the root of the repository:

```bash
source .venv/bin/activate
python3 app.py
```

To run in debug mode with verbose logging:

```bash
python3 app.py --debug
```

---

## Running Tests & Quality Checks

Before submitting a pull request, ensure all tests and quality checks pass locally.

### 1. Unit Tests

Run the full automated test suite using `pytest`:

```bash
pytest -v
```

*(Note: tests run headless and interact safely with temporary databases and fixtures).*

### 2. Static Analysis & Linting

Verify code quality with `ruff`:

```bash
ruff check .
```

### 3. Security AST Audit

Verify no security anti-patterns exist using `bandit`:

```bash
bandit -r app.py clipboard/ ui/ config/ packaging/
```

### 4. Dependency Vulnerability Audit

Check dependencies against known CVE databases using `pip-audit`:

```bash
pip-audit --local
```

### 5. Packaging Verification

Ensure the Debian package builds cleanly:

```bash
python3 packaging/build_deb.py
```

---

## Pull Request Guidelines

1. **Create a branch**: Fork the repository and create a feature branch (`git checkout -b feature/my-feature`).
2. **Follow style**: Write clear, idiomatic Python. Respect existing project architecture (separate UI, clipboard logic, database, and background daemon services).
3. **Preserve privacy**: Always ensure file permissions remain locked to `0700`/`0600` and never commit private clipboard data, credentials, or personal paths.
4. **Add tests**: When fixing a bug or adding a feature, add corresponding regression test cases in `tests/test_clipboard.py`.
5. **Keep commits focused**: Use clear, conventional commit messages (e.g. `fix(db): ensure correct item lookup by id`).
