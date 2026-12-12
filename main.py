import asyncio
import fcntl
import html
import logging
import re
from decimal import Decimal, localcontext
from pathlib import Path
from weakref import WeakValueDictionary

from aiogram import Bot, Dispatcher, F, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ChatType, ParseMode
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest, TelegramForbiddenError
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import SimpleEventIsolation
from aiogram.types import CallbackQuery, ForceReply, InlineKeyboardButton, InlineKeyboardMarkup, Message

from config import load_config
from database import Database

config = load_config()
db = Database(config.database)
router = Router()
worker_locks = WeakValueDictionary()
logger = logging.getLogger(__name__)
AMOUNT_PATTERN = re.compile(r"^(?:\d+(?:[.,]\d*)?|[.,]\d+)$")


class WorkerForm(StatesGroup):
    amount = State()
    video = State()
    preview = State()


class AdminForm(StatesGroup):
    reason = State()


def fmt(value: Decimal) -> str:
    rendered = format(value, "f")
    return rendered.rstrip("0").rstrip(".") if "." in rendered else rendered


def parse_amount(raw: str) -> Decimal:
    value = raw.strip()
    if len(value) > 40 or not AMOUNT_PATTERN.fullmatch(value):
        raise ValueError("Укажи сумму числом, например 100 или 100,50.")
    amount = Decimal(value.replace(",", "."))
    if amount <= 0:
        raise ValueError("Сумма должна быть больше нуля.")
    return amount


def worker_share(amount: Decimal) -> str:
    with localcontext() as context:
        context.prec = 100
        return fmt(amount * Decimal("0.70"))


def worker_name(user) -> str:
    return "@" + user.username if user.username else user.full_name


def esc(value) -> str:
    return html.escape(str(value), quote=False)


def parse_id(value: str):
    if not value.isascii() or not value.isdecimal() or len(value) > 19:
        return None
    number = int(value)
    return number if 0 < number < 2**63 else None


def currency_of(row) -> str:
    return row.get("currency") or config.currency


def short_text(value: str, max_units: int) -> str:
    """Bound Telegram captions, including names and reasons containing emoji."""
    encoded = value.encode("utf-16-le")
    if len(encoded) <= max_units * 2:
        return value
    return encoded[: (max_units - 1) * 2].decode("utf-16-le", errors="ignore") + "…"


async def acknowledge(call: CallbackQuery, text=None, **kwargs):
    # Expired callback acknowledgments must not interrupt a saved application.
    try:
        await call.answer(text, **kwargs)
    except TelegramAPIError:
        logger.warning("Не удалось ответить на callback %s", call.id)


def worker_lock(user_id: int) -> asyncio.Lock:
    lock = worker_locks.get(user_id)
    if lock is None:
        lock = asyncio.Lock()
        worker_locks[user_id] = lock
    return lock


def main_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Подать заявку на выплату", callback_data="worker:new")]
    ])


def preview_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Отправить", callback_data="worker:send")],
        [InlineKeyboardButton(text="Изменить", callback_data="worker:edit"),
         InlineKeyboardButton(text="Отмена", callback_data="worker:cancel")],
    ])


def admin_keyboard(application_id):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Принять", callback_data=f"admin:accept:{application_id}"),
         InlineKeyboardButton(text="Отклонить", callback_data=f"admin:reject:{application_id}")]
    ])


def admin_caption(row):
    caption = (
        f"Заявка #{row['id']}\n"
        f"Воркер: {esc(short_text(row['worker_name'], 128))}\n"
        f"Telegram ID: <code>{row['worker_id']}</code>\n"
        f"Сумма профита: {row['amount']} {esc(currency_of(row))}\n"
        f"Доля воркера (70%): {row['share']} {esc(currency_of(row))}"
    )
    if row["status"] == "approved":
        caption += f"\n\n✅ Принял: {esc(short_text(row['decided_name'], 128))} (ID {row['decided_by']})"
    elif row["status"] == "rejected":
        caption += f"\n\n❌ Отклонил: {esc(short_text(row['decided_name'], 128))} (ID {row['decided_by']})\nПричина: {esc(short_text(row['rejection_reason'], 240))}"
    elif row["status"] == "unknown":
        caption += "\n\n⚠️ Результат публикации неизвестен. Проверь группу: /confirm_post или /retry."
    return caption


def profit_caption(row):
    return (
        f"Новый профит #{row['id']}\n\n"
        f"Воркер: {esc(row['worker_name'])}\n"
        f"Сумма профита: {row['amount']} {esc(currency_of(row))}\n"
        f"Доля воркера (70%): {row['share']} {esc(currency_of(row))}"
    )


async def sync_admin_card(bot: Bot, row):
    if not row["admin_message_id"]:
        return
    try:
        await bot.edit_message_caption(
            chat_id=row["admin_chat_id"],
            message_id=row["admin_message_id"],
            caption=admin_caption(row),
            reply_markup=admin_keyboard(row["id"]) if row["status"] == "pending" else None,
        )
    except TelegramAPIError:
        logger.exception("Не удалось обновить карточку заявки #%s", row["id"])


async def send_admin_card(bot: Bot, row):
    message = await bot.send_video(
        config.admin_chat_id, row["video_file_id"], caption=admin_caption(row),
        reply_markup=admin_keyboard(row["id"]) if row["status"] == "pending" else None,
    )
    db.set_admin_message(row["id"], message.chat.id, message.message_id)
    if row["admin_message_id"]:
        try:
            await bot.edit_message_reply_markup(
                chat_id=row["admin_chat_id"], message_id=row["admin_message_id"], reply_markup=None,
            )
        except TelegramAPIError:
            logger.exception("Не удалось убрать кнопки старой карточки заявки #%s", row["id"])


@router.message(CommandStart(), F.chat.type == ChatType.PRIVATE)
async def start(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("Привет! Здесь можно подать заявку на выплату.", reply_markup=main_keyboard())


@router.message(Command("help"), F.chat.type == ChatType.PRIVATE)
async def help_message(message: Message):
    await message.answer(
        "/start — подать заявку\n/status — последние заявки\n/cancel — отменить текущий ввод\n\n"
        "Укажи полную сумму профита и пришли видео. После одобрения видео и имя появятся в группе профитов."
    )


@router.message(Command("cancel"), F.chat.type == ChatType.PRIVATE)
async def cancel_form(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("Текущий ввод отменён. Отправленные заявки сохранены.", reply_markup=main_keyboard())


@router.message(Command("status"), F.chat.type == ChatType.PRIVATE)
async def worker_status(message: Message):
    rows = db.list_by_worker(message.from_user.id)
    if not rows:
        await message.answer("У тебя пока нет отправленных заявок. Нажми /start, чтобы подать заявку.")
        return
    names = {
        "pending": "На рассмотрении", "publishing": "Публикуется",
        "approved": "Одобрена", "rejected": "Отклонена", "unknown": "Публикация проверяется",
    }
    lines = ["Последние заявки:"]
    for row in rows:
        line = f"#{row['id']} — {names[row['status']]} — {row['share']} {currency_of(row)}"
        if row["status"] == "rejected":
            line += f". Причина: {row['rejection_reason']}"
        lines.append(line)
    # A reason may contain 400 emoji; send each entry separately to stay below 4096 UTF-16 units.
    await message.answer(lines[0], parse_mode=None)
    for line in lines[1:]:
        await message.answer(line, parse_mode=None)


@router.callback_query(F.data == "worker:new")
async def begin(call: CallbackQuery, state: FSMContext):
    if call.message.chat.type != ChatType.PRIVATE:
        await acknowledge(call, "Открой бота в личных сообщениях.", show_alert=True)
        return
    async with worker_lock(call.from_user.id):
        await state.clear()
        await state.set_state(WorkerForm.amount)
    await acknowledge(call)
    await call.message.answer("Укажи полную сумму профита. Можно использовать точку или запятую.")


@router.message(WorkerForm.amount, F.chat.type == ChatType.PRIVATE)
async def receive_amount(message: Message, state: FSMContext):
    try:
        amount = parse_amount(message.text or "")
    except ValueError as error:
        await message.answer(str(error))
        return
    await state.update_data(amount=fmt(amount), share=worker_share(amount))
    await state.set_state(WorkerForm.video)
    await message.answer("Теперь пришли видео профита именно как видеофайл Telegram.")


@router.message(WorkerForm.video, F.chat.type == ChatType.PRIVATE)
async def receive_video(message: Message, state: FSMContext):
    if not message.video:
        await message.answer("Нужно прислать видео. Сумма сохранена, попробуй ещё раз.")
        return
    data = await state.get_data()
    await state.update_data(video_file_id=message.video.file_id)
    caption = (
        f"Предпросмотр заявки\n\n"
        f"Воркер: {esc(worker_name(message.from_user))}\n"
        f"Сумма профита — {data['amount']} {esc(config.currency)}\n"
        f"Твоя доля (70%) — {data['share']} {esc(config.currency)}\n\n"
        "После одобрения видео и имя появятся в группе профитов."
    )
    try:
        preview = await message.answer_video(message.video.file_id, caption=caption, reply_markup=preview_keyboard())
    except TelegramAPIError:
        logger.exception("Не удалось показать предпросмотр воркеру %s", message.from_user.id)
        await message.answer("Не удалось показать видео. Попробуй отправить его ещё раз; сумма сохранена.")
        return
    await state.set_state(WorkerForm.preview)
    await state.update_data(preview_message_id=preview.message_id)


@router.message(WorkerForm.preview, F.chat.type == ChatType.PRIVATE)
async def preview_hint(message: Message):
    await message.answer("Используй кнопки под предпросмотром: «Отправить», «Изменить» или «Отмена». Отменить ввод: /cancel.")


@router.callback_query(F.data == "worker:edit")
async def edit_preview(call: CallbackQuery, state: FSMContext):
    async with worker_lock(call.from_user.id):
        await _edit_preview(call, state)


async def _edit_preview(call: CallbackQuery, state: FSMContext):
    if await state.get_state() != WorkerForm.preview.state:
        await acknowledge(call, "Предпросмотр уже недействителен.", show_alert=True)
        return
    data = await state.get_data()
    if call.message.message_id != data.get("preview_message_id"):
        await acknowledge(call, "Этот предпросмотр уже недействителен.", show_alert=True)
        return
    await state.clear()
    await state.set_state(WorkerForm.amount)
    await remove_preview_buttons(call)
    await acknowledge(call)
    await call.message.answer("Укажи новую полную сумму профита, затем пришли видео ещё раз.")


@router.callback_query(F.data == "worker:cancel")
async def cancel_preview(call: CallbackQuery, state: FSMContext):
    async with worker_lock(call.from_user.id):
        await _cancel_preview(call, state)


async def _cancel_preview(call: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    if await state.get_state() != WorkerForm.preview.state or call.message.message_id != data.get("preview_message_id"):
        await acknowledge(call, "Этот предпросмотр уже недействителен.", show_alert=True)
        return
    await state.clear()
    await remove_preview_buttons(call)
    await acknowledge(call, "Заявка отменена.")
    await call.message.answer("Заявка отменена.", reply_markup=main_keyboard())


@router.callback_query(F.data == "worker:send")
async def submit(call: CallbackQuery, state: FSMContext, bot: Bot):
    async with worker_lock(call.from_user.id):
        await _submit_locked(call, state, bot)


async def remove_preview_buttons(call: CallbackQuery):
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramAPIError:
        logger.exception("Не удалось убрать кнопки предпросмотра у воркера %s", call.from_user.id)


async def _submit_locked(call: CallbackQuery, state: FSMContext, bot: Bot):
    if await state.get_state() != WorkerForm.preview.state:
        await acknowledge(call, "Эта заявка уже отправлена или отменена.", show_alert=True)
        return
    data = await state.get_data()
    if call.message.message_id != data.get("preview_message_id"):
        await acknowledge(call, "Этот предпросмотр уже недействителен.", show_alert=True)
        return
    if not all(key in data for key in ("amount", "share", "video_file_id")):
        await acknowledge(call, "Данные заявки потеряны. Начни заново.", show_alert=True)
        return
    application_id = db.create(
        call.from_user.id, worker_name(call.from_user), data["video_file_id"],
        data["amount"], data["share"], config.currency,
    )
    await state.clear()
    await remove_preview_buttons(call)
    row = db.get(application_id)
    await acknowledge(call)
    await notify_worker(bot, row, f"Заявка #{application_id}. Статус: На рассмотрении.")
    try:
        await send_admin_card(bot, row)
    except TelegramAPIError:
        logger.exception("Не удалось доставить заявку #%s в админский чат", application_id)
        await notify_worker(bot, row,
            f"Заявка #{application_id} сохранена, но не доставлена в админский чат. Сообщи администратору номер заявки.")


def authorized(call: CallbackQuery) -> bool:
    return bool(call.from_user and call.from_user.id in config.admin_ids
                and call.message and call.message.chat.id == config.admin_chat_id)


async def notify_worker(bot: Bot, row, text: str):
    try:
        await bot.send_message(row["worker_id"], text, parse_mode=None)
    except TelegramAPIError:
        logger.exception("Не удалось уведомить воркера о заявке #%s", row["id"])


async def publish_application(bot: Bot, row, admin_user):
    if not db.claim_publication(row["id"]):
        current = db.get(row["id"])
        if current and current["status"] == "unknown":
            return f"Публикация заявки #{row['id']} неясна. Проверь группу: /confirm_post или /retry."
        return "Заявку уже рассматривают или решение принято."
    try:
        posted = await bot.send_video(
            config.profit_chat_id, row["video_file_id"], caption=profit_caption(row),
            message_thread_id=config.profit_thread_id,
        )
    except (TelegramBadRequest, TelegramForbiddenError) as error:
        db.publication_failed(row["id"])
        return f"Не удалось опубликовать: {error}. Исправь доступ бота и нажми «Принять» снова."
    except TelegramAPIError as error:
        # A timeout or network error can occur after Telegram accepted the post.
        db.publication_unknown(row["id"])
        await sync_admin_card(bot, db.get(row["id"]))
        return f"Результат публикации неизвестен: {error}. Проверь группу, затем /confirm_post или /retry {row['id']}."
    db.approve(row["id"], admin_user.id, worker_name(admin_user), posted.message_id)
    updated = db.get(row["id"])
    await sync_admin_card(bot, updated)
    await notify_worker(bot, updated, f"Заявка #{row['id']} одобрена. Твоя доля — {row['share']} {currency_of(row)}")
    return f"Заявка #{row['id']} одобрена и опубликована."


@router.callback_query(F.data.startswith("admin:accept:"))
async def accept(call: CallbackQuery, bot: Bot):
    if not authorized(call):
        await acknowledge(call, "Решение могут принимать только администраторы.", show_alert=True)
        return
    application_id = parse_id(call.data.rsplit(":", 1)[1])
    if application_id is None:
        await acknowledge(call, "Некорректный номер заявки.", show_alert=True)
        return
    row = db.get(application_id)
    if not row:
        await acknowledge(call, "Заявка не найдена.", show_alert=True)
        return
    await acknowledge(call, "Обрабатываю заявку…")
    result = await publish_application(bot, row, call.from_user)
    try:
        await call.message.answer(result, parse_mode=None)
    except TelegramAPIError:
        logger.exception("Не удалось сообщить администратору результат по заявке #%s", application_id)


@router.callback_query(F.data.startswith("admin:reject:"))
async def ask_reason(call: CallbackQuery, state: FSMContext):
    if not authorized(call):
        await acknowledge(call, "Решение могут принимать только администраторы.", show_alert=True)
        return
    application_id = parse_id(call.data.rsplit(":", 1)[1])
    if application_id is None:
        await acknowledge(call, "Некорректный номер заявки.", show_alert=True)
        return
    row = db.get(application_id)
    if not row or row["status"] != "pending":
        await acknowledge(call, "Заявку уже рассматривают или решение принято.", show_alert=True)
        return
    prompt = await call.message.answer(
        f"Напиши причину отказа по заявке #{application_id} ответом на это сообщение. Отмена: /cancel_reject",
        reply_markup=ForceReply(),
    )
    await state.set_state(AdminForm.reason)
    await state.update_data(application_id=application_id, prompt_id=prompt.message_id)
    await acknowledge(call)


@router.message(AdminForm.reason, Command("cancel_reject"))
async def cancel_rejection(message: Message, state: FSMContext):
    if message.chat.id != config.admin_chat_id or not message.from_user or message.from_user.id not in config.admin_ids:
        return
    await state.clear()
    await message.answer("Ввод причины отменён. Заявка осталась на рассмотрении.")


@router.message(AdminForm.reason, F.reply_to_message)
async def receive_reason(message: Message, state: FSMContext, bot: Bot):
    if message.chat.id != config.admin_chat_id or not message.from_user or message.from_user.id not in config.admin_ids:
        return
    data = await state.get_data()
    application_id = data.get("application_id")
    if not message.reply_to_message or message.reply_to_message.message_id != data.get("prompt_id"):
        return
    reason = (message.text or "").strip()
    if reason.startswith("/"):
        return
    if not reason or len(reason) > 400:
        await message.answer("Напиши причину текстом до 400 символов.")
        return
    await state.clear()
    if not db.reject(application_id, message.from_user.id, worker_name(message.from_user), reason):
        await message.answer("Заявку уже рассматривают или решение принято.")
        return
    row = db.get(application_id)
    await sync_admin_card(bot, row)
    await notify_worker(bot, row, f"Заявка #{application_id} отклонена. Причина: {reason}")
    await message.answer(f"Заявка #{application_id} отклонена.")


@router.message(Command("card"))
async def resend_card(message: Message, bot: Bot):
    if message.chat.id != config.admin_chat_id or not message.from_user or message.from_user.id not in config.admin_ids:
        return
    try:
        parts = (message.text or "").split()
        application_id = parse_id(parts[1]) if len(parts) == 2 else None
        if application_id is None:
            raise ValueError
    except (IndexError, ValueError):
        await message.answer("Использование: /card 42")
        return
    row = db.get(application_id)
    if not row:
        await message.answer("Заявка не найдена.")
        return
    try:
        await send_admin_card(bot, row)
    except TelegramAPIError as error:
        await message.answer(f"Не удалось отправить карточку #{application_id}: {esc(error)}")
        return
    await message.answer(f"Карточка заявки #{application_id} отправлена.")


@router.message(Command("pending"))
async def pending_list(message: Message):
    if message.chat.id != config.admin_chat_id or not message.from_user or message.from_user.id not in config.admin_ids:
        return
    rows = db.list_actionable()
    if not rows:
        await message.answer("Заявок, ожидающих решения или проверки публикации, нет.")
        return
    lines = ["Последние заявки, требующие действий:"]
    for row in rows:
        status = "ожидает решения" if row["status"] == "pending" else "проверь публикацию"
        lines.append(f"#{row['id']} — {esc(row['worker_name'])} — {status}")
    await message.answer("\n".join(lines))


@router.message(Command("retry"))
async def retry_unknown(message: Message, bot: Bot):
    if message.chat.id != config.admin_chat_id or not message.from_user or message.from_user.id not in config.admin_ids:
        return
    try:
        parts = (message.text or "").split()
        application_id = parse_id(parts[1]) if len(parts) == 2 else None
        if application_id is None:
            raise ValueError
    except (IndexError, ValueError):
        await message.answer("Использование: /retry 42. Сначала проверь группу на наличие поста.")
        return
    row = db.get(application_id)
    if not row or row["status"] != "unknown":
        await message.answer("Заявка не найдена или повтор не требуется.")
        return
    if not db.reset_unknown(application_id):
        await message.answer("Статус уже изменился. Проверь карточку заявки.")
        return
    await sync_admin_card(bot, db.get(application_id))
    await message.answer(f"Повтор для заявки #{application_id} разрешён. Теперь нажми «Принять».")


@router.message(Command("confirm_post"))
async def confirm_post(message: Message, bot: Bot):
    if message.chat.id != config.admin_chat_id or not message.from_user or message.from_user.id not in config.admin_ids:
        return
    parts = (message.text or "").split()
    if len(parts) != 3 or not all(parse_id(part) for part in parts[1:]):
        await message.answer("Использование: /confirm_post НОМЕР_ЗАЯВКИ ID_ПОСТА. Сначала проверь видео в группе.")
        return
    application_id, post_id = map(int, parts[1:])
    if application_id <= 0 or post_id <= 0:
        await message.answer("Номер заявки и ID поста должны быть положительными.")
        return
    row = db.get(application_id)
    if not row or row["status"] != "unknown":
        await message.answer("Заявка не найдена или её статус не требует подтверждения.")
        return
    if not db.approve_existing_post(application_id, message.from_user.id, worker_name(message.from_user), post_id):
        await message.answer("Статус заявки уже изменился.")
        return
    updated = db.get(application_id)
    await sync_admin_card(bot, updated)
    await notify_worker(bot, updated, f"Заявка #{application_id} одобрена. Твоя доля — {updated['share']} {currency_of(updated)}")
    await message.answer(f"Заявка #{application_id} отмечена одобренной без нового поста.")


@router.message(F.chat.type == ChatType.PRIVATE)
async def private_fallback(message: Message):
    await message.answer("Чтобы подать заявку, нажми /start. Посмотреть свои заявки: /status. Справка: /help.")


async def main():
    logging.basicConfig(level=logging.INFO)
    Path(config.database).parent.mkdir(parents=True, exist_ok=True)
    with open(config.database + ".lock", "a+") as lock_file:
        try:
            fcntl.flock(lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise RuntimeError("Бот с этой базой уже запущен") from error
        db.initialize()
        db.mark_interrupted_publications()
        bot = Bot(config.bot_token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
        dispatcher = Dispatcher(events_isolation=SimpleEventIsolation())
        dispatcher.include_router(router)
        try:
            await bot.delete_webhook(drop_pending_updates=False)
            await dispatcher.start_polling(bot)
        finally:
            await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
