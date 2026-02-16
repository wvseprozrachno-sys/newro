import logging

from aiogram import Bot, Dispatcher, Router, F
from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from config import BOT_TOKEN, ADMIN_ID
from database import (
    add_channel,
    remove_channel,
    toggle_channel,
    get_channels,
    get_channel,
    get_setting,
    set_setting,
    get_stats_count,
    get_stats_by_channel,
    get_total_stats,
)
from userbot import refresh_channels, set_auth_code, set_password

log = logging.getLogger("admin_bot")

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()
router = Router()
dp.include_router(router)


# --- Access control ---

def admin_only(func):
    async def wrapper(event, *args, **kwargs):
        user_id = event.from_user.id if hasattr(event, "from_user") else None
        if user_id != ADMIN_ID:
            return
        return await func(event, *args, **kwargs)
    wrapper.__name__ = func.__name__
    return wrapper


# --- FSM States ---

class AddChannelState(StatesGroup):
    waiting_for_channel = State()


class SetCreativityState(StatesGroup):
    waiting_for_value = State()


class SetPromptState(StatesGroup):
    waiting_for_prompt = State()


class SetDelayState(StatesGroup):
    waiting_for_delay = State()


# --- Main menu ---

def main_menu_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📡 Каналы", callback_data="channels")],
        [InlineKeyboardButton(text="⚙️ Настройки", callback_data="settings")],
        [InlineKeyboardButton(text="📊 Статистика", callback_data="stats")],
        [InlineKeyboardButton(text="🔄 Вкл/Выкл бота", callback_data="toggle_bot")],
    ])


@router.message(Command("code"))
@admin_only
async def cmd_code(message: Message):
    """Receive Telethon auth code from admin."""
    parts = message.text.strip().split(maxsplit=1)
    if len(parts) < 2:
        await message.answer("Формат: `/code 12345`", parse_mode="Markdown")
        return
    code = parts[1].strip()
    set_auth_code(code)
    await message.answer(f"✅ Код `{code}` передан в Telethon.", parse_mode="Markdown")


@router.message(Command("password"))
@admin_only
async def cmd_password(message: Message):
    """Receive Telethon 2FA password from admin."""
    parts = message.text.strip().split(maxsplit=1)
    if len(parts) < 2:
        await message.answer("Формат: `/password твой_пароль`", parse_mode="Markdown")
        return
    password = parts[1].strip()
    set_password(password)
    await message.answer("✅ Пароль передан в Telethon.")


@router.message(Command("start"))
@admin_only
async def cmd_start(message: Message):
    enabled = await get_setting("enabled")
    status = "🟢 Активен" if enabled == "1" else "🔴 Остановлен"
    total = await get_total_stats()
    today = await get_stats_count(24)

    await message.answer(
        f"**Нейрокомментинг Бот**\n\n"
        f"Статус: {status}\n"
        f"Комментариев сегодня: {today}\n"
        f"Всего комментариев: {total}\n",
        reply_markup=main_menu_kb(),
        parse_mode="Markdown",
    )


# --- Toggle bot ---

@router.callback_query(F.data == "toggle_bot")
@admin_only
async def toggle_bot(callback: CallbackQuery):
    current = await get_setting("enabled")
    new_val = "0" if current == "1" else "1"
    await set_setting("enabled", new_val)
    status = "🟢 Бот включён" if new_val == "1" else "🔴 Бот выключен"
    await callback.message.edit_text(
        status, reply_markup=main_menu_kb()
    )
    await callback.answer()


# --- Channels ---

@router.callback_query(F.data == "channels")
@admin_only
async def show_channels(callback: CallbackQuery):
    channels = await get_channels()
    if not channels:
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="➕ Добавить канал", callback_data="add_channel")],
            [InlineKeyboardButton(text="◀️ Назад", callback_data="back_main")],
        ])
        await callback.message.edit_text("Каналов нет. Добавьте первый!", reply_markup=kb)
        await callback.answer()
        return

    buttons = []
    for ch in channels:
        status = "🟢" if ch["enabled"] else "🔴"
        buttons.append([
            InlineKeyboardButton(
                text=f"{status} {ch['channel_title']}",
                callback_data=f"ch_{ch['channel_id']}",
            )
        ])
    buttons.append([InlineKeyboardButton(text="➕ Добавить канал", callback_data="add_channel")])
    buttons.append([InlineKeyboardButton(text="◀️ Назад", callback_data="back_main")])

    await callback.message.edit_text(
        "**Каналы:**\n🟢 — активен, 🔴 — выключен",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
        parse_mode="Markdown",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("ch_"))
@admin_only
async def channel_detail(callback: CallbackQuery):
    channel_id = int(callback.data.split("_", 1)[1])
    ch = await get_channel(channel_id)
    if not ch:
        await callback.answer("Канал не найден")
        return

    status = "🟢 Активен" if ch["enabled"] else "🔴 Выключен"
    toggle_text = "Выключить" if ch["enabled"] else "Включить"

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"{'🔴' if ch['enabled'] else '🟢'} {toggle_text}", callback_data=f"toggle_{channel_id}")],
        [InlineKeyboardButton(text="🗑 Удалить", callback_data=f"del_{channel_id}")],
        [InlineKeyboardButton(text="◀️ Назад", callback_data="channels")],
    ])

    await callback.message.edit_text(
        f"**{ch['channel_title']}**\nID: `{ch['channel_id']}`\nСтатус: {status}",
        reply_markup=kb,
        parse_mode="Markdown",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("toggle_"))
@admin_only
async def toggle_channel_cb(callback: CallbackQuery):
    channel_id = int(callback.data.split("_", 1)[1])
    ch = await get_channel(channel_id)
    if ch:
        new_state = not bool(ch["enabled"])
        await toggle_channel(channel_id, new_state)
        await refresh_channels()
    await show_channels(callback)


@router.callback_query(F.data.startswith("del_"))
@admin_only
async def delete_channel_cb(callback: CallbackQuery):
    channel_id = int(callback.data.split("_", 1)[1])
    await remove_channel(channel_id)
    await refresh_channels()
    await callback.answer("Канал удалён")
    await show_channels(callback)


@router.callback_query(F.data == "add_channel")
@admin_only
async def add_channel_start(callback: CallbackQuery, state: FSMContext):
    await state.set_state(AddChannelState.waiting_for_channel)
    await callback.message.edit_text(
        "Перешлите любой пост из канала, который хотите добавить.\n"
        "Или отправьте @username канала.\n\n"
        "/cancel — отмена"
    )
    await callback.answer()


@router.message(AddChannelState.waiting_for_channel)
@admin_only
async def add_channel_process(message: Message, state: FSMContext):
    if message.text and message.text.startswith("/cancel"):
        await state.clear()
        await message.answer("Отменено.", reply_markup=main_menu_kb())
        return

    # Try to get channel from forwarded message
    if message.forward_from_chat:
        chat = message.forward_from_chat
        channel_id = chat.id
        title = chat.title or str(channel_id)
    elif message.text and message.text.startswith("@"):
        # Will resolve via userbot later; for now save username as title
        username = message.text.strip()
        try:
            from userbot import client as ub_client
            entity = await ub_client.get_entity(username)
            channel_id = entity.id
            title = getattr(entity, "title", username)
        except Exception as e:
            await message.answer(f"Не удалось найти канал {username}: {e}")
            return
    else:
        await message.answer("Перешлите пост из канала или отправьте @username")
        return

    added = await add_channel(channel_id, title)
    await state.clear()
    await refresh_channels()

    if added:
        await message.answer(
            f"Канал **{title}** добавлен!",
            reply_markup=main_menu_kb(),
            parse_mode="Markdown",
        )
    else:
        await message.answer(
            f"Канал **{title}** уже в списке.",
            reply_markup=main_menu_kb(),
            parse_mode="Markdown",
        )


# --- Settings ---

@router.callback_query(F.data == "settings")
@admin_only
async def show_settings(callback: CallbackQuery):
    creativity = await get_setting("creativity")
    delay_min = await get_setting("delay_min")
    delay_max = await get_setting("delay_max")
    prompt = await get_setting("prompt")

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"🎨 Креативность: {creativity}", callback_data="set_creativity")],
        [InlineKeyboardButton(text=f"⏱ Задержка: {delay_min}-{delay_max}с", callback_data="set_delay")],
        [InlineKeyboardButton(text="📝 Изменить промпт", callback_data="set_prompt")],
        [InlineKeyboardButton(text="◀️ Назад", callback_data="back_main")],
    ])

    await callback.message.edit_text(
        f"**Настройки:**\n\n"
        f"🎨 Креативность (temperature): `{creativity}`\n"
        f"⏱ Задержка между постом и комментом: `{delay_min}-{delay_max}` сек\n"
        f"📝 Промпт:\n_{prompt[:200]}_",
        reply_markup=kb,
        parse_mode="Markdown",
    )
    await callback.answer()


@router.callback_query(F.data == "set_creativity")
@admin_only
async def set_creativity_start(callback: CallbackQuery, state: FSMContext):
    await state.set_state(SetCreativityState.waiting_for_value)
    await callback.message.edit_text(
        "Отправьте новое значение креативности (от 0.0 до 2.0).\n"
        "0.0 — строго по делу, 1.0 — баланс, 2.0 — максимальный креатив\n\n"
        "/cancel — отмена"
    )
    await callback.answer()


@router.message(SetCreativityState.waiting_for_value)
@admin_only
async def set_creativity_process(message: Message, state: FSMContext):
    if message.text and message.text.startswith("/cancel"):
        await state.clear()
        await message.answer("Отменено.", reply_markup=main_menu_kb())
        return

    try:
        val = float(message.text.strip())
        if not 0.0 <= val <= 2.0:
            raise ValueError
    except (ValueError, TypeError):
        await message.answer("Отправьте число от 0.0 до 2.0")
        return

    await set_setting("creativity", str(val))
    await state.clear()
    await message.answer(
        f"Креативность установлена: `{val}`",
        reply_markup=main_menu_kb(),
        parse_mode="Markdown",
    )


@router.callback_query(F.data == "set_delay")
@admin_only
async def set_delay_start(callback: CallbackQuery, state: FSMContext):
    await state.set_state(SetDelayState.waiting_for_delay)
    await callback.message.edit_text(
        "Отправьте задержку в формате: `мин макс` (в секундах)\n"
        "Например: `30 120`\n\n"
        "/cancel — отмена",
        parse_mode="Markdown",
    )
    await callback.answer()


@router.message(SetDelayState.waiting_for_delay)
@admin_only
async def set_delay_process(message: Message, state: FSMContext):
    if message.text and message.text.startswith("/cancel"):
        await state.clear()
        await message.answer("Отменено.", reply_markup=main_menu_kb())
        return

    try:
        parts = message.text.strip().split()
        d_min, d_max = int(parts[0]), int(parts[1])
        if d_min < 5 or d_max < d_min:
            raise ValueError
    except (ValueError, IndexError):
        await message.answer("Формат: `мин макс` (например `30 120`), минимум 5 сек", parse_mode="Markdown")
        return

    await set_setting("delay_min", str(d_min))
    await set_setting("delay_max", str(d_max))
    await state.clear()
    await message.answer(
        f"Задержка: `{d_min}-{d_max}` сек",
        reply_markup=main_menu_kb(),
        parse_mode="Markdown",
    )


@router.callback_query(F.data == "set_prompt")
@admin_only
async def set_prompt_start(callback: CallbackQuery, state: FSMContext):
    await state.set_state(SetPromptState.waiting_for_prompt)
    current = await get_setting("prompt")
    await callback.message.edit_text(
        f"Текущий промпт:\n_{current}_\n\n"
        "Отправьте новый промпт.\n/cancel — отмена",
        parse_mode="Markdown",
    )
    await callback.answer()


@router.message(SetPromptState.waiting_for_prompt)
@admin_only
async def set_prompt_process(message: Message, state: FSMContext):
    if message.text and message.text.startswith("/cancel"):
        await state.clear()
        await message.answer("Отменено.", reply_markup=main_menu_kb())
        return

    await set_setting("prompt", message.text.strip())
    await state.clear()
    await message.answer("Промпт обновлён!", reply_markup=main_menu_kb())


# --- Stats ---

@router.callback_query(F.data == "stats")
@admin_only
async def show_stats(callback: CallbackQuery):
    total = await get_total_stats()
    today = await get_stats_count(24)
    week = await get_stats_count(24 * 7)
    by_channel = await get_stats_by_channel(24)

    channel_lines = ""
    for row in by_channel:
        title = row["channel_title"] or str(row["channel_id"])
        channel_lines += f"  • {title}: {row['cnt']}\n"

    if not channel_lines:
        channel_lines = "  нет данных\n"

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="◀️ Назад", callback_data="back_main")],
    ])

    await callback.message.edit_text(
        f"**📊 Статистика**\n\n"
        f"За 24 часа: {today}\n"
        f"За неделю: {week}\n"
        f"Всего: {total}\n\n"
        f"**По каналам (24ч):**\n{channel_lines}",
        reply_markup=kb,
        parse_mode="Markdown",
    )
    await callback.answer()


# --- Back to main ---

@router.callback_query(F.data == "back_main")
@admin_only
async def back_main(callback: CallbackQuery):
    enabled = await get_setting("enabled")
    status = "🟢 Активен" if enabled == "1" else "🔴 Остановлен"
    total = await get_total_stats()
    today = await get_stats_count(24)

    await callback.message.edit_text(
        f"**Нейрокомментинг Бот**\n\n"
        f"Статус: {status}\n"
        f"Комментариев сегодня: {today}\n"
        f"Всего комментариев: {total}\n",
        reply_markup=main_menu_kb(),
        parse_mode="Markdown",
    )
    await callback.answer()


async def start_admin_bot():
    """Start polling the admin bot."""
    log.info("Admin bot starting...")
    await dp.start_polling(bot)


async def stop_admin_bot():
    """Stop the admin bot."""
    await dp.stop_polling()
    await bot.session.close()
