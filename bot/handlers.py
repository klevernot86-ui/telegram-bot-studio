"""Telegram update handlers."""

import logging

from telegram import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    ReplyKeyboardMarkup,
    Update,
)
from telegram.error import Conflict, NetworkError, TimedOut
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from bot import commands, db


logger = logging.getLogger(__name__)
DB_KEY = "db"
_LOCAL_MESSAGE_COUNTS: dict[int, int] = {}
BOT_COMMANDS = (
    ("start", "Открыть главное меню"),
    ("help", "Помощь"),
    ("about", "Информация о боте"),
    ("ping", "Проверить работу бота"),
)
MENU_HELP = "Помощь"
MENU_ABOUT = "О боте"
MENU_PING = "Проверка"
MENU_TARIFFS = "Посмотреть тарифы"
MENU_CONTACT = "Обсудить с Ромой"
HELP_TEXT = """Доступные команды:
/start - Запустить бота
/help - Помощь
/about - Информация о боте
/ping - Проверить работу бота"""
DYNAMIC_CALLBACK_PREFIX = "command:"
TARIFF_CALLBACK_PREFIX = "tariff:"
CONTACT_URL = "https://t.me/Rom4ic97"
ACCESS_TERMS = (
    "Оплата производится один раз. Доступ к материалам и закрытому сообществу "
    "предоставляется на 6 месяцев с момента оплаты. По окончании срока для "
    "продолжения обучения необходимо приобрести тариф заново."
)
TARIFFS = {
    "START": {
        "title": "START — 2 490 ₽",
        "description": (
            "🟢 ТАРИФ START\n\n"
            "• Базовый курс по товарному бизнесу\n"
            "• Библиотека обучающих уроков\n"
            "• Основы продаж на Авито\n"
            "• Общий чат участников\n\n"
            "Подойдёт тем, кто хочет разобраться в основах и начать действовать."
        ),
    },
    "PRO": {
        "title": "PRO — 4 990 ₽",
        "description": (
            "🔵 ТАРИФ PRO\n\n"
            "Всё, что входит в START, а также:\n"
            "• Продвинутые стратегии продаж\n"
            "• Еженедельные разборы объявлений\n"
            "• База поставщиков\n"
            "• База карго-компаний\n"
            "• Дополнительные материалы и полезные инструменты\n\n"
            "Для тех, кто хочет развивать продажи и получить доступ к дополнительным ресурсам."
        ),
    },
    "VIP": {
        "title": "VIP — 9 990 ₽",
        "description": (
            "🟣 ТАРИФ VIP\n\n"
            "Всё, что входит в PRO, а также:\n"
            "• Индивидуальный разбор магазина\n"
            "• Личные консультации\n"
            "• Персональная стратегия развития\n"
            "• Приоритетная поддержка\n"
            "• Расширенные материалы и дополнительные возможности\n\n"
            "Для тех, кому важно индивидуальное сопровождение и помощь в развитии бизнеса."
        ),
    },
}

def _main_menu_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton(MENU_TARIFFS, callback_data="menu:tariffs")],
            [
                InlineKeyboardButton(MENU_HELP, callback_data="menu:help"),
                InlineKeyboardButton(MENU_ABOUT, callback_data="menu:about"),
            ],
            [InlineKeyboardButton(MENU_PING, callback_data="menu:ping")],
            [InlineKeyboardButton(MENU_CONTACT, url=CONTACT_URL)],
        ]
    )

def _dynamic_commands_text() -> str:
    items = commands.menu_commands()
    if not items:
        return ""
    lines = [f"/{name} - {description}" for name, description in items]
    return "\n\nДоступные команды меню:\n" + "\n".join(lines)

def _dynamic_commands_keyboard() -> InlineKeyboardMarkup | None:
    items = commands.menu_commands()
    if not items:
        return None
    buttons = [
        InlineKeyboardButton(
            description or f"/{name}",
            callback_data=f"{DYNAMIC_CALLBACK_PREFIX}{name}",
        )
        for name, description in items
    ]
    rows = [buttons[index : index + 2] for index in range(0, len(buttons), 2)]
    return InlineKeyboardMarkup(rows)

def _tariffs_keyboard() -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(TARIFFS[code]["title"], callback_data=f"{TARIFF_CALLBACK_PREFIX}{code}")]
        for code in ("START", "PRO", "VIP")
    ]
    rows.append([InlineKeyboardButton("Обсудить с Ромой", url=CONTACT_URL)])
    rows.append([InlineKeyboardButton("В главное меню", callback_data="main_menu")])
    return InlineKeyboardMarkup(rows)

def _tariff_detail_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton("Выбрать другой тариф", callback_data="tariffs")],
            [InlineKeyboardButton("Обсудить с Ромой", url=CONTACT_URL)],
            [InlineKeyboardButton("В главное меню", callback_data="main_menu")],
        ]
    )

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    user = update.effective_user
    if message is None or user is None:
        return

    pool = context.bot_data.get(DB_KEY)
    is_new = True
    if pool is not None:
        is_new = await db.upsert_user(pool, user.id, user.username, user.first_name)
    name = user.first_name if user.first_name else "Друг"
    greeting = "Добро пожаловать" if is_new else "С возвращением"
    await message.reply_text(
        f"{greeting}, {name}! Добро пожаловать в ROMA SELLER.\n\n"
        "Здесь ты можешь ознакомиться с тарифами обучения, задать вопросы "
        "и связаться со мной. Выбери пункт меню ниже.",
        reply_markup=_main_menu_keyboard(),
    )
    dynamic_keyboard = _dynamic_commands_keyboard()
    if dynamic_keyboard is not None:
        await message.reply_text("Дополнительные команды:", reply_markup=dynamic_keyboard)

async def show_tariffs(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    del context
    message = update.effective_message
    if message is None:
        return
    await message.reply_text(
        "ТАРИФЫ ROMA SELLER\n\n"
        "Выбери подходящий тариф, чтобы посмотреть подробное описание.\n\n"
        "START — 2 490 ₽\n"
        "PRO — 4 990 ₽\n"
        "VIP — 9 990 ₽\n\n"
        f"{ACCESS_TERMS}",
        reply_markup=_tariffs_keyboard(),
    )

async def tariff_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    del context
    query = update.callback_query
    if query is None or query.data is None:
        return
    await query.answer()
    if query.message is None:
        return
    if query.data == "tariffs":
        await query.edit_message_text(
            "ТАРИФЫ ROMA SELLER\n\nВыбери подходящий тариф:",
            reply_markup=_tariffs_keyboard(),
        )
        return
    if query.data == "main_menu":
        await query.message.reply_text(
            "Главное меню ROMA SELLER. Выбери нужный пункт:",
            reply_markup=_main_menu_keyboard(),
        )
        return
    if query.data.startswith(TARIFF_CALLBACK_PREFIX):
        code = query.data.removeprefix(TARIFF_CALLBACK_PREFIX)
        tariff = TARIFFS.get(code)
        if tariff is None:
            await query.edit_message_text("Не удалось найти этот тариф. Открой список тарифов ещё раз.")
            return
        await query.edit_message_text(
            f"{tariff['description']}\n\n"
            f"Стоимость: {tariff['title'].split(' — ', 1)[1]}\n\n"
            f"{ACCESS_TERMS}",
            reply_markup=_tariff_detail_keyboard(),
        )

async def main_menu_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    del context
    query = update.callback_query
    if query is None or query.data is None:
        return
    await query.answer()
    if query.message is None:
        return
    action = query.data.removeprefix("menu:")
    if action == "tariffs":
        await query.edit_message_text(
            "ТАРИФЫ ROMA SELLER\n\n"
            "Выбери подходящий тариф, чтобы посмотреть подробное описание.\n\n"
            "START — 2 490 ₽\n"
            "PRO — 4 990 ₽\n"
            "VIP — 9 990 ₽\n\n"
            f"{ACCESS_TERMS}",
            reply_markup=_tariffs_keyboard(),
        )
    elif action == "help":
        await query.message.reply_text(
            HELP_TEXT + _dynamic_commands_text() + "\n\nОтправьте сообщение, и бот повторит его.",
            reply_markup=_dynamic_commands_keyboard(),
        )
    elif action == "about":
        await query.message.reply_text(
            "ROMA SELLER — обучение товарному бизнесу и продажам на Авито.\n\n"
            "В боте можно посмотреть тарифы и связаться с Ромой для обсуждения обучения."
        )
    elif action == "ping":
        await query.message.reply_text("Бот работает!")

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    del context
    message = update.effective_message
    if message is None:
        return
    await message.reply_text(
        HELP_TEXT + _dynamic_commands_text() + "\n\nОтправьте сообщение, и бот повторит его.",
        reply_markup=_dynamic_commands_keyboard(),
    )

async def about(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    del context
    message = update.effective_message
    if message is None:
        return
    await message.reply_text(
        "ROMA SELLER — обучение товарному бизнесу и продажам на Авито.\n\n"
        "В боте можно посмотреть тарифы и связаться с Ромой для обсуждения обучения."
    )

async def ping(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    if message is None:
        return
    del context
    await message.reply_text("Бот работает!")

async def menu_button(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Keep support for the legacy reply-keyboard menu text."""
    message = update.effective_message
    if message is None or not message.text:
        return
    text = message.text.strip()
    if text == MENU_HELP:
        await help_command(update, context)
    elif text == MENU_ABOUT:
        await about(update, context)
    elif text == MENU_PING:
        await ping(update, context)
    elif text == MENU_TARIFFS:
        await show_tariffs(update, context)
    elif text == MENU_CONTACT:
        await message.reply_text(
            "Чтобы обсудить обучение и подобрать тариф, напишите мне лично:",
            reply_markup=InlineKeyboardMarkup(
                [[InlineKeyboardButton("Открыть чат с Ромой", url=CONTACT_URL)]]
            ),
        )

async def echo_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    user = update.effective_user
    if message is None or not message.text or user is None:
        return
    target = commands.button_target(message.text.strip())
    if target is not None:
        if target == "help":
            await help_command(update, context)
        elif target == "about":
            await about(update, context)
        elif target == "ping":
            await ping(update, context)
        elif target == "start":
            await start(update, context)
        else:
            command = commands.lookup(target)
            if command is None:
                await message.reply_text("This button's command is currently unavailable.")
            else:
                await commands.send(message, command)
        return
    count = _LOCAL_MESSAGE_COUNTS[user.id] = _LOCAL_MESSAGE_COUNTS.get(user.id, 0) + 1
    await message.reply_text(f"Вы отправили (№{count}):\n{message.text}")

def _parse_command_name(text: str) -> str:
    """Extract the bare command name (e.g. '/promo@bot a' -> 'promo')."""
    token = text.strip().split(maxsplit=1)[0]
    token = token.lstrip("/")
    token = token.split("@", 1)[0]
    return token.lower()

async def dynamic_command_dispatcher(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    """Handle commands resolved from the panel-managed registry."""
    del context
    message = update.effective_message
    if message is None or not message.text:
        return
    command = commands.lookup(_parse_command_name(message.text))
    if command is not None:
        await commands.send(message, command)
        return
    await message.reply_text("Неизвестная команда. Введите /help для помощи.")

async def dynamic_command_button(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    """Run a panel-managed command selected from an inline button."""
    del context
    query = update.callback_query
    if query is None or query.data is None:
        return
    name = query.data.removeprefix(DYNAMIC_CALLBACK_PREFIX)
    command = commands.lookup(name)
    if command is None:
        await query.answer("Эта команда больше недоступна.", show_alert=True)
        return
    await query.answer()
    if query.message is not None:
        await commands.send(query.message, command)

async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    error = context.error
    if isinstance(error, (Conflict, NetworkError, TimedOut)):
        logger.warning("Transient Telegram error: %s", error)
        return
    logger.exception("Error while processing update: %s", update, exc_info=error)
    if isinstance(update, Update) and update.effective_message:
        await update.effective_message.reply_text(
            "Извините, произошла ошибка при обработке сообщения."
        )

async def set_bot_commands(application: Application) -> None:
    """Publish built-in commands plus panel-managed ones to Telegram."""
    menu = list(BOT_COMMANDS) + commands.menu_commands()
    await application.bot.set_my_commands(menu)

def register_handlers(application: Application) -> None:
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("about", about))
    application.add_handler(CommandHandler("ping", ping))
    application.add_handler(
        CallbackQueryHandler(
            main_menu_callback,
            pattern=r"^menu:(tariffs|help|about|ping)$",
        )
    )
    application.add_handler(
        CallbackQueryHandler(
            tariff_callback,
            pattern=r"^(tariffs|main_menu|tariff:(START|PRO|VIP))$",
        )
    )
    application.add_handler(
        CallbackQueryHandler(
            dynamic_command_button,
            pattern=f"^{DYNAMIC_CALLBACK_PREFIX}[a-z0-9_]{{1,32}}$",
        )
    )
    application.add_handler(MessageHandler(filters.COMMAND, dynamic_command_dispatcher))
    menu_buttons_pattern = "|".join(
        [MENU_HELP, MENU_ABOUT, MENU_PING, MENU_TARIFFS, MENU_CONTACT]
    )
    application.add_handler(
        MessageHandler(filters.Regex(f"^({menu_buttons_pattern})$"), menu_button)
    )
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, echo_message))