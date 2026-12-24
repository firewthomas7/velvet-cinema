from telegram.ext import Application

from app.core.config import BOT_TOKEN
from app.bot.handlers import register_handlers


def main():
    if not BOT_TOKEN:
        raise RuntimeError(
            "BOT_TOKEN is missing. Configure it in .env"
        )

    application = (
        Application.builder()
        .token(BOT_TOKEN)
        .build()
    )

    register_handlers(application)

    print("Velvet Cinema Telegram bot is starting...")

    application.run_polling(
        allowed_updates=["message", "callback_query"],
        drop_pending_updates=False,
    )


if __name__ == "__main__":
    main()
