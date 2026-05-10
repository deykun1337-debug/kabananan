import asyncio
import logging
from pathlib import Path
import re
import os

from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
from playwright.async_api import async_playwright

# ================= НАСТРОЙКИ =================
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
X_LOGIN = os.getenv("X_LOGIN")
X_PASSWORD = os.getenv("X_PASSWORD")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

browser = None
context = None
page = None


async def init_browser():
    global browser, context, page
    playwright = await async_playwright().start()
    browser = await playwright.chromium.launch(
        headless=True,
        args=['--no-sandbox', '--disable-setuid-sandbox']
    )
    context = await browser.new_context(viewport={"width": 1280, "height": 900})
    page = await context.new_page()
    await page.goto("https://grok.com", wait_until="domcontentloaded")
    await asyncio.sleep(4)

    if await page.get_by_text("Sign in").count() > 0:
        await login_to_grok()


async def login_to_grok():
    global page, context
    try:
        await page.get_by_role("button", name=re.compile("Sign in|Войти", re.I)).click()
        await asyncio.sleep(3)
        await page.fill('input[name="text"], input[autocomplete="username"]', X_LOGIN)
        await page.get_by_role("button", name=re.compile("Next|Далее", re.I)).click()
        await asyncio.sleep(3)
        await page.fill('input[name="password"]', X_PASSWORD)
        await page.get_by_role("button", name=re.compile("Log in|Войти", re.I)).click()
        await asyncio.sleep(10)
        logger.info("✅ Логин успешен")
    except Exception as e:
        logger.error(f"Ошибка логина: {e}")


async def ask_grok(question: str) -> str:
    global page
    try:
        await page.goto("https://grok.com", wait_until="domcontentloaded")
        await asyncio.sleep(2)

        try:
            await page.get_by_role("button", name=re.compile("New chat|Новый чат", re.I)).click(timeout=5000)
            await asyncio.sleep(2)
        except:
            pass

        textarea = await page.wait_for_selector('textarea', timeout=15000)
        await textarea.fill(question)
        await page.keyboard.press("Enter")

        for _ in range(18):
            await asyncio.sleep(2.5)
            messages = await page.query_selector_all('article, div[role="article"]')
            if messages:
                text = await messages[-1].inner_text()
                if len(text.strip()) > 40:
                    return re.sub(r'\s+', ' ', text).strip()[:4000]
        return "Не смог прочитать ответ."
    except Exception as e:
        return f"Ошибка: {str(e)[:150]}"


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("👋 Grok-бот запущен на Railway!")


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("⏳ Думаю...")
    response = await ask_grok(update.message.text)
    await update.message.reply_text(response)


async def main():
    await init_browser()
    app = Application.builder().token(TELEGRAM_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    logger.info("🚀 Бот запущен")
    await app.run_polling()


if __name__ == "__main__":
    asyncio.run(main())
