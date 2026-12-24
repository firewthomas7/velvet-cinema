from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    WebAppInfo,
    KeyboardButton,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove,
)
from telegram.ext import (
    ContextTypes,
    CommandHandler,
    MessageHandler,
    filters,
)

from app.core.config import WEBAPP_URL
from app.database.session import SessionLocal
from app.models.user import User


async def start(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    telegram_user = update.effective_user

    if not telegram_user:
        return

    db = SessionLocal()

    try:
        customer = db.query(User).filter(
            User.telegram_id == telegram_user.id
        ).first()

        if customer is None:
            customer = User(
                telegram_id=telegram_user.id,
                first_name=telegram_user.first_name or "Customer",
                username=telegram_user.username,
            )
            db.add(customer)
            db.commit()
        else:
            customer.first_name = (
                telegram_user.first_name or customer.first_name
            )
            customer.username = telegram_user.username
            db.commit()

    finally:
        db.close()

    keyboard = []

    if WEBAPP_URL.startswith("https://"):
        keyboard.append([
            InlineKeyboardButton(
                text="?? Book Cinema Tickets",
                web_app=WebAppInfo(url=WEBAPP_URL),
            )
        ])

    message = (
        "?? Welcome to Velvet Cinema!\n\n"
        "???? ?? Velvet Cinema ???? ??!\n\n"
        "Discover movies, choose your seats and book your tickets."
    )

    await update.effective_message.reply_text(
        message,
        reply_markup=(
            InlineKeyboardMarkup(keyboard)
            if keyboard else None
        ),
    )

    # Phone sharing is optional and uses Telegram's native contact permission.
    # Telegram only sends a contact after the customer explicitly taps the button.
    await update.effective_message.reply_text(
        "Optional: share your phone number so our cinema team can help with booking updates.\n"
        "Your number is private and is only visible to authorized cinema staff.",
        reply_markup=ReplyKeyboardMarkup(
            [[KeyboardButton("📱 Share phone number", request_contact=True)]],
            resize_keyboard=True,
            one_time_keyboard=True,
        ),
    )


async def save_shared_contact(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    message = update.effective_message
    sender = update.effective_user
    contact = message.contact if message else None

    if not sender or not contact:
        return

    # Reject contacts belonging to another person.
    if contact.user_id and contact.user_id != sender.id:
        await message.reply_text(
            "Please share your own Telegram contact using the button.",
            reply_markup=ReplyKeyboardRemove(),
        )
        return

    phone = (contact.phone_number or "").strip()
    if not phone:
        await message.reply_text("I could not read that phone number. Please try again.")
        return

    db = SessionLocal()
    try:
        customer = db.query(User).filter(User.telegram_id == sender.id).first()
        if customer is None:
            customer = User(
                telegram_id=sender.id,
                first_name=sender.first_name or "Customer",
                username=sender.username,
                phone=phone,
            )
            db.add(customer)
        else:
            customer.phone = phone
            customer.first_name = sender.first_name or customer.first_name
            customer.username = sender.username
        db.commit()
    finally:
        db.close()

    await message.reply_text(
        "✅ Phone number saved securely. You can open Velvet Cinema to book tickets.",
        reply_markup=ReplyKeyboardRemove(),
    )


async def help_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    await update.effective_message.reply_text(
        "Velvet Cinema Help\n\n"
        "/start - Open Velvet Cinema\n"
        "/help - Show this help message\n"
        "/mytickets - View your ticket information\n\n"
        "For assistance, contact Velvet Cinema staff."
    )


async def mytickets(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    if WEBAPP_URL.startswith("https://"):
        keyboard = InlineKeyboardMarkup([
            [
                InlineKeyboardButton(
                    "?? Open My Tickets",
                    web_app=WebAppInfo(url=WEBAPP_URL),
                )
            ]
        ])

        await update.effective_message.reply_text(
            "Open Velvet Cinema to view your bookings and tickets.",
            reply_markup=keyboard,
        )
    else:
        await update.effective_message.reply_text(
            "Ticket services are being prepared. Please try again later."
        )


def register_handlers(application):
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("mytickets", mytickets))
    application.add_handler(MessageHandler(filters.CONTACT, save_shared_contact))
