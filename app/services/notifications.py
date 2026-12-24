from telegram import Bot
from telegram.error import TelegramError

from app.core.config import BOT_TOKEN


async def send_telegram_message(
    telegram_id: int,
    message: str,
):
    if not BOT_TOKEN:
        return False

    bot = Bot(token=BOT_TOKEN)

    try:
        await bot.send_message(
            chat_id=telegram_id,
            text=message,
        )
        return True

    except TelegramError:
        return False
