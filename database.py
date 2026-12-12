import sqlite3
from contextlib import contextmanager

class Database:
    def __init__(self, path: str):
        self.path = path

    @contextmanager
    def connection(self):
        db = sqlite3.connect(self.path, timeout=15)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA busy_timeout=15000")
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def initialize(self):
        with self.connection() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("""CREATE TABLE IF NOT EXISTS applications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                worker_id INTEGER NOT NULL,
                worker_name TEXT NOT NULL,
                video_file_id TEXT NOT NULL,
                amount TEXT NOT NULL,
                share TEXT NOT NULL,
                currency TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'pending'
                    CHECK(status IN ('pending', 'publishing', 'approved', 'rejected', 'unknown')),
                admin_chat_id INTEGER,
                admin_message_id INTEGER,
                profit_message_id INTEGER,
                decided_by INTEGER,
                decided_name TEXT,
                rejection_reason TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                decided_at TEXT
            )""")
            columns = {row["name"] for row in db.execute("PRAGMA table_info(applications)")}
            if "currency" not in columns:
                db.execute("ALTER TABLE applications ADD COLUMN currency TEXT NOT NULL DEFAULT ''")
            db.execute("CREATE INDEX IF NOT EXISTS idx_applications_worker ON applications(worker_id, id)")
            db.execute("CREATE INDEX IF NOT EXISTS idx_applications_status ON applications(status, id)")

    def create(self, worker_id, worker_name, video_file_id, amount, share, currency=""):
        with self.connection() as db:
            cursor = db.execute(
                "INSERT INTO applications (worker_id, worker_name, video_file_id, amount, share, currency) VALUES (?, ?, ?, ?, ?, ?)",
                (worker_id, worker_name, video_file_id, amount, share, currency))
            return cursor.lastrowid

    def get(self, application_id):
        with self.connection() as db:
            row = db.execute("SELECT * FROM applications WHERE id=?", (application_id,)).fetchone()
            return dict(row) if row else None

    def list_by_worker(self, worker_id, limit=5):
        with self.connection() as db:
            rows = db.execute(
                "SELECT * FROM applications WHERE worker_id=? ORDER BY id DESC LIMIT ?",
                (worker_id, limit),
            ).fetchall()
            return [dict(row) for row in rows]

    def list_actionable(self, limit=20):
        with self.connection() as db:
            rows = db.execute(
                "SELECT * FROM applications WHERE status IN ('pending', 'unknown') ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [dict(row) for row in rows]

    def set_admin_message(self, application_id, chat_id, message_id):
        with self.connection() as db:
            db.execute("UPDATE applications SET admin_chat_id=?, admin_message_id=? WHERE id=?",
                       (chat_id, message_id, application_id))

    def claim_publication(self, application_id):
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            result = db.execute("UPDATE applications SET status='publishing' WHERE id=? AND status='pending'", (application_id,))
            return result.rowcount == 1

    def publication_failed(self, application_id):
        with self.connection() as db:
            db.execute("UPDATE applications SET status='pending' WHERE id=? AND status='publishing'", (application_id,))

    def approve(self, application_id, admin_id, admin_name, profit_message_id):
        with self.connection() as db:
            db.execute("""UPDATE applications SET status='approved', decided_by=?, decided_name=?,
                profit_message_id=?, decided_at=CURRENT_TIMESTAMP WHERE id=? AND status='publishing'""",
                (admin_id, admin_name, profit_message_id, application_id))

    def reject(self, application_id, admin_id, admin_name, reason):
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            result = db.execute("""UPDATE applications SET status='rejected', decided_by=?, decided_name=?,
                rejection_reason=?, decided_at=CURRENT_TIMESTAMP WHERE id=? AND status='pending'""",
                (admin_id, admin_name, reason, application_id))
            return result.rowcount == 1

    def publication_unknown(self, application_id):
        with self.connection() as db:
            db.execute("UPDATE applications SET status='unknown' WHERE id=? AND status='publishing'", (application_id,))

    def reset_unknown(self, application_id):
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            result = db.execute(
                "UPDATE applications SET status='pending' WHERE id=? AND status='unknown'",
                (application_id,),
            )
            return result.rowcount == 1

    def approve_existing_post(self, application_id, admin_id, admin_name, profit_message_id):
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            result = db.execute("""UPDATE applications SET status='approved', decided_by=?, decided_name=?,
                profit_message_id=?, decided_at=CURRENT_TIMESTAMP WHERE id=? AND status='unknown'""",
                (admin_id, admin_name, profit_message_id, application_id))
            return result.rowcount == 1

    def mark_interrupted_publications(self):
        # Delivery may have succeeded just before a crash. Never retry automatically.
        with self.connection() as db:
            db.execute("UPDATE applications SET status='unknown' WHERE status='publishing'")
