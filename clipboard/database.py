import fcntl
import logging
import os
import pathlib
import sqlite3

try:
    from datetime import UTC, datetime
except ImportError:
    from datetime import datetime, timezone
    UTC = timezone.utc

from clipboard.models import ClipboardItem

logger = logging.getLogger(__name__)


class DatabaseLockError(RuntimeError):
    """Raised when the database lock cannot be acquired because another instance is running."""

    pass


def get_default_db_path() -> pathlib.Path:
    target = pathlib.Path.home() / ".local" / "share" / "klipora" / "clipboard.db"
    legacy_dirs = [
        pathlib.Path.home() / ".local" / "share" / "clipnova",
        pathlib.Path.home() / ".local" / "share" / "clipshelf",
        pathlib.Path.home() / ".local" / "share" / "ubuntu-clipboard",
    ]
    if not target.exists():
        for old_dir in legacy_dirs:
            if (old_dir / "clipboard.db").exists():
                try:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    try:
                        target.parent.chmod(0o700)
                    except OSError:
                        pass
                    import shutil

                    shutil.copy2(old_dir / "clipboard.db", target)
                    try:
                        target.chmod(0o600)
                    except OSError:
                        pass
                    old_images = old_dir / "images"
                    if old_images.exists():
                        target_images = target.parent / "images"
                        shutil.copytree(old_images, target_images, dirs_exist_ok=True)
                        try:
                            target_images.chmod(0o700)
                        except OSError:
                            pass
                    break
                except Exception as e:
                    logger.warning("Could not auto-migrate legacy clipboard db: %s", e)
    return target


class ClipboardDatabase:
    """Manages SQLite storage for clipboard history with pinning and management support."""

    MAX_UNPINNED_ITEMS: int = 20
    MAX_PINNED_ITEMS: int = 10

    def __init__(self, db_path: pathlib.Path | None = None):
        self.db_path = db_path if db_path is not None else get_default_db_path()
        self.images_dir = self.db_path.parent / "images"
        self._conn: sqlite3.Connection | None = None
        self._content_is_not_null: bool = False
        self.is_corrupted: bool = False
        self.recovery_status: str = "uninitialized"
        self._lock_file = None
        self._lock_path = self.db_path.parent / f"{self.db_path.name}.lock"

    def _acquire_database_lock(self) -> None:
        """Acquires a kernel-level advisory lock (flock) on the database lock file."""
        if self._lock_file is not None:
            return

        self._lock_path.parent.mkdir(parents=True, exist_ok=True)
        flags = os.O_RDWR | os.O_CREAT
        try:
            fd = os.open(str(self._lock_path), flags, 0o600)
            f = open(fd, "r+", encoding="utf-8")
        except OSError as e:
            logger.error("Failed to open lock file %s: %s", self._lock_path, e)
            raise DatabaseLockError(f"Could not open database lock file {self._lock_path}: {e}") from e

        try:
            fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except (BlockingIOError, OSError) as e:
            f.close()
            holder_info = ""
            try:
                with open(self._lock_path, encoding="utf-8") as rf:
                    holder_info = rf.read().strip().replace("\n", " ")
            except OSError:
                pass
            msg = f"Another instance of Klipora is currently accessing the database at {self.db_path}"
            if holder_info:
                msg += f" ({holder_info})"
            logger.warning(msg)
            raise DatabaseLockError(msg) from e

        try:
            self._lock_path.chmod(0o600)
        except OSError:
            pass

        try:
            f.seek(0)
            f.truncate()
            iso_now = datetime.now(UTC).isoformat()
            f.write(f"pid={os.getpid()}\ntime={iso_now}\npath={self.db_path}\n")
            f.flush()
        except OSError:
            pass

        self._lock_file = f

    def _release_database_lock(self) -> None:
        """Releases the kernel-level advisory lock."""
        if self._lock_file is not None:
            try:
                fcntl.flock(self._lock_file.fileno(), fcntl.LOCK_UN)
            except OSError:
                pass
            try:
                self._lock_file.close()
            except OSError:
                pass
            self._lock_file = None

    def initialize(self) -> None:
        """Ensures storage directory exists, acquires lock, initializes SQLite schema, and safely migrates."""
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            self.db_path.parent.chmod(0o700)
        except OSError:
            pass

        self._acquire_database_lock()

        self.images_dir.mkdir(parents=True, exist_ok=True)
        try:
            self.images_dir.chmod(0o700)
        except OSError:
            pass

        # If database file already exists and is non-empty, test integrity before DDL operations
        if self.db_path.exists() and self.db_path.stat().st_size > 0:
            needs_recovery = False
            # Check SQLite 16-byte magic header first to prevent sqlite3 from deleting sidecars on corrupt header
            try:
                with open(self.db_path, "rb") as f:
                    magic_header = f.read(16)
                if magic_header != b"SQLite format 3\x00":
                    needs_recovery = True
            except OSError:
                needs_recovery = True

            if not needs_recovery:
                try:
                    probe_uri = f"file:{self.db_path.resolve()}?mode=ro"
                    probe_conn = sqlite3.connect(probe_uri, uri=True, check_same_thread=False)
                    res = probe_conn.execute("PRAGMA quick_check;").fetchone()
                    probe_conn.close()
                    if not (res and res[0] == "ok"):
                        needs_recovery = True
                except (sqlite3.DatabaseError, OSError) as e:
                    logger.warning("Existing database file is unreadable or malformed: %s", e)
                    needs_recovery = True

            if needs_recovery:
                logger.warning("Initiating conservative SQLite corruption recovery for %s...", self.db_path)
                self._quarantine_and_recover()

        try:
            if self._conn is None:
                self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
                self._conn.row_factory = sqlite3.Row

            try:
                if self.db_path.exists():
                    self.db_path.chmod(0o600)
            except OSError:
                pass

            with self._conn:
                self._conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS clipboard_items (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        content TEXT,
                        content_type TEXT NOT NULL DEFAULT 'text',
                        created_at TEXT NOT NULL,
                        is_pinned INTEGER NOT NULL DEFAULT 0,
                        image_path TEXT,
                        image_hash TEXT
                    );
                    """
                )
                cursor = self._conn.execute("PRAGMA table_info(clipboard_items);")
                cols = cursor.fetchall()
                col_names = [row["name"] for row in cols]
                for row in cols:
                    if row["name"] == "content":
                        self._content_is_not_null = bool(row["notnull"])

                if "is_pinned" not in col_names:
                    logger.info("Migrating database: adding 'is_pinned' column...")
                    self._conn.execute(
                        "ALTER TABLE clipboard_items ADD COLUMN is_pinned INTEGER NOT NULL DEFAULT 0;"
                    )
                if "image_path" not in col_names:
                    logger.info("Migrating database: adding 'image_path' column...")
                    self._conn.execute(
                        "ALTER TABLE clipboard_items ADD COLUMN image_path TEXT;"
                    )
                if "image_hash" not in col_names:
                    logger.info("Migrating database: adding 'image_hash' column...")
                    self._conn.execute(
                        "ALTER TABLE clipboard_items ADD COLUMN image_hash TEXT;"
                    )

                self._conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS deleted_hashes (
                        item_hash TEXT PRIMARY KEY,
                        deleted_at TEXT NOT NULL
                    );
                    """
                )
                self._conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS app_settings (
                        key TEXT PRIMARY KEY,
                        value TEXT NOT NULL
                    );
                    """
                )

            # Ensure strict 0600 permissions on existing images
            if self.images_dir.exists():
                for img_file in self.images_dir.glob("*.png"):
                    try:
                        img_file.chmod(0o600)
                    except OSError:
                        pass

            # Clean up any unreferenced image files
            self.cleanup_orphaned_images()
            # Remove any identical duplicate images
            self.deduplicate_images()
            # Remove any identical duplicate text items
            self.deduplicate_text()
            # Enforce FIFO unpinned limit on existing database records
            self.enforce_unpinned_limit()
            if self.check_integrity():
                if self.recovery_status != "recovered":
                    self.recovery_status = "healthy"
                self.is_corrupted = False
            else:
                self.is_corrupted = True
                logger.warning("Database quick_check reported inconsistencies at %s", self.db_path)
            logger.info("Database initialized successfully at: %s", self.db_path)
        except sqlite3.Error as e:
            logger.error("Failed to initialize database: %s", e)
            recovered = self._quarantine_and_recover()
            if recovered:
                return self.initialize()
            self.is_corrupted = True
            raise

    def check_integrity(self) -> bool:
        """Runs SQLite PRAGMA quick_check to verify database consistency."""
        if self._conn is None:
            return False
        try:
            cursor = self._conn.execute("PRAGMA quick_check;")
            row = cursor.fetchone()
            return bool(row and row[0] == "ok")
        except sqlite3.Error as e:
            logger.error("SQLite integrity check failed: %s", e)
            return False

    def _quarantine_and_recover(self) -> bool:
        """Conservatively quarantines a corrupted database and attempts recovery.

        1. Closes any open connection to release file locks.
        2. Preserves the original database and sidecar files to clipboard.corrupt.<timestamp>.db.
        3. Attempts row-by-row salvaging into a fresh candidate database.
        4. Validates the candidate database with PRAGMA quick_check.
        5. If valid, replaces the corrupted database atomically and reconnects.
        6. If recovery fails, marks the database as corrupted and disables write operations,
           keeping the preserved copy intact for user inspection.
        """
        self.is_corrupted = True
        self.recovery_status = "corruption_detected"

        if self._conn is not None:
            try:
                self._conn.close()
            except Exception as e:
                logger.debug("Error closing connection during corruption recovery: %s", e)
            finally:
                self._conn = None

        if not self.db_path.exists():
            self.recovery_status = "missing_database"
            return False

        ts = datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
        base_name = f"{self.db_path.stem}.corrupt.{ts}"
        corrupt_backup = self.db_path.parent / f"{base_name}{self.db_path.suffix}"
        counter = 1
        while (
            corrupt_backup.exists()
            or any(
                pathlib.Path(f"{corrupt_backup}{sfx}").exists()
                for sfx in ["-wal", "-shm", "-journal"]
            )
        ):
            corrupt_backup = self.db_path.parent / f"{base_name}_{counter}{self.db_path.suffix}"
            counter += 1

        try:
            import shutil

            shutil.copy2(self.db_path, corrupt_backup)
            try:
                corrupt_backup.chmod(0o600)
            except OSError:
                pass

            # Preserve sidecar files if present
            for suffix in ["-wal", "-shm", "-journal"]:
                sidecar = pathlib.Path(f"{self.db_path}{suffix}")
                if sidecar.exists():
                    sidecar_backup = pathlib.Path(f"{corrupt_backup}{suffix}")
                    try:
                        shutil.copy2(sidecar, sidecar_backup)
                        sidecar_backup.chmod(0o600)
                    except OSError:
                        pass

            logger.critical(
                "Database corruption detected! Preserved original database to %s",
                corrupt_backup,
            )
        except Exception as e:
            logger.error("Failed to preserve corrupted database copy: %s", e)
            self.recovery_status = "quarantine_failed"
            return False

        # Attempt recovery into a candidate database
        recovery_tmp = self.db_path.parent / f"{self.db_path.stem}.recovery_tmp.db"
        if recovery_tmp.exists():
            try:
                recovery_tmp.unlink()
            except OSError:
                pass

        recovered = False
        try:
            cand_conn = sqlite3.connect(str(recovery_tmp))
            try:
                recovery_tmp.chmod(0o600)
            except OSError:
                pass

            cand_conn.row_factory = sqlite3.Row
            with cand_conn:
                cand_conn.execute(
                    """
                    CREATE TABLE clipboard_items (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        content TEXT,
                        content_type TEXT NOT NULL DEFAULT 'text',
                        created_at TEXT NOT NULL,
                        is_pinned INTEGER NOT NULL DEFAULT 0,
                        image_path TEXT,
                        image_hash TEXT
                    );
                    """
                )
                cand_conn.execute(
                    """
                    CREATE TABLE deleted_hashes (
                        item_hash TEXT PRIMARY KEY,
                        deleted_at TEXT NOT NULL
                    );
                    """
                )
                cand_conn.execute(
                    """
                    CREATE TABLE app_settings (
                        key TEXT PRIMARY KEY,
                        value TEXT NOT NULL
                    );
                    """
                )

            salvaged_items = 0
            had_row_error = False
            try:
                # Only attempt SQLite read if corrupt backup starts with valid SQLite format header
                has_valid_header = False
                try:
                    with open(corrupt_backup, "rb") as bf:
                        has_valid_header = bf.read(16) == b"SQLite format 3\x00"
                except OSError:
                    has_valid_header = False

                if has_valid_header:
                    src_uri = f"file:{corrupt_backup.resolve()}?mode=ro"
                    src_conn = sqlite3.connect(src_uri, uri=True)
                    src_conn.row_factory = sqlite3.Row

                    # Salvage app_settings
                    try:
                        settings_rows = src_conn.execute("SELECT key, value FROM app_settings").fetchall()
                        with cand_conn:
                            cand_conn.executemany("INSERT OR REPLACE INTO app_settings (key, value) VALUES (?, ?)", settings_rows)
                    except Exception as e:
                        logger.debug("Could not salvage app_settings: %s", e)

                    # Salvage deleted_hashes
                    try:
                        hash_rows = src_conn.execute("SELECT item_hash, deleted_at FROM deleted_hashes").fetchall()
                        with cand_conn:
                            cand_conn.executemany("INSERT OR IGNORE INTO deleted_hashes (item_hash, deleted_at) VALUES (?, ?)", hash_rows)
                    except Exception as e:
                        logger.debug("Could not salvage deleted_hashes: %s", e)

                    # Salvage clipboard_items row by row
                    salvaged_items = 0
                    try:
                        cursor = src_conn.execute(
                            "SELECT content, content_type, created_at, is_pinned, image_path, image_hash FROM clipboard_items ORDER BY id ASC"
                        )
                        for row in cursor:
                            try:
                                with cand_conn:
                                    cand_conn.execute(
                                        """
                                        INSERT INTO clipboard_items (content, content_type, created_at, is_pinned, image_path, image_hash)
                                        VALUES (?, ?, ?, ?, ?, ?)
                                        """,
                                        (
                                            row["content"],
                                            row["content_type"],
                                            row["created_at"],
                                            row["is_pinned"],
                                            row["image_path"],
                                            row["image_hash"],
                                        ),
                                    )
                                salvaged_items += 1
                            except Exception as row_err:
                                had_row_error = True
                                logger.debug("Skipping unreadable or invalid row during database salvage: %s", row_err)
                                continue
                    except Exception as e:
                        had_row_error = True
                        logger.debug("Error during row iteration on corrupt db: %s", e)

                    src_conn.close()
                    logger.info("Salvaged %d items from damaged database", salvaged_items)
            except Exception as e:
                logger.warning("Could not read records from corrupt database file: %s", e)

            # Validate the candidate database
            check_row = cand_conn.execute("PRAGMA quick_check;").fetchone()
            if check_row and check_row[0] == "ok":
                recovered = True
                had_salvage_loss = (salvaged_items == 0) or had_row_error
                if had_salvage_loss:
                    try:
                        with cand_conn:
                            cand_conn.execute(
                                "INSERT OR REPLACE INTO app_settings (key, value) VALUES ('pending_recovery_warning', ?)",
                                (str(corrupt_backup),),
                            )
                    except Exception as e:
                        logger.debug("Failed to record pending recovery warning: %s", e)
            cand_conn.close()
        except Exception as e:
            logger.error("Error during database recovery processing: %s", e)
            recovered = False

        if recovered:
            try:
                for suffix in ["-wal", "-shm", "-journal"]:
                    sidecar = pathlib.Path(f"{self.db_path}{suffix}")
                    if sidecar.exists():
                        try:
                            sidecar.unlink()
                        except OSError:
                            pass

                recovery_tmp.replace(self.db_path)
                try:
                    self.db_path.chmod(0o600)
                except OSError:
                    pass

                self.is_corrupted = False
                self.recovery_status = "recovered"
                logger.info(
                    "Database successfully recovered to %s. Original preserved at %s",
                    self.db_path,
                    corrupt_backup,
                )
                return True
            except Exception as e:
                logger.error("Failed to activate recovered database: %s", e)
                self.recovery_status = "recovery_activation_failed"
                return False
        else:
            if recovery_tmp.exists():
                try:
                    recovery_tmp.unlink()
                except OSError:
                    pass
            self.is_corrupted = True
            self.recovery_status = "recovery_failed"
            logger.error(
                "Database recovery failed. Original file preserved at %s. Writes disabled.",
                corrupt_backup,
            )
            return False

    def get_pinned_count(self) -> int:
        """Returns the current number of pinned items."""
        if self._conn is None:
            return 0
        try:
            cursor = self._conn.execute(
                "SELECT COUNT(*) as cnt FROM clipboard_items WHERE is_pinned = 1"
            )
            row = cursor.fetchone()
            return row["cnt"] if row else 0
        except sqlite3.Error as e:
            logger.error("Error retrieving pinned count: %s", e)
            return 0

    def get_unpinned_count(self) -> int:
        """Returns the current number of unpinned items."""
        if self._conn is None:
            return 0
        try:
            cursor = self._conn.execute(
                "SELECT COUNT(*) as cnt FROM clipboard_items WHERE is_pinned = 0"
            )
            row = cursor.fetchone()
            return row["cnt"] if row else 0
        except sqlite3.Error as e:
            logger.error("Error retrieving unpinned count: %s", e)
            return 0

    def can_pin(self) -> bool:
        """Checks if another item can be pinned without exceeding MAX_PINNED_ITEMS."""
        return self.get_pinned_count() < self.MAX_PINNED_ITEMS

    def enforce_unpinned_limit(
        self,
        max_count: int | None = None,
        exclude_id: int | None = None,
    ) -> list[int]:
        """Enforces FIFO limitation on unpinned items.

        Deletes the oldest unpinned items exceeding max_count from the database
        and deletes their stored image files. If exclude_id is provided, that item
        is protected from being pruned (e.g. freshly unpinned item).
        Returns the list of deleted item IDs.
        """
        if self._conn is None:
            return []

        limit = max_count if max_count is not None else self.MAX_UNPINNED_ITEMS
        try:
            cursor = self._conn.execute(
                """
                SELECT id, image_path FROM clipboard_items
                WHERE is_pinned = 0
                ORDER BY id DESC
                """
            )
            rows = cursor.fetchall()
            if len(rows) <= limit:
                return []

            candidates = [r for r in rows if exclude_id is None or r["id"] != exclude_id]
            num_to_delete = len(rows) - limit
            excess_rows = candidates[-num_to_delete:]

            deleted_ids = []
            for row in excess_rows:
                item_id = row["id"]
                if self.delete_item(item_id):
                    deleted_ids.append(item_id)
            if deleted_ids:
                logger.info(
                    "FIFO: pruned %d oldest unpinned clipboard items: %s",
                    len(deleted_ids),
                    deleted_ids,
                )
            return deleted_ids
        except sqlite3.Error as e:
            logger.error("Database error enforcing unpinned limit: %s", e)
            return []

    def add_item(
        self,
        content: str,
        content_type: str = "text",
        is_pinned: bool = False,
    ) -> ClipboardItem | None:
        """Inserts a new text clipboard item into SQLite using parameterized query."""
        if self._conn is None or self.is_corrupted:
            logger.error("Database is not initialized or is marked as corrupted")
            return None

        if not content or (content_type == "text" and not content.strip()):
            return None

        if is_pinned and self.get_pinned_count() >= self.MAX_PINNED_ITEMS:
            logger.warning(
                "Pinned items limit (%d) reached; saving item as unpinned",
                self.MAX_PINNED_ITEMS,
            )
            is_pinned = False

        created_at = datetime.now(UTC).isoformat()
        pinned_val = 1 if is_pinned else 0
        try:
            with self._conn:
                if content_type == "text":
                    cursor = self._conn.execute(
                        """
                        SELECT id, content, content_type, created_at, is_pinned, image_path, image_hash
                        FROM clipboard_items
                        WHERE content_type = 'text' AND content = ?
                        ORDER BY is_pinned DESC, id DESC
                        LIMIT 1
                        """,
                        (content,),
                    )
                    existing = cursor.fetchone()
                    if existing:
                        # If existing item is pinned, preserve its pinned state and avoid duplicates
                        if existing["is_pinned"]:
                            logger.info("Identical text item already pinned (id=%d); skipping duplicate", existing["id"])
                            return None

                        # If not pinned, check if it's already the most recent item in the database
                        latest_cursor = self._conn.execute(
                            "SELECT id FROM clipboard_items ORDER BY id DESC LIMIT 1"
                        )
                        latest_row = latest_cursor.fetchone()
                        if latest_row and latest_row["id"] == existing["id"]:
                            logger.info("Text item already latest in history (id=%d); skipping duplicate", existing["id"])
                            return None

                        # Item exists in older history: remove older duplicate(s) so only one copy exists
                        self._conn.execute(
                            "DELETE FROM clipboard_items WHERE content_type = 'text' AND content = ? AND is_pinned = 0",
                            (content,),
                        )

                cursor = self._conn.execute(
                    """
                    INSERT INTO clipboard_items (content, content_type, created_at, is_pinned, image_path, image_hash)
                    VALUES (?, ?, ?, ?, NULL, NULL)
                    """,
                    (content, content_type, created_at, pinned_val),
                )
                item_id = cursor.lastrowid

            if not is_pinned:
                self.enforce_unpinned_limit()

            return ClipboardItem(
                id=item_id,
                content=content,
                content_type=content_type,
                created_at=created_at,
                is_pinned=is_pinned,
                image_path=None,
                image_hash=None,
            )
        except sqlite3.Error as e:
            logger.error("Database error adding text item: %s", e)
            return None

    def has_image_hash(self, image_hash: str) -> bool:
        """Returns True if an item with the specified image_hash already exists."""
        if self._conn is None or not image_hash:
            return False
        try:
            cursor = self._conn.execute(
                "SELECT 1 FROM clipboard_items WHERE image_hash = ? LIMIT 1",
                (image_hash,),
            )
            return cursor.fetchone() is not None
        except sqlite3.Error as e:
            logger.error("Error checking image_hash: %s", e)
            return False

    def add_deleted_hash(self, item_hash: str) -> None:
        """Records a hash in the deleted_hashes table so it is never re-imported."""
        if self._conn is None or not item_hash:
            return
        try:
            now_iso = datetime.now(UTC).isoformat()
            with self._conn:
                self._conn.execute(
                    "INSERT OR IGNORE INTO deleted_hashes (item_hash, deleted_at) VALUES (?, ?)",
                    (item_hash, now_iso),
                )
        except sqlite3.Error as e:
            logger.debug("Error recording deleted hash %s: %s", item_hash, e)

    def is_deleted_hash(self, item_hash: str) -> bool:
        """Returns True if the item hash has previously been deleted by the user."""
        if self._conn is None or not item_hash:
            return False
        try:
            cursor = self._conn.execute(
                "SELECT 1 FROM deleted_hashes WHERE item_hash = ? LIMIT 1",
                (item_hash,),
            )
            return cursor.fetchone() is not None
        except sqlite3.Error as e:
            logger.debug("Error checking deleted hash: %s", e)
            return False

    def get_setting(self, key: str, default: str | None = None) -> str | None:
        """Gets an application setting value from the app_settings table."""
        if self._conn is None:
            return default
        try:
            cursor = self._conn.execute(
                "SELECT value FROM app_settings WHERE key = ? LIMIT 1",
                (key,),
            )
            row = cursor.fetchone()
            return row["value"] if row else default
        except sqlite3.Error:
            return default

    def set_setting(self, key: str, value: str) -> None:
        """Sets an application setting value in the app_settings table."""
        if self._conn is None or self.is_corrupted:
            return
        try:
            with self._conn:
                self._conn.execute(
                    "INSERT OR REPLACE INTO app_settings (key, value) VALUES (?, ?)",
                    (key, str(value)),
                )
        except sqlite3.Error as e:
            logger.debug("Error setting %s: %s", key, e)

    def get_pending_recovery_warning(self) -> str | None:
        """Returns pending recovery backup path if prior history could not be salvaged."""
        return self.get_setting("pending_recovery_warning")

    def clear_pending_recovery_warning(self) -> None:
        """Clears the pending recovery warning flag to prevent repeated user notifications."""
        if self._conn is not None:
            try:
                with self._conn:
                    self._conn.execute(
                        "DELETE FROM app_settings WHERE key = 'pending_recovery_warning';"
                    )
            except Exception as e:
                logger.debug("Failed to clear pending recovery warning: %s", e)

    def deduplicate_images(self) -> int:
        """Removes any older duplicate image entries sharing identical image_hash.
        Returns the number of duplicates removed.
        """
        if self._conn is None:
            return 0
        try:
            cursor = self._conn.execute(
                """
                SELECT id, image_path FROM clipboard_items
                WHERE id NOT IN (
                    SELECT MAX(id)
                    FROM clipboard_items
                    WHERE image_hash IS NOT NULL AND image_hash != ''
                    GROUP BY image_hash
                    UNION ALL
                    SELECT id FROM clipboard_items
                    WHERE image_hash IS NULL OR image_hash = ''
                )
                AND image_hash IS NOT NULL AND image_hash != ''
                """
            )
            rows = cursor.fetchall()
            if not rows:
                return 0

            removed = 0
            for row in rows:
                dup_id = row["id"]
                img_path = row["image_path"]
                with self._conn:
                    self._conn.execute("DELETE FROM clipboard_items WHERE id = ?", (dup_id,))
                if img_path:
                    try:
                        p = pathlib.Path(img_path)
                        if p.is_file():
                            p.unlink()
                    except OSError:
                        pass
                removed += 1

            if removed > 0:
                logger.info("Removed %d duplicate image items from database", removed)
            return removed
        except sqlite3.Error as e:
            logger.debug("Deduplication error: %s", e)
            return 0

    def deduplicate_text(self) -> int:
        """Removes any older duplicate text entries sharing identical content.
        Preserves pinned items and the newest instance.
        Returns the number of duplicates removed.
        """
        if self._conn is None:
            return 0
        try:
            cursor = self._conn.execute(
                """
                SELECT id FROM clipboard_items
                WHERE content_type = 'text' AND content IS NOT NULL AND content != ''
                AND id NOT IN (
                    SELECT id FROM (
                        SELECT id, ROW_NUMBER() OVER (
                            PARTITION BY content
                            ORDER BY is_pinned DESC, id DESC
                        ) as rn
                        FROM clipboard_items
                        WHERE content_type = 'text' AND content IS NOT NULL AND content != ''
                    ) WHERE rn = 1
                )
                """
            )
            rows = cursor.fetchall()
            if not rows:
                return 0

            removed = 0
            with self._conn:
                for row in rows:
                    dup_id = row["id"]
                    self._conn.execute("DELETE FROM clipboard_items WHERE id = ?", (dup_id,))
                    removed += 1

            if removed > 0:
                logger.info("Removed %d duplicate text items from database", removed)
            return removed
        except sqlite3.Error as e:
            logger.debug("Text deduplication error: %s", e)
            return 0

    def add_image_item(
        self,
        png_data: bytes,
        image_hash: str,
        is_pinned: bool = False,
        created_at: str | None = None,
    ) -> ClipboardItem | None:
        """Inserts an image item into SQLite and saves the normalized PNG file."""
        if self._conn is None or self.is_corrupted:
            logger.error("Database is not initialized or is marked as corrupted")
            return None

        # Prevent duplicate insertion of identical image
        if image_hash and self.has_image_hash(image_hash):
            logger.info("Image item with hash %s already exists; skipping duplicate", image_hash[:10])
            return None

        if is_pinned and self.get_pinned_count() >= self.MAX_PINNED_ITEMS:
            logger.warning(
                "Pinned items limit (%d) reached; saving image as unpinned",
                self.MAX_PINNED_ITEMS,
            )
            is_pinned = False

        if not created_at:
            created_at = datetime.now(UTC).isoformat()
        pinned_val = 1 if is_pinned else 0
        # If legacy schema had NOT NULL on content, store empty string; otherwise NULL
        content_val = "" if self._content_is_not_null else None

        item_id: int | None = None
        file_path: pathlib.Path | None = None

        try:
            with self._conn:
                cursor = self._conn.execute(
                    """
                    INSERT INTO clipboard_items (content, content_type, created_at, is_pinned, image_path, image_hash)
                    VALUES (?, 'image', ?, ?, NULL, ?)
                    """,
                    (content_val, created_at, pinned_val, image_hash),
                )
                item_id = cursor.lastrowid

            self.images_dir.mkdir(parents=True, exist_ok=True)
            file_path = self.images_dir / f"{item_id}.png"

            with open(file_path, "wb") as f:
                f.write(png_data)

            try:
                file_path.chmod(0o600)
            except OSError:
                pass

            with self._conn:
                self._conn.execute(
                    "UPDATE clipboard_items SET image_path = ? WHERE id = ?",
                    (str(file_path), item_id),
                )

            if not is_pinned:
                self.enforce_unpinned_limit()

            logger.info("Saved image clipboard item %d (%d bytes) to %s", item_id, len(png_data), file_path)
            return ClipboardItem(
                id=item_id,
                content=None,
                content_type="image",
                created_at=created_at,
                is_pinned=is_pinned,
                image_path=str(file_path),
                image_hash=image_hash,
            )
        except Exception as e:
            logger.error("Failed to persist image item: %s", e)
            if file_path and file_path.exists():
                try:
                    file_path.unlink()
                except OSError:
                    pass
            if item_id is not None:
                try:
                    with self._conn:
                        self._conn.execute("DELETE FROM clipboard_items WHERE id = ?", (item_id,))
                except sqlite3.Error:
                    pass
            return None

    def get_items(self, limit: int = 100) -> list[ClipboardItem]:
        """Retrieves clipboard items with pinned items first, then newest unpinned items."""
        if self._conn is None:
            logger.error("Database is not initialized")
            return []

        try:
            cursor = self._conn.execute(
                """
                SELECT id, content, content_type, created_at, is_pinned, image_path, image_hash
                FROM clipboard_items
                ORDER BY is_pinned DESC, id DESC
                LIMIT ?
                """,
                (limit,),
            )
            rows = cursor.fetchall()
            return [
                ClipboardItem(
                    id=row["id"],
                    content=row["content"] if row["content_type"] == "text" else None,
                    content_type=row["content_type"],
                    created_at=row["created_at"],
                    is_pinned=bool(row["is_pinned"]),
                    image_path=row["image_path"],
                    image_hash=row["image_hash"],
                )
                for row in rows
            ]
        except sqlite3.Error as e:
            logger.error("Database error retrieving items: %s", e)
            return []

    def get_latest(self) -> ClipboardItem | None:
        """Retrieves the most recent clipboard item chronologically or None if empty."""
        if self._conn is None:
            logger.error("Database is not initialized")
            return None

        try:
            cursor = self._conn.execute(
                """
                SELECT id, content, content_type, created_at, is_pinned, image_path, image_hash
                FROM clipboard_items
                ORDER BY id DESC
                LIMIT 1
                """
            )
            row = cursor.fetchone()
            if row:
                return ClipboardItem(
                    id=row["id"],
                    content=row["content"] if row["content_type"] == "text" else None,
                    content_type=row["content_type"],
                    created_at=row["created_at"],
                    is_pinned=bool(row["is_pinned"]),
                    image_path=row["image_path"],
                    image_hash=row["image_hash"],
                )
            return None
        except sqlite3.Error as e:
            logger.error("Database error retrieving latest item: %s", e)
            return None

    def get_item_by_id(self, item_id: int) -> ClipboardItem | None:
        """Retrieves a single clipboard item by its unique ID or None if not found."""
        if self._conn is None:
            logger.error("Database is not initialized")
            return None

        try:
            cursor = self._conn.execute(
                """
                SELECT id, content, content_type, created_at, is_pinned, image_path, image_hash
                FROM clipboard_items
                WHERE id = ?
                LIMIT 1
                """,
                (item_id,),
            )
            row = cursor.fetchone()
            if row:
                return ClipboardItem(
                    id=row["id"],
                    content=row["content"] if row["content_type"] == "text" else None,
                    content_type=row["content_type"],
                    created_at=row["created_at"],
                    is_pinned=bool(row["is_pinned"]),
                    image_path=row["image_path"],
                    image_hash=row["image_hash"],
                )
            return None
        except sqlite3.Error as e:
            logger.error("Database error retrieving item by id %d: %s", item_id, e)
            return None

    def pin_item(self, item_id: int) -> bool:
        """Marks a clipboard item as pinned if the pinned limit has not been reached."""
        if self._conn is None or self.is_corrupted:
            logger.error("Database is not initialized or is marked as corrupted")
            return False

        try:
            with self._conn:
                cursor = self._conn.execute(
                    "SELECT is_pinned FROM clipboard_items WHERE id = ?",
                    (item_id,),
                )
                row = cursor.fetchone()
                if not row:
                    return False
                if row["is_pinned"]:
                    return True

                if self.get_pinned_count() >= self.MAX_PINNED_ITEMS:
                    logger.warning(
                        "Cannot pin item %d: pinned limit (%d) reached",
                        item_id,
                        self.MAX_PINNED_ITEMS,
                    )
                    return False

                cursor = self._conn.execute(
                    "UPDATE clipboard_items SET is_pinned = 1 WHERE id = ?",
                    (item_id,),
                )
            return cursor.rowcount > 0
        except sqlite3.Error as e:
            logger.error("Database error pinning item %d: %s", item_id, e)
            return False

    def unpin_item(self, item_id: int) -> bool:
        """Removes pinned status from a clipboard item."""
        if self._conn is None or self.is_corrupted:
            logger.error("Database is not initialized or is marked as corrupted")
            return False

        try:
            with self._conn:
                cursor = self._conn.execute(
                    "UPDATE clipboard_items SET is_pinned = 0 WHERE id = ?",
                    (item_id,),
                )
            success = cursor.rowcount > 0
            if success:
                self.enforce_unpinned_limit(exclude_id=item_id)
            return success
        except sqlite3.Error as e:
            logger.error("Database error unpinning item %d: %s", item_id, e)
            return False

    def toggle_pin(self, item_id: int) -> bool | None:
        """Toggles the pinned state of an item and returns the new pinned state."""
        if self._conn is None or self.is_corrupted:
            logger.error("Database is not initialized or is marked as corrupted")
            return None

        try:
            with self._conn:
                cursor = self._conn.execute(
                    "SELECT is_pinned FROM clipboard_items WHERE id = ?",
                    (item_id,),
                )
                row = cursor.fetchone()
                if not row:
                    return None

                currently_pinned = bool(row["is_pinned"])
                if not currently_pinned:
                    if self.get_pinned_count() >= self.MAX_PINNED_ITEMS:
                        logger.warning(
                            "Cannot pin item %d: pinned limit (%d) reached",
                            item_id,
                            self.MAX_PINNED_ITEMS,
                        )
                        return None
                    new_state = 1
                else:
                    new_state = 0

                self._conn.execute(
                    "UPDATE clipboard_items SET is_pinned = ? WHERE id = ?",
                    (new_state, item_id),
                )

            if new_state == 0:
                self.enforce_unpinned_limit(exclude_id=item_id)

            return bool(new_state)
        except sqlite3.Error as e:
            logger.error("Database error toggling pin for item %d: %s", item_id, e)
            return None

    def delete_item(self, item_id: int) -> bool:
        """Permanently deletes a single clipboard item and its stored image file if any."""
        if self._conn is None or self.is_corrupted:
            logger.error("Database is not initialized or is marked as corrupted")
            return False

        image_path: str | None = None
        try:
            cursor = self._conn.execute(
                "SELECT image_path, image_hash FROM clipboard_items WHERE id = ?",
                (item_id,),
            )
            row = cursor.fetchone()
            if row:
                if row["image_path"]:
                    image_path = row["image_path"]
                if row["image_hash"]:
                    self.add_deleted_hash(row["image_hash"])

            with self._conn:
                cursor = self._conn.execute(
                    "DELETE FROM clipboard_items WHERE id = ?",
                    (item_id,),
                )
            deleted = cursor.rowcount > 0

            # Safe cleanup of image file after database row deletion
            if deleted and image_path:
                try:
                    p = pathlib.Path(image_path)
                    if p.exists():
                        p.unlink()
                except OSError as e:
                    logger.warning("Failed to remove image file %s: %s", image_path, e)

            return deleted
        except sqlite3.Error as e:
            logger.error("Database error deleting item %d: %s", item_id, e)
            return False

    def clear_history(self) -> int:
        """Deletes all unpinned clipboard items and their image files. Pinned items are preserved."""
        if self._conn is None or self.is_corrupted:
            logger.error("Database is not initialized or is marked as corrupted")
            return 0

        try:
            import time

            cursor = self._conn.execute(
                "SELECT image_path, image_hash FROM clipboard_items WHERE is_pinned = 0"
            )
            rows = cursor.fetchall()
            image_paths = []
            for r in rows:
                if r["image_path"]:
                    image_paths.append(r["image_path"])
                if r["image_hash"]:
                    self.add_deleted_hash(r["image_hash"])

            with self._conn:
                cursor = self._conn.execute(
                    "DELETE FROM clipboard_items WHERE is_pinned = 0"
                )
            deleted_count = cursor.rowcount

            # Safe cleanup of image files for unpinned records
            for img_p in image_paths:
                try:
                    p = pathlib.Path(img_p)
                    if p.exists():
                        p.unlink()
                except OSError as e:
                    logger.warning("Failed to remove unpinned image file %s: %s", img_p, e)

            # Advance last_screenshot_scan_time to now so old screenshots on disk are ignored
            self.set_setting("last_screenshot_scan_time", str(time.time()))

            logger.info("Cleared %d unpinned clipboard items from database", deleted_count)
            return deleted_count
        except sqlite3.Error as e:
            logger.error("Database error clearing history: %s", e)
            return 0

    def cleanup_orphaned_images(self) -> int:
        """Removes any application-owned image files not referenced by any database record."""
        if self._conn is None or not self.images_dir.exists():
            return 0

        try:
            cursor = self._conn.execute(
                "SELECT image_path FROM clipboard_items WHERE image_path IS NOT NULL"
            )
            referenced_paths = {
                pathlib.Path(r["image_path"]).resolve()
                for r in cursor.fetchall()
                if r["image_path"]
            }

            orphans_cleaned = 0
            for file_path in self.images_dir.glob("*.png"):
                if file_path.resolve() not in referenced_paths:
                    try:
                        file_path.unlink()
                        orphans_cleaned += 1
                        logger.info("Cleaned up orphaned image file: %s", file_path)
                    except OSError as e:
                        logger.warning("Failed to clean up orphan %s: %s", file_path, e)

            return orphans_cleaned
        except Exception as e:
            logger.error("Error during orphan image cleanup: %s", e)
            return 0

    def close(self) -> None:
        """Closes the SQLite database connection safely and releases the advisory lock."""
        if self._conn:
            try:
                self._conn.close()
                logger.info("Database connection closed")
            except sqlite3.Error as e:
                logger.error("Error closing database connection: %s", e)
            finally:
                self._conn = None
        self._release_database_lock()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()

    def __del__(self) -> None:
        self.close()
