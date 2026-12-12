import asyncio
import os
import tempfile
import unittest
from datetime import datetime, timezone

os.environ.setdefault("BOT_TOKEN", "123456:test")
os.environ.setdefault("ADMIN_IDS", "123")
os.environ.setdefault("ADMIN_CHAT_ID", "123")
os.environ.setdefault("PROFIT_CHAT_ID", "-100222")
os.environ.setdefault("PROFIT_THREAD_ID", "27")
os.environ.setdefault("CURRENCY", "₽")

from aiogram import Bot, Dispatcher
from aiogram.client.session.base import BaseSession
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.storage.memory import SimpleEventIsolation
from aiogram.types import CallbackQuery, Chat, Message, Update, User, Video

import main
from database import Database


class TelegramSession(BaseSession):
    """Exercise real aiogram routing and FSM without contacting Telegram."""

    def __init__(self):
        super().__init__()
        self.calls = []
        self.messages = []
        self.counter = 100
        self.expired_callback = False
        self.bot_user = User(id=123456, is_bot=True, first_name="Test", username="test_bot")

    async def close(self):
        pass

    async def stream_content(self, *args, **kwargs):
        if False:
            yield b""

    async def make_request(self, bot, method, timeout=None):
        self.calls.append(method)
        name = type(method).__name__
        if name == "GetMe":
            return self.bot_user
        if name == "AnswerCallbackQuery":
            if self.expired_callback:
                self.expired_callback = False
                raise TelegramBadRequest(method, "query is too old")
            return True
        if name in {"SendMessage", "SendVideo", "EditMessageCaption", "EditMessageReplyMarkup"}:
            self.counter += 1
            chat_id = int(method.chat_id)
            message = Message(
                message_id=self.counter,
                date=datetime.now(timezone.utc),
                chat=Chat(id=chat_id, type="private" if chat_id > 0 else "supergroup"),
                from_user=self.bot_user,
                text=getattr(method, "text", None),
                caption=getattr(method, "caption", None),
                video=Video(file_id="video-id", file_unique_id="unique", width=100, height=100, duration=1)
                if name == "SendVideo" else None,
            )
            if name.startswith("Send"):
                self.messages.append(message)
            await asyncio.sleep(0)
            return message
        return True


class DialogueTests(unittest.IsolatedAsyncioTestCase):
    async def test_full_dialogue_and_competing_updates(self):
        with tempfile.TemporaryDirectory() as folder:
            original_db = main.db
            main.db = Database(folder + "/test.sqlite3")
            main.db.initialize()
            session = TelegramSession()
            bot = Bot(main.config.bot_token, session=session)
            dispatcher = Dispatcher(events_isolation=SimpleEventIsolation())
            dispatcher.include_router(main.router)
            worker = User(id=7, is_bot=False, first_name="Имя <без username>")
            admin = User(id=next(iter(main.config.admin_ids)), is_bot=False, first_name="Admin")
            stranger = User(id=9999, is_bot=False, first_name="Stranger")
            update_id = 0

            async def send(user, text=None, video=False, chat_id=None, reply=None):
                nonlocal update_id
                update_id += 1
                chat_id = chat_id or user.id
                message = Message(
                    message_id=update_id, date=datetime.now(timezone.utc),
                    chat=Chat(id=chat_id, type="private" if chat_id > 0 else "supergroup"),
                    from_user=user, text=text, reply_to_message=reply,
                    video=Video(file_id="video-id", file_unique_id="unique", width=100, height=100, duration=1)
                    if video else None,
                )
                await dispatcher.feed_update(bot, Update(update_id=update_id, message=message))

            async def click(user, data, message):
                nonlocal update_id
                update_id += 1
                await dispatcher.feed_update(bot, Update(
                    update_id=update_id,
                    callback_query=CallbackQuery(id=str(update_id), from_user=user,
                                                 chat_instance="test", data=data, message=message),
                ))

            def last(chat_id):
                return next(message for message in reversed(session.messages) if message.chat.id == chat_id)

            async def make_application():
                await send(worker, "/start")
                await click(worker, "worker:new", last(worker.id))
                await send(worker, "100,50")
                await send(worker, "Это не видео")
                await asyncio.gather(send(worker, video=True), send(worker, video=True))
                preview = next(m for m in reversed(session.messages) if m.chat.id == worker.id and m.video)
                self.assertIn("70.35", preview.caption)
                self.assertIn("&lt;без username&gt;", preview.caption)
                session.expired_callback = True
                await asyncio.gather(click(worker, "worker:send", preview), click(worker, "worker:send", preview))
                return last(main.config.admin_chat_id)

            try:
                card = await make_application()
                self.assertEqual(len(main.db.list_by_worker(worker.id)), 1)
                await click(stranger, "admin:accept:1", card)
                self.assertEqual(main.db.get(1)["status"], "pending")
                await click(admin, "admin:reject:1", card)
                prompt = last(main.config.admin_chat_id)
                await send(admin, "Обычный разговор", chat_id=main.config.admin_chat_id)
                self.assertEqual(main.db.get(1)["status"], "pending")
                await send(admin, "Причина <отказа>", chat_id=main.config.admin_chat_id, reply=prompt)
                self.assertEqual(main.db.get(1)["status"], "rejected")
                self.assertFalse(any(m.chat.id == main.config.profit_chat_id for m in session.messages))
                card = await make_application()
                self.assertEqual(len(main.db.list_by_worker(worker.id)), 2)
                await asyncio.gather(click(admin, "admin:accept:2", card), click(admin, "admin:accept:2", card))
                self.assertEqual(main.db.get(2)["status"], "approved")
                posts = [m for m in session.messages if m.chat.id == main.config.profit_chat_id]
                self.assertEqual(len(posts), 1)
                self.assertIn("Новый профит #2", posts[0].caption)
                profit_calls = [call for call in session.calls if type(call).__name__ == "SendVideo"
                                and call.chat_id == main.config.profit_chat_id]
                self.assertEqual(profit_calls[0].message_thread_id, main.config.profit_thread_id)
                admin_calls = [call for call in session.calls if type(call).__name__ == "SendVideo"
                               and call.chat_id == main.config.admin_chat_id]
                self.assertTrue(admin_calls)
                self.assertTrue(all(call.message_thread_id is None for call in admin_calls))
            finally:
                await dispatcher.fsm.close()
                dispatcher.sub_routers.remove(main.router)
                main.router._parent_router = None
                main.db = original_db
                await bot.session.close()


if __name__ == "__main__":
    unittest.main()
