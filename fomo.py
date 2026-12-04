import logging
import os
import re
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)

# ====== CONFIG (read from Render environment variables) ======
BOT_TOKEN = os.environ.get("BOT_TOKEN", "")
OWNER_ID = int(os.environ.get("OWNER_ID", "0"))

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    keyboard = [
        [InlineKeyboardButton("🔗 Send Discord Invite", callback_data="send_invite")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text(
        f"👋 Welcome, {user.first_name}!\n\n"
        "To get private beta access:\n"
        "1️⃣ Create a Discord channel\n"
        "2️⃣ Generate a never-expiring invite\n"
        "3️⃣ Send the invite link back here\n\n"
        "It will be forwarded to the team for approval.",
        reply_markup=reply_markup,
    )


async def invite_prompt(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    await query.edit_message_text(
        "📨 Please send your Discord invite link now.\n"
        "Example: https://discord.gg/abc123"
    )


DISCORD_INVITE_REGEX = re.compile(
    r"(https?://)?(www\.)?(discord\.(gg|io|me|li)|discordapp\.com/invite)/[A-Za-z0-9\-]+"
)


async def handle_invite(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.message
    text = message.text or ""
    match = DISCORD_INVITE_REGEX.search(text)
    if not match:
        await message.reply_text(
            "❌ That doesn't look like a valid Discord invite.\n"
            "Send something like: https://discord.gg/abc123"
        )
        return

    invite_url = match.group(0)
    user = update.effective_user

    owner_message = (
        "🔔 New Beta Access Request\n\n"
        f"👤 Name: {user.full_name}\n"
        f"🆔 Username: @{user.username if user.username else 'N/A'}\n"
        f"🆔 User ID: {user.id}\n"
        f"🔗 Invite: {invite_url}"
    )

    try:
        await context.bot.send_message(
            chat_id=OWNER_ID,
            text=owner_message,
            disable_web_page_preview=True,
        )
        await message.reply_text(
            "✅ Your invite has been sent to the team!\n"
            "You'll be contacted once reviewed. Thanks!"
        )
    except Exception:
        logger.exception("Failed to forward invite to owner")
        await message.reply_text(
            "⚠️ Something went wrong forwarding your invite. Try again later."
        )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text("Use /start to begin the beta access process.")


def main() -> None:
    if not BOT_TOKEN:
        raise SystemExit("BOT_TOKEN environment variable is missing.")
    if OWNER_ID == 0:
        raise SystemExit("OWNER_ID environment variable is missing.")

    application = Application.builder().token(BOT_TOKEN).build()

    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CallbackQueryHandler(invite_prompt, pattern="^send_invite$"))
    application.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, handle_invite)
    )

    PORT = int(os.environ.get("PORT", "10000"))
    RENDER_URL = os.environ.get("RENDER_EXTERNAL_URL")

    if RENDER_URL:
        logger.info(f"Starting webhook on port {PORT} at {RENDER_URL}")
        application.run_webhook(
            listen="0.0.0.0",
            port=PORT,
            url_path="/webhook",
            webhook_url=f"{RENDER_URL}/webhook",
            drop_pending_updates=True,
        )
    else:
        logger.info("Starting polling (local mode)")
        application.run_polling()


if __name__ == "__main__":
    main()