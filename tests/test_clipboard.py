import hashlib
import io
import pathlib
import sqlite3
import tempfile

from PIL import Image

from clipboard.database import ClipboardDatabase, DatabaseLockError
from clipboard.picker_service import PickerDBusService
from clipboard.screenshot_monitor import ScreenshotMonitor


def test_database_image_hash_and_created_at():
    with tempfile.TemporaryDirectory() as tmp_dir:
        db_path = pathlib.Path(tmp_dir) / "test.db"
        db = ClipboardDatabase(db_path=db_path)
        db.initialize()

        img_bytes = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDRtest"
        img_hash = hashlib.sha256(img_bytes).hexdigest()

        assert not db.has_image_hash(img_hash)

        custom_time = "2026-10-16T10:00:00+00:00"
        item = db.add_image_item(
            png_data=img_bytes,
            image_hash=img_hash,
            is_pinned=False,
            created_at=custom_time,
        )

        assert item is not None
        assert item.created_at == custom_time
        assert db.has_image_hash(img_hash)
        assert (pathlib.Path(item.image_path)).exists()


def test_screenshot_monitor_scan_and_deduplication():
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = pathlib.Path(tmp_dir)
        db_path = tmp_path / "test.db"
        sc_dir = tmp_path / "Screenshots"
        sc_dir.mkdir()

        db = ClipboardDatabase(db_path=db_path)
        db.initialize()

        # Create two screenshot files
        img1 = Image.new("RGB", (64, 64), color=(255, 0, 0))
        img1.save(sc_dir / "Screenshot1.png", format="PNG")

        img2 = Image.new("RGB", (64, 64), color=(0, 0, 255))
        img2.save(sc_dir / "Screenshot2.png", format="PNG")

        captured_items = []
        monitor = ScreenshotMonitor(
            database=db,
            on_new_item=lambda it: captured_items.append(it),
            screenshots_dir=sc_dir,
        )

        imported = monitor.scan_recent_screenshots(max_files=10)
        assert imported == 2
        assert len(db.get_items()) == 2

        # Second scan should import 0 (deduplication)
        imported_again = monitor.scan_recent_screenshots(max_files=10)
        assert imported_again == 0


def test_picker_service_store_text():
    with tempfile.TemporaryDirectory() as tmp_dir:
        db_path = pathlib.Path(tmp_dir) / "test.db"
        db = ClipboardDatabase(db_path=db_path)
        db.initialize()

        captured = []
        service = PickerDBusService(database=db)

        # Mock on_new_item
        class DummyMonitor:
            def on_new_item(self, it):
                captured.append(it)
        service.monitor = DummyMonitor()

        res = service.store_text("Hello from GNOME Shell!")
        assert res is True
        items = db.get_items()
        assert len(items) == 1
        assert items[0].content == "Hello from GNOME Shell!"

        # Duplicate text should not create a new record
        res_dup = service.store_text("Hello from GNOME Shell!")
        assert res_dup is True
        assert len(db.get_items()) == 1


def test_image_pixel_hash_deduplication():
    from clipboard.image_utils import compute_image_pixel_hash

    # Create an image and save it twice with different compressions
    img = Image.new("RGBA", (100, 100), color=(123, 45, 67, 255))

    buf1 = io.BytesIO()
    img.save(buf1, format="PNG", compress_level=1)
    bytes1 = buf1.getvalue()

    buf2 = io.BytesIO()
    img.save(buf2, format="PNG", compress_level=9)
    bytes2 = buf2.getvalue()

    # Compressed file bytes differ
    assert bytes1 != bytes2
    assert hashlib.sha256(bytes1).hexdigest() != hashlib.sha256(bytes2).hexdigest()

    # But pixel hashes match identically
    hash1 = compute_image_pixel_hash(bytes1)
    hash2 = compute_image_pixel_hash(bytes2)
    assert hash1 == hash2

    # Database refuses to insert duplicate
    with tempfile.TemporaryDirectory() as tmp_dir:
        db_path = pathlib.Path(tmp_dir) / "test.db"
        db = ClipboardDatabase(db_path=db_path)
        db.initialize()

        item1 = db.add_image_item(bytes1, hash1)
        assert item1 is not None

        item2 = db.add_image_item(bytes2, hash2)
        assert item2 is None
        assert len(db.get_items()) == 1


def test_deleted_hashes_and_clear_history():
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = pathlib.Path(tmp_dir)
        db_path = tmp_path / "test.db"
        sc_dir = tmp_path / "Screenshots"
        sc_dir.mkdir()

        db = ClipboardDatabase(db_path=db_path)
        db.initialize()

        # Create screenshot
        img = Image.new("RGB", (64, 64), color=(50, 100, 150))
        sc_file = sc_dir / "Screenshot_test.png"
        img.save(sc_file, format="PNG")

        monitor = ScreenshotMonitor(database=db, screenshots_dir=sc_dir)
        # Scan and import
        imported = monitor.scan_recent_screenshots(max_files=10)
        assert imported == 1
        items = db.get_items()
        assert len(items) == 1
        img_item = items[0]

        # User deletes this item
        assert db.delete_item(img_item.id)
        assert len(db.get_items()) == 0
        assert db.is_deleted_hash(img_item.image_hash)

        # Monitor scans again (e.g. simulated reboot)
        imported_after_delete = monitor.scan_recent_screenshots(max_files=10)
        assert imported_after_delete == 0
        assert len(db.get_items()) == 0

        # Now test clear_history
        img2 = Image.new("RGB", (64, 64), color=(200, 10, 10))
        sc_file2 = sc_dir / "Screenshot_test2.png"
        img2.save(sc_file2, format="PNG")

        # Let's import sc_file2
        monitor.database.set_setting("last_screenshot_scan_time", "0")
        imported2 = monitor.scan_recent_screenshots(max_files=10)
        assert imported2 == 1
        assert len(db.get_items()) == 1

        # Clear history
        db.clear_history()
        assert len(db.get_items()) == 0

        # Scan after clear history - should not re-import!
        imported3 = monitor.scan_recent_screenshots(max_files=10)
        assert imported3 == 0
        assert len(db.get_items()) == 0


def test_clipboard_window_performance_and_filtering():
    import gi
    gi.require_version("Gtk", "4.0")
    gi.require_version("Adw", "1")
    import pytest
    from gi.repository import Adw, Gdk, Gtk

    Gtk.init_check()
    if Gdk.Display.get_default() is None:
        pytest.skip("Gtk display initialization failed (headless environment without DISPLAY/Wayland)")

    from ui.window import ClipboardWindow

    app = Adw.Application(application_id="com.kashyap.Klipora.Test")
    with tempfile.TemporaryDirectory() as tmp_dir:
        db_path = pathlib.Path(tmp_dir) / "test.db"
        db = ClipboardDatabase(db_path=db_path)
        db.initialize()

        item1 = db.add_item("First text clip")
        item2 = db.add_item("Second clip with python code")
        db.add_item("Third clip")

        win = ClipboardWindow(application=app, database=db)

        # Check rows were created
        assert len(win._rows) == 3
        row1_inst = win._rows[item1.id]

        # Apply filter
        win.apply_filter("python")
        assert win._current_query == "python"
        assert win.stack.get_visible_child_name() == "history"
        # Row instance MUST be preserved (zero recreation)
        assert win._rows[item1.id] is row1_inst

        # Pin item 1
        win.toggle_pin_item(item1)
        assert item1.is_pinned is True
        assert win._rows[item1.id] is row1_inst

        # Clear filter
        win.apply_filter("")
        assert win.stack.get_visible_child_name() == "history"

        # Filter with no match
        win.apply_filter("nonexistent_pattern_xyz")
        assert win.stack.get_visible_child_name() == "no_results"

        # Delete item
        win.delete_item(item2)
        assert item2.id not in win._rows
        assert len(win._rows) == 2


def test_database_permissions_hardening():
    with tempfile.TemporaryDirectory() as tmp_dir:
        db_path = pathlib.Path(tmp_dir) / "sub" / "test.db"
        db = ClipboardDatabase(db_path=db_path)
        db.initialize()

        # Check directory permissions (0700)
        parent_mode = db.db_path.parent.stat().st_mode & 0o777
        assert parent_mode == 0o700

        images_mode = db.images_dir.stat().st_mode & 0o777
        assert images_mode == 0o700

        # Check DB file permissions (0600)
        db_mode = db.db_path.stat().st_mode & 0o777
        assert db_mode == 0o600

        # Add image and check image file permission (0600)
        img_item = db.add_image_item(b"\x89PNG\r\n\x1a\nfake", "fakehash123")
        assert img_item is not None
        img_file_mode = pathlib.Path(img_item.image_path).stat().st_mode & 0o777
        assert img_file_mode == 0o600


def test_database_get_item_by_id():
    with tempfile.TemporaryDirectory() as tmp_dir:
        db_path = pathlib.Path(tmp_dir) / "test.db"
        db = ClipboardDatabase(db_path=db_path)
        db.initialize()

        item = db.add_item("Test item for ID retrieval")
        assert item is not None

        retrieved = db.get_item_by_id(item.id)
        assert retrieved is not None
        assert retrieved.id == item.id
        assert retrieved.content == "Test item for ID retrieval"

        # Non-existent ID returns None
        assert db.get_item_by_id(99999) is None


def test_picker_service_copy_item_by_id_and_length_limit():
    with tempfile.TemporaryDirectory() as tmp_dir:
        db_path = pathlib.Path(tmp_dir) / "test.db"
        db = ClipboardDatabase(db_path=db_path)
        db.initialize()

        # Insert 105 items
        for i in range(105):
            db.add_item(f"Item #{i}")

        oldest_item = db.get_items(limit=105)[-1]
        assert oldest_item is not None

        copied = []
        class DummyMonitor:
            def copy_text(self, text):
                copied.append(text)

        service = PickerDBusService(database=db, monitor=DummyMonitor())

        # Copy oldest item (which would be beyond limit=100 in previous code)
        success = service.copy_item(str(oldest_item.id))
        assert success is True
        assert len(copied) == 1
        assert copied[0] == oldest_item.content

        # Test store_text length limit
        oversized_text = "A" * (PickerDBusService.MAX_STORE_TEXT_LENGTH + 10)
        assert service.store_text(oversized_text) is False


def test_password_manager_hint_suppression_and_normal_capture():
    from clipboard.monitor import ClipboardMonitor

    with tempfile.TemporaryDirectory() as tmp_dir:
        db = ClipboardDatabase(db_path=pathlib.Path(tmp_dir) / "test.db")
        db.initialize()

        monitor = ClipboardMonitor(database=db)

        class MockFormats:
            def __init__(self, mime_types):
                self._mimes = mime_types

            def get_mime_types(self):
                return self._mimes

            def contain_gtype(self, gtype):
                return False

        class MockClipboard:
            def __init__(self, mime_types):
                self._formats = MockFormats(mime_types)
                self.read_text_called = False
                self.read_texture_called = False

            def get_formats(self):
                return self._formats

            def read_text_async(self, cancellable, callback):
                self.read_text_called = True

            def read_texture_async(self, cancellable, callback):
                self.read_texture_called = True

        # 1. Test KDE / KeePassXC / Bitwarden sensitive hint suppression
        for sensitive_mime in [
            "x-kde-passwordManagerHint",
            "X-KDE-PasswordManagerHint",
            "application/x-vnd.passwordmanager-hint",
            "application/x-keepassxc-selection",
            "application/x-vnd.passwordmanager-hint; charset=utf-8",
        ]:
            mock_cb = MockClipboard(["text/plain", sensitive_mime])
            monitor._clipboard = mock_cb
            monitor._is_reading = False
            monitor.check_clipboard()

            assert not mock_cb.read_text_called, f"Failed to suppress sensitive MIME hint: {sensitive_mime}"
            assert not mock_cb.read_texture_called
            assert len(db.get_items()) == 0

        # 2. Test ordinary text clipboard is permitted and read
        normal_cb = MockClipboard(["text/plain", "text/plain;charset=utf-8", "UTF8_STRING"])
        monitor._clipboard = normal_cb
        monitor._is_reading = False
        monitor.check_clipboard()

        assert normal_cb.read_text_called is True


def test_existing_database_and_images_permission_tightening():
    with tempfile.TemporaryDirectory() as tmp_dir:
        base_dir = pathlib.Path(tmp_dir) / "legacy_klipora"
        base_dir.mkdir(mode=0o755)
        images_dir = base_dir / "images"
        images_dir.mkdir(mode=0o755)

        db_file = base_dir / "clipboard.db"
        # Initialize a real SQLite database first and add an image item
        init_db = ClipboardDatabase(db_path=db_file)
        init_db.initialize()
        img_item = init_db.add_image_item(b"\x89PNG\r\n\x1a\nfake", "fakehash123")
        assert img_item is not None
        img_file = pathlib.Path(img_item.image_path)
        init_db.close()

        # Intentionally loosen permissions to simulate legacy insecure state
        base_dir.chmod(0o755)
        images_dir.chmod(0o755)
        db_file.chmod(0o644)
        img_file.chmod(0o644)

        # Verify initial loose modes
        assert (base_dir.stat().st_mode & 0o777) == 0o755
        assert (images_dir.stat().st_mode & 0o777) == 0o755
        assert (db_file.stat().st_mode & 0o777) == 0o644
        assert (img_file.stat().st_mode & 0o777) == 0o644

        # Reopen database through ClipboardDatabase
        db = ClipboardDatabase(db_path=db_file)
        db.initialize()

        # Check tightened permissions
        assert (base_dir.stat().st_mode & 0o777) == 0o700
        assert (images_dir.stat().st_mode & 0o777) == 0o700
        assert (db_file.stat().st_mode & 0o777) == 0o600
        assert (img_file.stat().st_mode & 0o777) == 0o600

        # Verify SQLite integrity check passes
        assert db.check_integrity() is True
        db.close()


def test_database_healthy_startup_and_integrity():
    with tempfile.TemporaryDirectory() as tmp_dir:
        db_path = pathlib.Path(tmp_dir) / "healthy.db"
        db = ClipboardDatabase(db_path=db_path)
        db.initialize()

        assert db.is_corrupted is False
        assert db.recovery_status == "healthy"
        assert db.check_integrity() is True
        db.close()


def test_database_corruption_detection_preservation_and_recovery():
    with tempfile.TemporaryDirectory() as tmp_dir:
        db_path = pathlib.Path(tmp_dir) / "corrupt_test.db"

        # 1. Create a database with data
        db1 = ClipboardDatabase(db_path=db_path)
        db1.initialize()
        db1.add_item("Salvageable text clip")
        db1.set_setting("theme", "dark")
        db1.close()

        # 2. Corrupt the database file by overwriting with invalid header
        with open(db_path, "wb") as f:
            f.write(b"CORRUPTED_SQLITE_HEADER_GARBAGE_BYTES_1234567890")

        # 3. Reopen - initialize() should detect corruption, preserve original, and recover
        db2 = ClipboardDatabase(db_path=db_path)
        db2.initialize()

        # Check that original was preserved as .corrupt.<timestamp>.db
        preserved_files = list(pathlib.Path(tmp_dir).glob("corrupt_test.corrupt.*.db"))
        assert len(preserved_files) >= 1
        assert (preserved_files[0].stat().st_mode & 0o777) == 0o600
        assert preserved_files[0].read_bytes().startswith(b"CORRUPTED_SQLITE_HEADER")

        # Check that the recovered database is healthy and has valid schema
        assert db2.check_integrity() is True
        assert db2.is_corrupted is False
        assert db2.recovery_status == "recovered"
        assert (db_path.stat().st_mode & 0o777) == 0o600

        # Normal operations work on recovered database
        new_item = db2.add_item("Post recovery clip")
        assert new_item is not None
        assert new_item.content == "Post recovery clip"
        db2.close()


def test_database_corruption_blocks_writes():
    with tempfile.TemporaryDirectory() as tmp_dir:
        db_path = pathlib.Path(tmp_dir) / "blocked_test.db"
        db = ClipboardDatabase(db_path=db_path)
        db.initialize()

        # Artificially mark database as corrupted
        db.is_corrupted = True

        # All write operations must be safely blocked
        assert db.add_item("Should fail") is None
        assert db.add_image_item(b"\x89PNG\r\n\x1a\nfake", "fakehash") is None
        assert db.pin_item(1) is False
        assert db.unpin_item(1) is False
        assert db.toggle_pin(1) is None
        assert db.delete_item(1) is False
        assert db.clear_history() == 0

        db.close()


def test_database_sidecar_preservation():
    with tempfile.TemporaryDirectory() as tmp_dir:
        db_path = pathlib.Path(tmp_dir) / "sidecar_test.db"
        db_path.write_bytes(b"MALFORMED_DB")

        # Create dummy sidecar files
        wal_file = pathlib.Path(f"{db_path}-wal")
        shm_file = pathlib.Path(f"{db_path}-shm")
        journal_file = pathlib.Path(f"{db_path}-journal")
        wal_file.write_bytes(b"DUMMY_WAL_DATA")
        shm_file.write_bytes(b"DUMMY_SHM_DATA")
        journal_file.write_bytes(b"DUMMY_JOURNAL_DATA")

        db = ClipboardDatabase(db_path=db_path)
        db.initialize()

        # Verify sidecars were preserved alongside the corrupted database backup
        backup_wals = list(pathlib.Path(tmp_dir).glob("sidecar_test.corrupt.*.db-wal"))
        backup_shms = list(pathlib.Path(tmp_dir).glob("sidecar_test.corrupt.*.db-shm"))
        backup_journals = list(pathlib.Path(tmp_dir).glob("sidecar_test.corrupt.*.db-journal"))

        assert len(backup_wals) >= 1
        assert len(backup_shms) >= 1
        assert len(backup_journals) >= 1
        assert backup_wals[0].read_bytes() == b"DUMMY_WAL_DATA"

        db.close()


def test_database_repeated_startup_after_recovery():
    with tempfile.TemporaryDirectory() as tmp_dir:
        db_path = pathlib.Path(tmp_dir) / "restart_test.db"
        with open(db_path, "wb") as f:
            f.write(b"CORRUPTED_BYTES")

        # First startup recovers
        db1 = ClipboardDatabase(db_path=db_path)
        db1.initialize()
        assert db1.recovery_status == "recovered"
        db1.close()

        # Second startup connects to the recovered database normally
        db2 = ClipboardDatabase(db_path=db_path)
        db2.initialize()
        assert db2.is_corrupted is False
        assert db2.recovery_status == "healthy"
        assert db2.check_integrity() is True
        db2.close()


def test_sqlite_corruption_case_a_invalid_header():
    """Case A: Invalid SQLite header detection, preservation, and replacement."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        db_path = pathlib.Path(tmp_dir) / "case_a.db"
        db_path.write_bytes(b"INVALID_HEADER_GARBAGE_BYTES_NOT_SQLITE3")

        db = ClipboardDatabase(db_path=db_path)
        db.initialize()

        assert db.is_corrupted is False
        assert db.recovery_status == "recovered"
        assert db.check_integrity() is True

        # Verify quarantine copy
        quarantine_files = list(pathlib.Path(tmp_dir).glob("case_a.corrupt.*.db"))
        assert len(quarantine_files) == 1
        assert (quarantine_files[0].stat().st_mode & 0o777) == 0o600
        assert quarantine_files[0].read_bytes() == b"INVALID_HEADER_GARBAGE_BYTES_NOT_SQLITE3"

        # Verify new writes succeed
        item = db.add_item("Post recovery clip")
        assert item is not None
        assert item.content == "Post recovery clip"
        db.close()


def test_sqlite_corruption_case_b_partially_recoverable():
    """Case B: Salvage readable rows, timestamps, image references, and settings from a database with malformed btree pages."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        db_path = pathlib.Path(tmp_dir) / "case_b.db"
        db1 = ClipboardDatabase(db_path=db_path)
        db1.initialize()
        for i in range(10):
            db1.add_item(f"Historical Clip {i}")

        fake_png = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15c4\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
        orig_img = db1.add_image_item(fake_png, "historical_hash_123")
        assert orig_img is not None
        orig_img_time = orig_img.created_at

        db1.set_setting("sync_mode", "local_only")
        db1.close()

        # Corrupt page 2 (offset 8192) to break page integrity while keeping clipboard_items readable
        with open(db_path, "r+b") as f:
            f.seek(8192)
            f.write(b"\x00" * 128)

        db2 = ClipboardDatabase(db_path=db_path)
        db2.initialize()

        assert db2.is_corrupted is False
        assert db2.recovery_status == "recovered"
        assert db2.check_integrity() is True

        # Check preserved quarantine copy exists
        quarantine_files = list(pathlib.Path(tmp_dir).glob("case_b.corrupt.*.db"))
        assert len(quarantine_files) == 1
        assert (quarantine_files[0].stat().st_mode & 0o777) == 0o600

        # Verify historical salvaged data
        items = db2.get_items()
        item_contents = [it.content for it in items if it.content]
        assert "Historical Clip 0" in item_contents
        assert "Historical Clip 9" in item_contents
        assert db2.get_setting("sync_mode") == "local_only"

        # Verify salvaged image item, timestamp, and image references
        img_items = [it for it in items if it.content_type == "image"]
        assert len(img_items) == 1
        assert img_items[0].image_hash == "historical_hash_123"
        assert img_items[0].created_at == orig_img_time
        assert img_items[0].image_path is not None
        assert pathlib.Path(img_items[0].image_path).exists()

        # Verify distinct subsequent writes after recovery
        new_item = db2.add_item("Subsequent New Entry")
        assert new_item is not None
        assert db2.get_items()[0].content == "Subsequent New Entry"
        db2.close()


def test_sqlite_corruption_candidate_write_failure_preserves_quarantine():
    """Verify that when candidate validation/activation fails, quarantined original and sidecars are not destroyed."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        db_path = pathlib.Path(tmp_dir) / "candidate_fail.db"
        db = ClipboardDatabase(db_path=db_path)
        db.initialize()
        db.add_item("Critical user history item")
        db.close()

        # Overwrite with corrupt header
        db_path.write_bytes(b"CORRUPTED_CANDIDATE_FAIL_TEST")

        # Create dummy sidecar
        wal_file = pathlib.Path(f"{db_path}-wal")
        wal_file.write_bytes(b"CRITICAL_WAL_DATA")

        # Instantiate DB and simulate a failure in candidate validation
        db_fail = ClipboardDatabase(db_path=db_path)

        import unittest.mock
        # Mock sqlite3.connect in cand_conn creation to raise an error during candidate DB build
        orig_connect = sqlite3.connect
        def mock_connect(database, *args, **kwargs):
            if "recovery_tmp" in str(database):
                raise sqlite3.OperationalError("Simulated candidate disk full or write failure")
            return orig_connect(database, *args, **kwargs)

        with unittest.mock.patch("sqlite3.connect", side_effect=mock_connect):
            recovered = db_fail._quarantine_and_recover()
            assert recovered is False
            assert db_fail.is_corrupted is True
            assert db_fail.recovery_status == "recovery_failed"

        # Quarantined original and sidecar must still be preserved and not destroyed
        preserved_dbs = list(pathlib.Path(tmp_dir).glob("candidate_fail.corrupt.*.db"))
        preserved_wals = list(pathlib.Path(tmp_dir).glob("candidate_fail.corrupt.*.db-wal"))
        assert len(preserved_dbs) >= 1
        assert len(preserved_wals) >= 1
        assert preserved_dbs[0].read_bytes() == b"CORRUPTED_CANDIDATE_FAIL_TEST"
        assert preserved_wals[0].read_bytes() == b"CRITICAL_WAL_DATA"

        # Writes must be blocked
        assert db_fail.add_item("New clip") is None


def test_sqlite_corruption_case_c_active_wal_preservation():
    """Case C: Preservation of database and active WAL/SHM sidecars during recovery."""
    import sqlite3
    with tempfile.TemporaryDirectory() as tmp_dir:
        db_path = pathlib.Path(tmp_dir) / "case_c.db"
        conn = sqlite3.connect(str(db_path))
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("CREATE TABLE test (id INTEGER PRIMARY KEY, msg TEXT);")
        conn.execute("INSERT INTO test (msg) VALUES ('wal frame text');")
        conn.commit()
        conn.close()

        # Ensure sidecar files exist
        wal_file = pathlib.Path(f"{db_path}-wal")
        shm_file = pathlib.Path(f"{db_path}-shm")
        if not wal_file.exists():
            wal_file.write_bytes(b"DUMMY_WAL_BYTES")
        if not shm_file.exists():
            shm_file.write_bytes(b"DUMMY_SHM_BYTES")

        # Corrupt database header
        with open(db_path, "r+b") as f:
            f.seek(0)
            f.write(b"CORRUPTED_WAL_HEAD")

        db = ClipboardDatabase(db_path=db_path)
        db.initialize()

        assert db.recovery_status == "recovered"
        quarantine_wals = list(pathlib.Path(tmp_dir).glob("case_c.corrupt.*.db-wal"))
        quarantine_shms = list(pathlib.Path(tmp_dir).glob("case_c.corrupt.*.db-shm"))
        assert len(quarantine_wals) >= 1
        assert len(quarantine_shms) >= 1
        assert (quarantine_wals[0].stat().st_mode & 0o777) == 0o600
        assert (quarantine_shms[0].stat().st_mode & 0o777) == 0o600
        db.close()


def test_sqlite_corruption_case_d_recovery_failure_handling():
    """Case D: Recovery failure handling when quarantine directory cannot be written."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        readonly_dir = pathlib.Path(tmp_dir) / "readonly"
        readonly_dir.mkdir(parents=True, exist_ok=True)
        db_path = readonly_dir / "case_d.db"
        db_path.write_bytes(b"CORRUPTED_HEADER_FAIL_TEST")

        # Make directory read-only so quarantine backup cannot be created
        readonly_dir.chmod(0o500)
        try:
            db = ClipboardDatabase(db_path=db_path)
            # Recovery should safely abort without overwriting the source
            assert db._quarantine_and_recover() is False
            assert db.is_corrupted is True
            assert db.recovery_status == "quarantine_failed"
            # Original corrupted copy must remain intact
            assert db_path.read_bytes() == b"CORRUPTED_HEADER_FAIL_TEST"
            # Writes must be blocked
            assert db.add_item("blocked item") is None
        finally:
            readonly_dir.chmod(0o700)


def test_sqlite_corruption_case_e_permissions_and_privacy():
    """Case E: Verification of restrictive permissions across database, quarantine, and images."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        db_path = pathlib.Path(tmp_dir) / "sub" / "perms.db"
        db = ClipboardDatabase(db_path=db_path)
        db.initialize()

        # Database directory: 0700, Database file: 0600
        assert (db_path.parent.stat().st_mode & 0o777) == 0o700
        assert (db_path.stat().st_mode & 0o777) == 0o600

        # Images directory: 0700
        assert (db.images_dir.stat().st_mode & 0o777) == 0o700

        # Save an image and verify 0600
        fake_png = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15c4\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
        img_item = db.add_image_item(fake_png, "fakeimg")
        assert img_item is not None
        assert img_item.image_path is not None
        assert (pathlib.Path(img_item.image_path).stat().st_mode & 0o777) == 0o600

        db.close()


def test_text_duplicate_prevention_and_deduplication():
    with tempfile.TemporaryDirectory() as tmp_dir:
        db_path = pathlib.Path(tmp_dir) / "test_dedup.db"
        db = ClipboardDatabase(db_path=db_path)
        db.initialize()

        # 1. Adding text
        item1 = db.add_item("integrations list")
        assert item1 is not None
        assert len(db.get_items()) == 1

        # 2. Consecutive duplicate: add_item returns None and does not create second row
        item2 = db.add_item("integrations list")
        assert item2 is None
        assert len(db.get_items()) == 1

        # 3. Add a different item
        item3 = db.add_item("another clip")
        assert item3 is not None
        assert len(db.get_items()) == 2
        items = db.get_items()
        assert items[0].content == "another clip"
        assert items[1].content == "integrations list"

        # 4. Re-copying earlier text: replaces older instance, moves to top, maintains count = 2
        item4 = db.add_item("integrations list")
        assert item4 is not None
        items = db.get_items()
        assert len(items) == 2
        assert items[0].content == "integrations list"
        assert items[1].content == "another clip"

        # 5. Pinned item: if an item is pinned, attempting to add it again avoids duplicates
        db.pin_item(items[0].id)
        assert items[0].content == "integrations list"
        dup_pinned = db.add_item("integrations list")
        assert dup_pinned is None
        assert len(db.get_items()) == 2

        # 6. deduplicate_text on startup: clean up any legacy duplicates
        with db._conn:
            # Manually inject duplicate rows
            db._conn.execute(
                "INSERT INTO clipboard_items (content, content_type, created_at, is_pinned) VALUES (?, 'text', '2026-10-21T00:00:00Z', 0)",
                ("legacy duplicate",),
            )
            db._conn.execute(
                "INSERT INTO clipboard_items (content, content_type, created_at, is_pinned) VALUES (?, 'text', '2026-10-21T00:01:00Z', 0)",
                ("legacy duplicate",),
            )
            db._conn.execute(
                "INSERT INTO clipboard_items (content, content_type, created_at, is_pinned) VALUES (?, 'text', '2026-10-21T00:02:00Z', 0)",
                ("legacy duplicate",),
            )
        assert len([it for it in db.get_items() if it.content == "legacy duplicate"]) == 3

        removed = db.deduplicate_text()
        assert removed == 2
        assert len([it for it in db.get_items() if it.content == "legacy duplicate"]) == 1
        db.close()


def test_dual_capture_sync_store_text_and_monitor():
    import gi
    gi.require_version("GLib", "2.0")
    from gi.repository import GLib

    with tempfile.TemporaryDirectory() as tmp_dir:
        db_path = pathlib.Path(tmp_dir) / "test_dual.db"
        db = ClipboardDatabase(db_path=db_path)
        db.initialize()

        class MockMonitor:
            def __init__(self):
                self._last_content = None
                self._last_image_hash = None
                self.captured = []

            def on_new_item(self, it):
                self.captured.append(it)

        monitor = MockMonitor()
        service = PickerDBusService(database=db, monitor=monitor)

        # 1. Shell sends StoreText
        res1 = service.store_text("shared clip")
        assert res1 is True
        assert len(db.get_items()) == 1
        # Monitor's _last_content must be synchronized!
        assert monitor._last_content == "shared clip"

        # Drain GLib idle queue
        ctx = GLib.MainContext.default()
        while ctx.pending():
            ctx.iteration(False)
        assert len(monitor.captured) == 1

        # 2. Simulated subsequent or simultaneous call with same text
        res2 = service.store_text("shared clip")
        assert res2 is True
        assert len(db.get_items()) == 1
        while ctx.pending():
            ctx.iteration(False)
        assert len(monitor.captured) == 1
        db.close()


def test_image_security_valid_and_malformed_inputs():
    from clipboard.image_utils import compute_image_pixel_hash, process_image_data

    # Valid PNG image
    img = Image.new("RGBA", (100, 100), (255, 0, 0, 255))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    valid_png = buf.getvalue()

    result = process_image_data(valid_png)
    assert result is not None
    png_bytes, pixel_hash, width, height = result
    assert width == 100
    assert height == 100
    assert pixel_hash is not None
    assert compute_image_pixel_hash(valid_png) == pixel_hash

    # Valid JPEG image
    buf_jpeg = io.BytesIO()
    img.convert("RGB").save(buf_jpeg, format="JPEG")
    valid_jpeg = buf_jpeg.getvalue()
    result_jpeg = process_image_data(valid_jpeg)
    assert result_jpeg is not None
    assert result_jpeg[2] == 100

    # Malformed image inputs
    assert process_image_data(b"") is None
    assert process_image_data(b"not an image") is None
    assert process_image_data(b"\x89PNG\r\n\x1a\ncorrupt_header_bytes") is None
    assert compute_image_pixel_hash(b"corrupted_garbage_bytes") is None

    # Oversized payload exceeding MAX_IMAGE_BYTES (20MB)
    oversized_bytes = b"0" * (20 * 1024 * 1024 + 10)
    assert process_image_data(oversized_bytes) is None
    assert compute_image_pixel_hash(oversized_bytes) is None


def test_image_security_dimensions_and_unsafe_formats():
    from clipboard.image_utils import compute_image_pixel_hash, process_image_data

    # Image exceeding width limit (> 4096)
    oversized_w = Image.new("RGBA", (4097, 10), (0, 255, 0, 255))
    buf = io.BytesIO()
    oversized_w.save(buf, format="PNG")
    assert process_image_data(buf.getvalue()) is None

    # Image exceeding height limit (> 4096)
    oversized_h = Image.new("RGBA", (10, 4097), (0, 255, 0, 255))
    buf_h = io.BytesIO()
    oversized_h.save(buf_h, format="PNG")
    assert process_image_data(buf_h.getvalue()) is None

    # Supported formats: WEBP, BMP, GIF
    for fmt in ("WEBP", "BMP", "GIF"):
        test_img = Image.new("RGB", (20, 20), (128, 64, 32))
        t_buf = io.BytesIO()
        test_img.save(t_buf, format=fmt)
        res = process_image_data(t_buf.getvalue())
        assert res is not None, f"Failed on supported format: {fmt}"
        assert res[2] == 20
        assert res[3] == 20

    # Unsafe / unwhitelisted format rejection before decoders run
    # 1. PostScript / EPS
    eps_data = b"%!PS-Adobe-3.0 EPSF-3.0\n%%BoundingBox: 0 0 100 100\n"
    assert process_image_data(eps_data) is None
    assert compute_image_pixel_hash(eps_data) is None

    # 2. PDF payload
    pdf_data = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\n"
    assert process_image_data(pdf_data) is None
    assert compute_image_pixel_hash(pdf_data) is None

    # 3. TIFF payload (whitelisted out to eliminate TIFF attack surface)
    tiff_img = Image.new("RGB", (20, 20))
    t_buf = io.BytesIO()
    tiff_img.save(t_buf, format="TIFF")
    assert process_image_data(t_buf.getvalue()) is None


def test_thumbnail_security_bounds_and_protection():
    from ui.clipboard_row import get_thumbnail_texture

    with tempfile.TemporaryDirectory() as tmp_dir:
        # Non-existent file
        assert get_thumbnail_texture(str(pathlib.Path(tmp_dir) / "missing.png")) is None

        # Corrupt file on disk
        corrupt_file = pathlib.Path(tmp_dir) / "corrupt.png"
        corrupt_file.write_bytes(b"not an image file")
        assert get_thumbnail_texture(str(corrupt_file)) is None

        # Oversized file (> 20MB) on disk
        oversized_file = pathlib.Path(tmp_dir) / "oversized.png"
        with open(oversized_file, "wb") as f:
            f.seek(20 * 1024 * 1024 + 10)
            f.write(b"0")
        assert get_thumbnail_texture(str(oversized_file)) is None

        # Unsafe format file on disk (e.g. EPS / PostScript)
        eps_file = pathlib.Path(tmp_dir) / "attack.eps"
        eps_file.write_bytes(b"%!PS-Adobe-3.0 EPSF-3.0\n%%BoundingBox: 0 0 100 100\n")
        assert get_thumbnail_texture(str(eps_file)) is None

        # Valid image file
        valid_file = pathlib.Path(tmp_dir) / "valid.png"
        img = Image.new("RGBA", (64, 64), (0, 0, 255, 255))
        img.save(valid_file, format="PNG")
        texture = get_thumbnail_texture(str(valid_file))
        assert texture is not None


def test_recovery_warning_lifecycle_and_ui():
    """Verifies that unsalvaged recovery triggers a user-visible warning with the exact backup path,
    clears on presentation, and does not repeat on subsequent startups or window presentations.
    """
    import gi
    gi.require_version("Gtk", "4.0")
    gi.require_version("Adw", "1")
    from gi.repository import Adw, Gdk, Gtk

    from ui.window import ClipboardWindow

    with tempfile.TemporaryDirectory() as tmp_dir:
        db_path = pathlib.Path(tmp_dir) / "corrupt_warning_test.db"

        # 1. Populate initial data
        db = ClipboardDatabase(db_path=db_path)
        db.initialize()
        db.add_item("Pre-corruption clip")
        db.set_setting("user_key", "user_val")
        db.close()

        # 2. Corrupt page 1 so recovery creates a fresh database where prior records cannot be salvaged
        with open(db_path, "r+b") as f:
            f.seek(108)
            f.write(b"\x00\x05\x00\x06\xde\xad\xbe\xef")

        # 3. Initialize should detect corruption, preserve backup, and flag pending warning
        db2 = ClipboardDatabase(db_path=db_path)
        db2.initialize()
        assert db2.recovery_status == "recovered"

        pending_backup = db2.get_pending_recovery_warning()
        assert pending_backup is not None
        assert pathlib.Path(pending_backup).exists()
        assert "corrupt" in pending_backup

        # 4. In GTK environment, verify acknowledgement lifecycle
        Gtk.init_check()
        display = Gdk.Display.get_default()
        if display:
            app = Adw.Application(application_id="com.kashyap.Klipora.WarnTest")
            win = ClipboardWindow(application=app, database=db2)

            # A. Presentation displays the dialog but KEEPS warning pending until user acknowledgement
            win.present_history()
            assert win._recovery_dialog_open is True
            assert win._recovery_dialog is not None
            assert db2.get_pending_recovery_warning() == pending_backup

            # B. Duplicate presentation while dialog is open does not spawn another dialog or clear warning
            first_dialog = win._recovery_dialog
            win.present_history()
            assert win._recovery_dialog is first_dialog
            assert db2.get_pending_recovery_warning() == pending_backup

            # C. Non-OK responses (e.g. Escape / close / cancel) close dialog but PRESERVE the warning
            win._recovery_dialog.emit("response", "close")
            from gi.repository import GLib
            while GLib.MainContext.default().iteration(False):
                pass
            assert win._recovery_dialog_open is False
            assert win._recovery_dialog is None
            # Crucial: Warning remains pending because user did not affirmatively acknowledge
            assert db2.get_pending_recovery_warning() == pending_backup

            # Re-presenting history shows the dialog again
            win.present_history()
            assert win._recovery_dialog_open is True
            assert win._recovery_dialog is not None
            assert db2.get_pending_recovery_warning() == pending_backup

            # D. Simulating application exit before acknowledgement preserves the pending warning
            db2.close()
            db_unacknowledged = ClipboardDatabase(db_path=db_path)
            db_unacknowledged.initialize()
            assert db_unacknowledged.get_pending_recovery_warning() == pending_backup
            db_unacknowledged.close()

            # Re-open db2 and re-bind window to complete acknowledgement
            db2 = ClipboardDatabase(db_path=db_path)
            db2.initialize()
            win.database = db2

            # E. User affirmative acknowledgement ("ok") clears the warning and resets dialog state
            win._recovery_dialog.emit("response", "ok")
            while GLib.MainContext.default().iteration(False):
                pass
            assert win._recovery_dialog_open is False
            assert win._recovery_dialog is None
            assert db2.get_pending_recovery_warning() is None

            win.destroy()

        db2.close()

        # 5. Subsequent startup must NOT show repeated warning
        db3 = ClipboardDatabase(db_path=db_path)
        db3.initialize()
        assert db3.recovery_status == "healthy"
        assert db3.get_pending_recovery_warning() is None
        db3.close()


def test_recovery_warning_presentation_failure_preserves_warning():
    """Verify that if dialog presentation encounters an exception, the pending warning is preserved."""
    import unittest.mock

    from ui.window import ClipboardWindow

    with tempfile.TemporaryDirectory() as tmp_dir:
        db_path = pathlib.Path(tmp_dir) / "pres_fail.db"
        db = ClipboardDatabase(db_path=db_path)
        db.initialize()
        db.set_setting("pending_recovery_warning", "/tmp/preserved_test.db")
        assert db.get_pending_recovery_warning() == "/tmp/preserved_test.db"

        class DummyWindow:
            def __init__(self, database):
                self.database = database
                self._recovery_dialog_open = False
                self._recovery_dialog = None

            def show_toast(self, msg):
                pass

        win = DummyWindow(db)
        with unittest.mock.patch("gi.repository.Adw.AlertDialog", side_effect=RuntimeError("Display server disconnected")):
            ClipboardWindow._check_pending_recovery_warning(win)

        # Warning must remain pending in SQLite and dialog flag must reset to False
        assert db.get_pending_recovery_warning() == "/tmp/preserved_test.db"
        assert win._recovery_dialog_open is False
        db.close()


def test_recovery_warning_messagedialog_fallback_path():
    """Verify that older Libadwaita versions using Adw.MessageDialog function correctly."""
    import unittest.mock

    from gi.repository import Adw, GLib, Gtk

    from ui.window import ClipboardWindow

    Gtk.init_check()
    with tempfile.TemporaryDirectory() as tmp_dir:
        db_path = pathlib.Path(tmp_dir) / "msg_dlg.db"
        db = ClipboardDatabase(db_path=db_path)
        db.initialize()
        db.set_setting("pending_recovery_warning", "/tmp/backup.db")

        app = Adw.Application(application_id="com.kashyap.Klipora.MsgDlgTest")
        win = ClipboardWindow(application=app, database=db)

        # Simulate older Libadwaita environment without Adw.AlertDialog
        with unittest.mock.patch.object(Adw, "AlertDialog", create=True, new=None):
            win._check_pending_recovery_warning()
            assert win._recovery_dialog_open is True
            assert isinstance(win._recovery_dialog, Adw.MessageDialog)

            # Close/cancel preserves warning
            win._recovery_dialog.emit("response", "close")
            while GLib.MainContext.default().iteration(False):
                pass
            assert win._recovery_dialog_open is False
            assert db.get_pending_recovery_warning() == "/tmp/backup.db"

            # Re-check and acknowledge
            win._check_pending_recovery_warning()
            assert win._recovery_dialog_open is True
            win._recovery_dialog.emit("response", "ok")
            while GLib.MainContext.default().iteration(False):
                pass
            assert win._recovery_dialog_open is False
            assert db.get_pending_recovery_warning() is None

        win.destroy()
        db.close()


def test_database_advisory_lock_mutual_exclusion():
    """Verify kernel-level advisory lock prevents concurrent ClipboardDatabase instances."""
    import pytest

    with tempfile.TemporaryDirectory() as tmp_dir:
        db_path = pathlib.Path(tmp_dir) / "lock_test.db"
        lock_path = db_path.parent / f"{db_path.name}.lock"

        db1 = ClipboardDatabase(db_path=db_path)
        db1.initialize()

        assert lock_path.exists()
        assert (lock_path.stat().st_mode & 0o777) == 0o600
        lock_text = lock_path.read_text(encoding="utf-8")
        assert "pid=" in lock_text
        assert "time=" in lock_text
        assert str(db_path) in lock_text

        # Second instance must fail to acquire lock
        db2 = ClipboardDatabase(db_path=db_path)
        with pytest.raises(DatabaseLockError) as exc_info:
            db2.initialize()
        assert "Another instance of Klipora is currently accessing" in str(exc_info.value)

        # Releasing db1 enables db2 to acquire lock
        db1.close()

        db2.initialize()
        assert db2.check_integrity() is True
        db2.close()


def test_database_stale_lock_process_recovery():
    """Verify that a lock held by a dead process is automatically reclaimed via flock."""
    import subprocess
    import sys

    with tempfile.TemporaryDirectory() as tmp_dir:
        db_path = pathlib.Path(tmp_dir) / "stale_lock_test.db"
        lock_path = db_path.parent / f"{db_path.name}.lock"

        # Spawn child process that opens db, writes lock, and exits abruptly
        code = (
            "from clipboard.database import ClipboardDatabase\n"
            f"import pathlib\n"
            f"db = ClipboardDatabase(pathlib.Path('{db_path}'))\n"
            "db.initialize()\n"
        )
        proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
        assert proc.returncode == 0
        assert lock_path.exists()

        # Child process exited, OS released flock automatically. New instance must succeed.
        db = ClipboardDatabase(db_path=db_path)
        db.initialize()
        assert db.check_integrity() is True
        db.close()


def test_database_quarantine_collision_resistance():
    """Verify that quarantine backup creation avoids collisions if timestamped file exists."""
    try:
        from datetime import UTC, datetime
    except ImportError:
        from datetime import datetime, timezone
        UTC = timezone.utc

    with tempfile.TemporaryDirectory() as tmp_dir:
        db_path = pathlib.Path(tmp_dir) / "collision_test.db"

        # 1. Create a healthy db with an item
        db = ClipboardDatabase(db_path=db_path)
        db.initialize()
        db.add_item("Pre-collision item")
        db.close()

        # 2. Corrupt header
        with open(db_path, "wb") as f:
            f.write(b"CORRUPTED_HEADER_BYTES_1234567890")

        # 3. Pre-create collision files for the current timestamp
        ts = datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
        base_name = f"{db_path.stem}.corrupt.{ts}"
        collision0 = db_path.parent / f"{base_name}{db_path.suffix}"
        collision0.write_text("Existing collision 0")
        collision1 = db_path.parent / f"{base_name}_1{db_path.suffix}"
        collision1.write_text("Existing collision 1")

        # 4. Initialize to trigger recovery
        db_rec = ClipboardDatabase(db_path=db_path)
        db_rec.initialize()
        assert db_rec.recovery_status == "recovered"

        # 5. Verify pre-existing files are untouched and new file got unique name (_2)
        assert collision0.read_text() == "Existing collision 0"
        assert collision1.read_text() == "Existing collision 1"
        quarantined = list(db_path.parent.glob(f"{base_name}_2*"))
        assert len(quarantined) >= 1
        assert quarantined[0].read_bytes().startswith(b"CORRUPTED_HEADER")

        db_rec.close()


def test_database_partial_loss_recovery_warning():
    """Verify that row-level errors during recovery trigger pending_recovery_warning."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        db_path = pathlib.Path(tmp_dir) / "partial_loss_test.db"

        # 1. Create valid db with items
        db = ClipboardDatabase(db_path=db_path)
        db.initialize()
        db.add_item("Salvage item 1")
        db.add_item("Salvage item 2")
        db.close()

        # 2. Corrupt page 2 (offset 8192) while keeping SQLite header intact
        with open(db_path, "r+b") as f:
            f.seek(8192)
            f.write(b"\x00" * 256)

        # 3. Simulate row error during recovery by wrapping connect
        import unittest.mock
        orig_connect = sqlite3.connect
        call_count = 0

        class FlakyConn:
            def __init__(self, real_conn):
                self._real = real_conn

            @property
            def row_factory(self):
                return self._real.row_factory

            @row_factory.setter
            def row_factory(self, val):
                self._real.row_factory = val

            def __enter__(self):
                self._real.__enter__()
                return self

            def __exit__(self, *args):
                return self._real.__exit__(*args)

            def execute(self, sql, *args, **kwargs):
                nonlocal call_count
                if "INSERT INTO clipboard_items" in sql:
                    call_count += 1
                    if call_count == 2:
                        raise sqlite3.OperationalError("Simulated unreadable row error")
                return self._real.execute(sql, *args, **kwargs)

            def __getattr__(self, name):
                return getattr(self._real, name)

        def flaky_connect(*args, **kwargs):
            return FlakyConn(orig_connect(*args, **kwargs))

        with unittest.mock.patch("clipboard.database.sqlite3.connect", side_effect=flaky_connect):
            db_rec = ClipboardDatabase(db_path=db_path)
            db_rec.initialize()
            assert db_rec.recovery_status == "recovered"
            # Partial row loss must trigger warning even though at least 1 item was salvaged
            assert db_rec.get_pending_recovery_warning() is not None
            db_rec.close()



