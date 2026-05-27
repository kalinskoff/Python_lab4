import logging
import random
from typing import Dict, List, Tuple

import requests
from bs4 import BeautifulSoup

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup
)

from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    ContextTypes,
    filters
)

# ============================================================
# НАСТРОЙКИ
# ============================================================

TOKEN = "8564860225:AAHvWfYHjcdt4Yf33T7-6rKRuVHwEBRPqAc"

RIDDLES_URL = "https://www.pravmir.ru/zagadki-dlja-detej/"

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)

logger = logging.getLogger(__name__)

# ============================================================
# ХРАНЕНИЕ СЕССИЙ
# ============================================================

user_sessions: Dict[int, Dict] = {}

# ============================================================
# ПАРСИНГ ЗАГАДОК
# ============================================================


def get_backup_riddles() -> List[Tuple[str, str, str]]:
    """
    Резервный набор загадок.
    """

    return [
        (
            "Вот с иголками клубок. Подкатился на порог. "
            "Глаза-бусинки глядят, молочка они хотят.",
            "ёжик",
            "Колючий лесной зверёк"
        ),

        (
            "Узнать его нам просто. "
            "Высокого он роста и видит далеко.",
            "жираф",
            "Очень высокий"
        ),

        (
            "Шубка серая для лета, "
            "для зимы другого цвета.",
            "заяц",
            "Любит морковку"
        ),

        (
            "Молоко из миски пьёт, "
            "это наш домашний...",
            "кот",
            "Мяукает"
        ),

        (
            "Она жужжит и мёд даёт.",
            "пчела",
            "Полосатое насекомое"
        )
    ]


def parse_riddles_from_site() -> List[Tuple[str, str, str]]:
    """
    Парсинг загадок с сайта.
    БЕЗ REGEX.
    """

    riddles = []

    try:
        headers = {
            "User-Agent": "Mozilla/5.0"
        }

        response = requests.get(
            RIDDLES_URL,
            headers=headers,
            timeout=20
        )

        response.raise_for_status()

        soup = BeautifulSoup(response.text, "html.parser")

        elements = soup.find_all(["p", "div"])

        current_question = []

        for elem in elements:

            text = elem.get_text().strip()

            if len(text) < 3:
                continue

            # Ответ в скобках
            if text.startswith("(") and text.endswith(")"):

                answer = text[1:-1].strip().lower()

                if current_question and answer:

                    question = " ".join(current_question)

                    while "  " in question:
                        question = question.replace("  ", " ")

                    hint = f"Слово из {len(answer)} букв"

                    riddles.append(
                        (question, answer, hint)
                    )

                current_question = []

            else:

                skip = False

                skip_phrases = [
                    "Загадки для детей",
                    "Читайте также",
                    "Фото:",
                    "Поскольку вы здесь",
                    "Помогите Правмиру"
                ]

                for phrase in skip_phrases:
                    if text.lower().startswith(
                        phrase.lower()
                    ):
                        skip = True
                        break

                if not skip and len(text) > 10:
                    current_question.append(text)

        unique = []
        seen = set()

        for riddle in riddles:

            if riddle[0] not in seen:
                seen.add(riddle[0])
                unique.append(riddle)

        if len(unique) < 5:
            return get_backup_riddles()

        logger.info("Загадки успешно загружены")

        return unique

    except Exception as error:

        logger.error(f"Ошибка парсинга: {error}")

        return get_backup_riddles()

# ============================================================
# START
# ============================================================


async def start(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
) -> None:

    user = update.effective_user

    user_name = (
        user.first_name
        or user.username
        or "Друг"
    )

    chat_id = update.effective_chat.id

    user_sessions[chat_id] = {
        "score": 0,
        "current_riddle": None
    }

    text = (
        f"Привет, {user_name}! 👋\n\n"
        "Я бот-загадочник.\n"
        "Нажми кнопку ниже, чтобы получить загадку.\n\n"
        "Используй /help для справки."
    )

    keyboard = [
        [
            InlineKeyboardButton(
                "🎲 Загадать загадку",
                callback_data="new_riddle"
            )
        ]
    ]

    await update.message.reply_text(
        text,
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

# ============================================================
# HELP
# ============================================================


async def help_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
) -> None:

    text = (
        "📖 Команды бота:\n\n"
        "/start — запуск бота\n"
        "/help — справка\n"
        "/riddle — новая загадка\n"
        "/hint — подсказка\n"
        "/score — очки\n\n"
    )

    await update.message.reply_text(text)

# ============================================================
# НОВАЯ ЗАГАДКА
# ============================================================


async def new_riddle(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
) -> None:

    chat_id = update.effective_chat.id

    riddles = context.bot_data["riddles"]

    riddle = random.choice(riddles)

    question, answer, hint = riddle

    user_sessions[chat_id]["current_riddle"] = riddle

    keyboard = [
        [
            InlineKeyboardButton(
                "💡 Подсказка",
                callback_data="hint"
            )
        ],
        [
            InlineKeyboardButton(
                "🏆 Очки",
                callback_data="score"
            )
        ],
        [
            InlineKeyboardButton(
                "🎲 Другая загадка",
                callback_data="new_riddle"
            )
        ]
    ]

    text = (
        f"🧩 Загадка:\n\n"
        f"{question}\n\n"
        "Напиши ответ сообщением."
    )

    if update.callback_query:

        await update.callback_query.edit_message_text(
            text,
            reply_markup=InlineKeyboardMarkup(keyboard)
        )

    else:

        await update.message.reply_text(
            text,
            reply_markup=InlineKeyboardMarkup(keyboard)
        )

# ============================================================
# ПОДСКАЗКА
# ============================================================


async def hint_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
) -> None:

    chat_id = update.effective_chat.id

    session = user_sessions.get(chat_id)

    if (
        not session
        or not session["current_riddle"]
    ):

        text = "Сначала запроси загадку."

    else:

        hint = session["current_riddle"][2]

        text = f"💡 Подсказка:\n{hint}"

    if update.callback_query:

        await update.callback_query.answer()

        await update.callback_query.message.reply_text(
            text
        )

    else:

        await update.message.reply_text(text)

# ============================================================
# ОЧКИ
# ============================================================


async def score_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
) -> None:

    chat_id = update.effective_chat.id

    session = user_sessions.get(chat_id)

    score = 0

    if session:
        score = session["score"]

    text = f"🏆 Твои очки: {score}"

    if update.callback_query:

        await update.callback_query.answer()

        await update.callback_query.message.reply_text(
            text
        )

    else:

        await update.message.reply_text(text)

# ============================================================
# ПРОВЕРКА ОТВЕТА
# ============================================================


async def check_answer(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
) -> None:

    chat_id = update.effective_chat.id

    session = user_sessions.get(chat_id)

    if (
        not session
        or not session["current_riddle"]
    ):

        await update.message.reply_text(
            "Сначала запроси загадку."
        )

        return

    user_answer = (
        update.message.text.strip().lower()
    )

    correct_answer = (
        session["current_riddle"][1].lower()
    )

    # БЕЗ REGEX
    if correct_answer in user_answer:

        session["score"] += 1

        session["current_riddle"] = None

        keyboard = [
            [
                InlineKeyboardButton(
                    "🎲 Следующая загадка",
                    callback_data="new_riddle"
                )
            ]
        ]

        await update.message.reply_text(
            (
                "✅ Правильно!\n\n"
                f"🏆 Очки: {session['score']}"
            ),
            reply_markup=InlineKeyboardMarkup(
                keyboard
            )
        )

    else:

        await update.message.reply_text(
            "❌ Неправильно. Попробуй ещё."
        )

# ============================================================
# CALLBACK
# ============================================================


async def callback_handler(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
) -> None:

    query = update.callback_query

    await query.answer()

    if query.data == "new_riddle":
        await new_riddle(update, context)

    elif query.data == "hint":
        await hint_command(update, context)

    elif query.data == "score":
        await score_command(update, context)

# ============================================================
# MAIN
# ============================================================


def main() -> None:

    logger.info("Запуск бота...")

    riddles = parse_riddles_from_site()

    logger.info(
        f"Загружено загадок: {len(riddles)}"
    )

    app = (
        Application.builder()
        .token(TOKEN)
        .build()
    )

    app.bot_data["riddles"] = riddles

    app.add_handler(
        CommandHandler("start", start)
    )

    app.add_handler(
        CommandHandler("help", help_command)
    )

    app.add_handler(
        CommandHandler("riddle", new_riddle)
    )

    app.add_handler(
        CommandHandler("hint", hint_command)
    )

    app.add_handler(
        CommandHandler("score", score_command)
    )

    app.add_handler(
        CallbackQueryHandler(callback_handler)
    )

    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            check_answer
        )
    )

    logger.info("Бот успешно запущен")

    app.run_polling()


if __name__ == "__main__":
    main()