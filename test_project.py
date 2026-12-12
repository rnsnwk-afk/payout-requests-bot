import os
import html
import re
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from unittest.mock import patch

os.environ.setdefault("BOT_TOKEN", "123456:test")
os.environ.setdefault("ADMIN_IDS", "123")
os.environ.setdefault("ADMIN_CHAT_ID", "123")
os.environ.setdefault("PROFIT_CHAT_ID", "-100222")
os.environ.setdefault("PROFIT_THREAD_ID", "27")
os.environ.setdefault("CURRENCY", "₽")

from database import Database
from main import admin_caption, fmt, parse_amount, parse_id, worker_share
from config import BASE_DIR, load_config


class ApplicationTests(unittest.TestCase):
    def test_amounts(self):
        self.assertEqual(parse_amount("100,50"), Decimal("100.50"))
        self.assertEqual(parse_amount("100.50"), Decimal("100.50"))
        self.assertEqual(parse_amount(",5"), Decimal("0.5"))
        self.assertEqual(parse_amount("1."), Decimal("1"))
        self.assertEqual(fmt(parse_amount("100") * Decimal("0.70")), "70")
        self.assertEqual(fmt(parse_amount("100,50") * Decimal("0.70")), "70.35")
        for invalid in ("0", "-1", "abc", "1e3", "1,2.3", "1 0"):
            with self.assertRaises(ValueError):
                parse_amount(invalid)

    def test_large_amount_share_is_exact(self):
        amount = "9" * 40
        numerator = str(int(amount) * 7)
        self.assertEqual(worker_share(parse_amount(amount)), numerator[:-1] + "." + numerator[-1])

    def test_invalid_ids_and_caption_size(self):
        for value in ("0", "-1", "9" * 100, str(2**63), "abc"):
            self.assertIsNone(parse_id(value))
        row = dict(id=42, worker_name="😀" * 129, worker_id=123,
                   amount="9" * 40, share="9" * 42, currency="😀" * 20,
                   status="rejected", decided_name="😀" * 129, decided_by=123,
                   rejection_reason="😀" * 400)
        caption = html.unescape(re.sub(r"<[^>]+>", "", admin_caption(row)))
        self.assertLessEqual(len(caption.encode("utf-16-le")) // 2, 1024)

    def test_database_path_is_independent_of_working_directory(self):
        previous = os.getcwd()
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {"DATABASE": "applications.sqlite3"}):
            try:
                os.chdir(folder)
                self.assertEqual(load_config().database, str(BASE_DIR / "applications.sqlite3"))
            finally:
                os.chdir(previous)

    def test_private_admin_and_required_profit_topic(self):
        settings = {"ADMIN_IDS": "123", "ADMIN_CHAT_ID": "123", "PROFIT_CHAT_ID": "-100222",
                    "PROFIT_THREAD_ID": "27"}
        with patch.dict(os.environ, settings):
            self.assertEqual(load_config().profit_thread_id, 27)
            with patch.dict(os.environ, {"PROFIT_THREAD_ID": "0"}):
                with self.assertRaises(ValueError):
                    load_config()
            with patch.dict(os.environ, {"ADMIN_CHAT_ID": "-100111"}):
                with self.assertRaises(ValueError):
                    load_config()

    def test_persistence_and_single_claim(self):
        with tempfile.TemporaryDirectory() as folder:
            path = folder + "/test.sqlite3"
            db = Database(path)
            db.initialize()
            number = db.create(123, "@test", "file-id", "100", "70", "₽")
            with ThreadPoolExecutor(max_workers=2) as pool:
                claims = list(pool.map(lambda _: db.claim_publication(number), range(2)))
            self.assertEqual(sorted(claims), [False, True])
            self.assertEqual(Database(path).get(number)["status"], "publishing")
            self.assertEqual(Database(path).get(number)["currency"], "₽")
            db.publication_failed(number)
            self.assertEqual(db.get(number)["status"], "pending")
            self.assertTrue(db.claim_publication(number))
            db.approve(number, 1, "@admin", 77)
            self.assertEqual(db.get(number)["status"], "approved")
            self.assertFalse(db.claim_publication(number))
            self.assertFalse(db.reject(number, 2, "@other", "no"))

    def test_interrupted_publication_and_reconciliation(self):
        with tempfile.TemporaryDirectory() as folder:
            db = Database(folder + "/test.sqlite3")
            db.initialize()
            number = db.create(123, "@test", "file-id", "100", "70", "USDT")
            self.assertTrue(db.claim_publication(number))
            db.mark_interrupted_publications()
            self.assertEqual(db.get(number)["status"], "unknown")
            self.assertFalse(db.claim_publication(number))
            self.assertTrue(db.approve_existing_post(number, 1, "@admin", 50))
            self.assertEqual(db.get(number)["profit_message_id"], 50)
            self.assertFalse(db.approve_existing_post(number, 2, "@other", 51))

    def test_currency_migration(self):
        with tempfile.TemporaryDirectory() as folder:
            path = folder + "/old.sqlite3"
            with sqlite3.connect(path) as connection:
                connection.execute("""CREATE TABLE applications (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, worker_id INTEGER NOT NULL,
                    worker_name TEXT NOT NULL, video_file_id TEXT NOT NULL,
                    amount TEXT NOT NULL, share TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending',
                    admin_chat_id INTEGER, admin_message_id INTEGER, profit_message_id INTEGER,
                    decided_by INTEGER, decided_name TEXT, rejection_reason TEXT,
                    created_at TEXT, decided_at TEXT)""")
            db = Database(path)
            db.initialize()
            number = db.create(123, "@test", "file-id", "10", "7", "₽")
            self.assertEqual(db.get(number)["currency"], "₽")


if __name__ == "__main__":
    unittest.main()
