import os
import logging

from google import genai
from google.genai import types

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET")
WEBHOOK_PATH = os.getenv("WEBHOOK_PATH")
RENDER_URL = os.getenv("RENDER_EXTERNAL_URL")
PORT = int(os.getenv("PORT", "10000"))

if not all([BOT_TOKEN, GEMINI_API_KEY, WEBHOOK_SECRET, WEBHOOK_PATH, RENDER_URL]):
    raise RuntimeError("Missing environment variables!")

ai = genai.Client(api_key=GEMINI_API_KEY)
MODEL = "gemini-2.5-flash"

logging.basicConfig(level=logging.INFO)

SYSTEM_PROMPT = """
You are or:mdc, a smart AI assistant.
You understand Arabic, Iraqi Arabic and English.
Answer clearly, accurately and helpfully.
"""

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [
        [InlineKeyboardButton("💬 محادثة جديدة", callback_data="new")],
        [InlineKeyboardButton("ℹ️ المساعدة", callback_data="help")]
    ]

    await update.message.reply_text(
        "أهلاً بك في or:mdc 🤖\n\n"
        "مساعدك الذكي متاح الآن!\n"
        "اكتب سؤالك حتى نبدأ.",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "/start - تشغيل البوت\n"
        "/help - المساعدة\n"
        "/reset - محادثة جديدة"
    )

async def reset(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["history"] = []
    await update.message.reply_text("بدأنا محادثة جديدة 🔄")

async def buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.data == "new":
        context.user_data["history"] = []
        await query.message.reply_text("محادثة جديدة! 💬")

    elif query.data == "help":
        await query.message.reply_text("اكتب أي سؤال وسأحاول مساعدتك!")

async def chat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    history = context.user_data.setdefault("history", [])

    history.append({
        "role": "user",
        "parts": [{"text": text}]
    })

    history = history[-12:]
    context.user_data["history"] = history

    waiting = await update.message.reply_text("or:mdc يفكر... ⏳")

    try:
        response = await ai.aio.models.generate_content(
            model=MODEL,
            contents=history,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT
            )
        )

        answer = response.text or "لم أتمكن من الإجابة."

        history.append({
            "role": "model",
            "parts": [{"text": answer}]
        })

        context.user_data["history"] = history[-12:]

        await waiting.delete()

        for i in range(0, len(answer), 4000):
            await update.message.reply_text(answer[i:i+4000])

    except Exception:
        logging.exception("AI error")
        await waiting.edit_text("حدث خطأ، حاول مرة ثانية بعد قليل.")

def main():
    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("reset", reset))
    app.add_handler(CallbackQueryHandler(buttons))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, chat))

    app.run_webhook(
        listen="0.0.0.0",
        port=PORT,
        url_path=WEBHOOK_PATH,
        webhook_url=f"{RENDER_URL.rstrip('/')}/{WEBHOOK_PATH}",
        secret_token=WEBHOOK_SECRET,
        allowed_updates=Update.ALL_TYPES,
    )

if __name__ == "__main__":
    main()
