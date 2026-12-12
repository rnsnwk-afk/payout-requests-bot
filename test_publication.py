import asyncio
import os
import tempfile
import unittest
from types import SimpleNamespace
from aiogram.exceptions import TelegramBadRequest, TelegramNetworkError
from aiogram.methods import SendVideo

os.environ.setdefault("BOT_TOKEN", "123456:test")
os.environ.setdefault("ADMIN_IDS", "123")
os.environ.setdefault("ADMIN_CHAT_ID", "123")
os.environ.setdefault("PROFIT_CHAT_ID", "-100222")
os.environ.setdefault("PROFIT_THREAD_ID", "27")
os.environ.setdefault("CURRENCY", "₽")

import main
from database import Database


class FakeBot:
    def __init__(self):
        self.posts = 0
        self.fail = False
        self.network_fail = False
        self.messages = []
        self.threads = []

    async def send_video(self, chat_id, file_id, caption, message_thread_id=None):
        self.posts += 1
        self.threads.append(message_thread_id)
        await asyncio.sleep(0.01)
        if self.fail:
            raise TelegramBadRequest(SendVideo(chat_id=chat_id, video=file_id), "chat not found")
        if self.network_fail:
            raise TelegramNetworkError(SendVideo(chat_id=chat_id, video=file_id), "connection lost")
        return SimpleNamespace(message_id=99)

    async def send_message(self, chat_id, text, parse_mode=None):
        self.messages.append((chat_id, text))


class PublicationTests(unittest.IsolatedAsyncioTestCase):
    async def test_failure_retry_and_concurrent_accept(self):
        with tempfile.TemporaryDirectory() as folder:
            original_db = main.db
            main.db = Database(folder + "/test.sqlite3")
            main.db.initialize()
            try:
                number = main.db.create(7, "@worker", "video-id", "100", "70")
                row = main.db.get(number)
                admin = SimpleNamespace(id=123, username="admin", full_name="Admin")
                bot = FakeBot()
                bot.fail = True
                result = await main.publish_application(bot, row, admin)
                self.assertIn("Не удалось", result)
                self.assertEqual(main.db.get(number)["status"], "pending")
                bot.fail = False
                results = await asyncio.gather(
                    main.publish_application(bot, row, admin),
                    main.publish_application(bot, row, admin),
                )
                self.assertEqual(bot.posts, 2)  # one failed attempt, one successful post
                self.assertEqual(bot.threads, [main.config.profit_thread_id] * 2)
                self.assertEqual(main.db.get(number)["status"], "approved")
                self.assertEqual(main.db.get(number)["profit_message_id"], 99)
                self.assertEqual(sum("одобрена и опубликована" in item for item in results), 1)
            finally:
                main.db = original_db

    async def test_uncertain_delivery_requires_manual_reconciliation(self):
        with tempfile.TemporaryDirectory() as folder:
            original_db = main.db
            main.db = Database(folder + "/test.sqlite3")
            main.db.initialize()
            try:
                number = main.db.create(7, "@worker", "video-id", "100", "70", "USDT")
                bot = FakeBot()
                bot.network_fail = True
                admin = SimpleNamespace(id=123, username="admin", full_name="Admin")
                result = await main.publish_application(bot, main.db.get(number), admin)
                self.assertIn("неизвестен", result)
                self.assertEqual(main.db.get(number)["status"], "unknown")
                self.assertFalse(main.db.claim_publication(number))
                self.assertTrue(main.db.approve_existing_post(number, 123, "@admin", 99))
                self.assertEqual(main.db.get(number)["status"], "approved")
                self.assertEqual(bot.posts, 1)
            finally:
                main.db = original_db


if __name__ == "__main__":
    unittest.main()
