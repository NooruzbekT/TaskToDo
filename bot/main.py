import asyncio, os, logging, aiohttp
from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart, Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import Message
from dotenv import load_dotenv
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
from zoneinfo import ZoneInfo
from datetime import datetime

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
BASE_URL = os.getenv("BACKEND_BASE_URL", "http://127.0.0.1:8000/api")
BOT_SECRET = os.getenv("BOT_SECRET")

logging.basicConfig(level=logging.INFO)
bot = Bot(BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())

ALMATY_TZ = ZoneInfo("Asia/Almaty")

MONTHS_RU = {
    1: "января", 2: "февраля", 3: "марта", 4: "апреля",
    5: "мая", 6: "июня", 7: "июля", 8: "августа",
    9: "сентября", 10: "октября", 11: "ноября", 12: "декабря",
}

def _part_of_day(hour: int) -> str:
    if 5 <= hour < 12: return "утра"
    if 12 <= hour < 18: return "дня"
    if 18 <= hour < 23: return "вечера"
    return "ночи"

def fmt_deadline(iso_dt: str | None) -> str:
    if not iso_dt:
        return "—"
    try:
        s = iso_dt.replace("Z", "+00:00") if iso_dt.endswith("Z") else iso_dt
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=ZoneInfo("UTC"))
        dt_local = dt.astimezone(ALMATY_TZ)
        return f"{dt_local.day} {MONTHS_RU[dt_local.month]} {dt_local.year}, {dt_local:%H:%M} ({_part_of_day(dt_local.hour)}), Алматы"
    except Exception:
        return iso_dt

def _chunk_text(text: str, limit: int = 4000):
    if len(text) <= limit:
        return [text]
    parts, buf, size = [], [], 0
    for line in text.split("\n"):
        if size + len(line) + 1 > limit:
            parts.append("\n".join(buf)); buf=[line]; size=len(line)+1
        else:
            buf.append(line); size += len(line) + 1
    if buf: parts.append("\n".join(buf))
    return parts

async def _get_me(session, chat_id: int):
    return await _get(session, "/bot/me", params={"telegram_chat_id": chat_id})

def _assignee_label(t: dict) -> str:
    email = t.get("assignee_email")
    if email:
        return email
    assignee = t.get("assignee")
    if isinstance(assignee, dict) and assignee.get("id"):
        return f"user#{assignee['id']}"
    if isinstance(assignee, int):
        return f"user#{assignee}"
    return "не назначен"

def _creator_label(t: dict) -> str:
    c = t.get("created_by")
    if isinstance(c, dict):
        return c.get("email") or f"user#{c.get('id')}" if c.get("id") else "—"
    return "—"

def _list_name(t: dict) -> str:
    return t.get("list_name") or (t.get("list") or {}).get("name") or "без списка"

async def _get(session, path, params=None):
    headers = {"X-Bot-Secret": BOT_SECRET}
    async with session.get(f"{BASE_URL}{path}", params=params, headers=headers, timeout=20) as r:
        r.raise_for_status()
        return await r.json()

async def _post(session, path, json=None):
    headers = {"X-Bot-Secret": BOT_SECRET, "Content-Type": "application/json"}
    async with session.post(f"{BASE_URL}{path}", json=json, headers=headers, timeout=20) as r:
        r.raise_for_status()
        return await r.json()

@dp.message(CommandStart())
async def start(message: Message):
    await message.answer(
        "Привет! Связь аккаунта:\n"
        "1) В вебе «Привязать Telegram» — получи код\n"
        "2) Введи: /link <код>\n\n"
        "Команды:\n"
        "• /tasks — мои задачи\n"
        "• /done <id> — завершить задачу\n"
        "• /lists — списки (админ)\n"
        "• /delegated — задачи, назначенные мной (админ)"
    )
class LinkStates(StatesGroup):
    waiting_code = State()


@dp.message(Command("link"))
async def link(message: Message, state: FSMContext):
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2:
        await state.set_state(LinkStates.waiting_code)
        await message.answer("Ок, пришли пин-код одним сообщением (например: 135423).")
        return

    code = parts[1].strip()
    await do_link(message, code)

@dp.message(LinkStates.waiting_code)
async def link_waiting_code(message: Message, state: FSMContext):
    code = message.text.strip()
    await do_link(message, code)
    await state.clear()

async def do_link(message: Message, code: str):
    payload = {
        "code": code,
        "telegram_user_id": message.from_user.id,
        "telegram_chat_id": message.chat.id,
        "username": message.from_user.username or "",
    }
    try:
        async with aiohttp.ClientSession() as s:
            await _post(s, "/bot/link-by-code/", json=payload)
        await message.answer("✅ Аккаунт привязан! Команды: /tasks, /done <id>")
    except Exception as e:
        logging.exception(e)
        await message.answer("❌ Не удалось привязать. Проверь код или срок его действия.")

@dp.message(Command("tasks"))
async def tasks(message: Message):
    try:
        async with aiohttp.ClientSession() as s:
            data = await _get(s, "/bot/tasks", params={"telegram_chat_id": message.chat.id})
        tasks = data.get("tasks", [])
        if not tasks:
            await message.answer("🟢 У тебя нет задач.")
            return

        lines = ["👤 Мои задачи", ""]
        for t in tasks:
            status = "✅" if t.get("is_done") else "⏳"
            dl = fmt_deadline(t.get("due_at"))
            list_name = t.get("list_name") or "без списка"
            creator = t.get("created_by_email") or "—"
            lines.append(f"{status} {t.get('id')}: {t.get('title','—')}")
            lines.append(f"• Дедлайн: {dl}")
            lines.append(f"• Список: {list_name}")
            lines.append(f"• Кто назначил: {creator}")
            lines.append("")
        for chunk in _chunk_text("\n".join(lines).strip()):
            await message.answer(chunk)
    except Exception as e:
        logging.exception(e)
        await message.answer("❌ Не удалось получить задачи.")


@dp.message(Command("lists"))
async def lists(message: Message):
    try:
        async with aiohttp.ClientSession() as s:
            me = await _get_me(s, message.chat.id)
            if not me.get("is_admin"):
                await message.answer("⛔ Команда доступна только администратору.")
                return
            payload = {"telegram_chat_id": message.chat.id}
            resp = await _get(s, "/bot/lists", params=payload)

        lists = resp.get("lists", [])
        if not lists:
            await message.answer("Списков пока нет.")
            return
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=f"{i+1}. {lst['name']}", callback_data=f"list:{lst['id']}")]
            for i, lst in enumerate(lists)
        ])
        await message.answer("📁 Выбери список задач:", reply_markup=kb)
    except Exception as e:
        logging.exception(e)
        await message.answer("❌ Не удалось получить списки.")


@dp.callback_query(F.data.startswith("list:"))
async def list_view(call: CallbackQuery):
    list_id = call.data.split(":")[1]
    try:
        async with aiohttp.ClientSession() as s:
            me = await _get_me(s, call.message.chat.id)
            if not me.get("is_admin"):
                await call.answer("Только для админа.", show_alert=True)
                return
            resp = await _get(s, f"/bot/lists/{list_id}/tasks", params={"telegram_chat_id": call.message.chat.id})

        tasks = resp.get("tasks", [])
        if not tasks:
            await call.message.edit_text(f"📁 Список #{list_id}\n\nПусто.")
            await call.answer()
            return

        title = f"📁 Список #{list_id} — задачи"
        lines = [title, ""]
        for t in tasks:
            status = "✅" if t.get("is_done") else "⏳"
            dl = fmt_deadline(t.get("due_at"))
            assignee_id = t.get("assignee")
            assignee_email = t.get("assignee_email")
            assignee_label = assignee_email or (f"user#{assignee_id}" if assignee_id else "не назначен")
            creator_email = t.get("created_by_email") or "—"

            lines.append(f"{status} {t.get('id')}: {t.get('title', '—')}")
            lines.append(f"• Дедлайн: {dl}")
            lines.append(f"• Исполнитель: {assignee_label}")
            lines.append(f"• Кто назначил: {creator_email}")
            lines.append("")
        text = "\n".join(lines).strip()
        chunks = _chunk_text(text)
        await call.message.edit_text(chunks[0])
        for extra in chunks[1:]:
            await call.message.answer(extra)
        await call.answer()
    except Exception as e:
        logging.exception(e)
        await call.answer("Ошибка загрузки задач.", show_alert=True)


@dp.message(Command("delegated"))
async def delegated(message: Message):
    try:
        async with aiohttp.ClientSession() as s:
            me = await _get_me(s, message.chat.id)
            if not me.get("is_admin"):
                await message.answer("⛔ Команда доступна только администратору.")
                return
            resp = await _get(s, "/bot/delegated", params={"telegram_chat_id": message.chat.id})

        tasks = resp.get("tasks", [])
        if not tasks:
            await message.answer("📝 У тебя нет задач, назначенных тобой.")
            return
        lines = ["📝 Задачи, назначенные мной", ""]
        for t in tasks:
            status = "✅" if t.get("is_done") else "⏳"
            dl = fmt_deadline(t.get("due_at"))
            list_name = t.get("list_name") or "без списка"

            assignee_id = t.get("assignee")
            assignee_email = t.get("assignee_email")
            assignee_label = assignee_email or (f"user#{assignee_id}" if assignee_id else "не назначен")

            lines.append(f"{status} {t.get('id')}: {t.get('title', '—')}")
            lines.append(f"• Список: {list_name}")
            lines.append(f"• Исполнитель: {assignee_label}")
            lines.append(f"• Дедлайн: {dl}")
            lines.append("")
        for chunk in _chunk_text("\n".join(lines).strip()):
            await message.answer(chunk)
    except Exception as e:
        logging.exception(e)
        await message.answer("❌ Не удалось получить список назначенных задач.")



@dp.message(Command("done"))
async def done(message: Message):
    parts = message.text.split()
    if len(parts) < 2 or not parts[1].isdigit():
        await message.answer("Использование: /done <task_id>")
        return
    task_id = int(parts[1])
    try:
        async with aiohttp.ClientSession() as s:
            await _post(s, f"/bot/{task_id}/complete/", {"telegram_chat_id": message.chat.id})
        await message.answer(f"✅ Задача {task_id} завершена.")
    except Exception as e:
        logging.exception(e)
        await message.answer("❌ Не удалось завершить задачу.")

async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
