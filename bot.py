"""
ANIME SEARCH TELEGRAM BOT
==========================
Searches anime info using the Jikan API (free, public, official
MyAnimeList wrapper — no API key needed, fully legal).

Returns: title, synopsis, episode count, score, genres, studio,
status, and where it's legally licensed to stream (when available).

SETUP:
1. Message @BotFather on Telegram, send /newbot, follow prompts,
   copy the bot token it gives you.
2. pip install python-telegram-bot requests
3. Set BOT_TOKEN below (or as an environment variable on Render)
4. Deploy to Render.com (see render_setup.md for steps)

USAGE (in Telegram once running):
/start          - intro message
/search <name>  - search for an anime, e.g. /search one piece
Just typing an anime name also works without /search
"""

import os
import requests
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

# ============================================================
# CONFIG
# ============================================================
BOT_TOKEN = os.environ.get("BOT_TOKEN", "PASTE_YOUR_BOT_TOKEN_HERE")
JIKAN_BASE = "https://api.jikan.moe/v4"

# ============================================================
# HELPERS
# ============================================================
def search_anime(query: str):
    """Search Jikan API for anime matching the query."""
    try:
        resp = requests.get(
            f"{JIKAN_BASE}/anime",
            params={"q": query, "limit": 5, "sfw": "true"},
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()
        return data.get("data", [])
    except requests.RequestException as e:
        print(f"[ERROR] Jikan search failed: {e}")
        return []


def get_anime_details(mal_id: int):
    """Get full details for a specific anime by MAL id."""
    try:
        resp = requests.get(f"{JIKAN_BASE}/anime/{mal_id}/full", timeout=10)
        resp.raise_for_status()
        return resp.json().get("data", {})
    except requests.RequestException as e:
        print(f"[ERROR] Jikan details failed: {e}")
        return {}


def format_anime_card(anime: dict) -> str:
    title = anime.get("title", "Unknown")
    title_eng = anime.get("title_english")
    synopsis = anime.get("synopsis", "No synopsis available.")
    if synopsis and len(synopsis) > 500:
        synopsis = synopsis[:500].rsplit(" ", 1)[0] + "..."

    episodes = anime.get("episodes", "Unknown")
    score = anime.get("score", "N/A")
    status = anime.get("status", "Unknown")
    genres = ", ".join([g["name"] for g in anime.get("genres", [])]) or "N/A"
    studios = ", ".join([s["name"] for s in anime.get("studios", [])]) or "N/A"
    year = anime.get("year", "N/A")
    mal_url = anime.get("url", "")

    # Streaming platforms (Jikan returns this on the /full endpoint)
    streaming = anime.get("streaming", [])
    if streaming:
        stream_lines = "\n".join(
            [f"  • {s['name']}: {s['url']}" for s in streaming]
        )
    else:
        stream_lines = "  • Not listed — check Crunchyroll, Netflix, or Hulu directly."

    title_line = f"🎬 *{title}*"
    if title_eng and title_eng != title:
        title_line += f" ({title_eng})"

    card = (
        f"{title_line}\n"
        f"⭐ Score: {score} | 📅 {year} | 🎞 Episodes: {episodes}\n"
        f"📌 Status: {status}\n"
        f"🎭 Genres: {genres}\n"
        f"🏢 Studio: {studios}\n\n"
        f"📖 {synopsis}\n\n"
        f"📺 *Where to watch (legal):*\n{stream_lines}\n\n"
        f"🔗 More info: {mal_url}"
    )
    return card


# ============================================================
# TELEGRAM HANDLERS
# ============================================================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "👋 Welcome to the Anime Search Bot!\n\n"
        "Just type an anime name, or use /search <name>.\n"
        "Example: /search demon slayer\n\n"
        "I'll show you info, synopsis, rating, and legal streaming "
        "platforms where available."
    )


async def search_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = " ".join(context.args)
    if not query:
        await update.message.reply_text("Usage: /search <anime name>\nExample: /search one piece")
        return
    await do_search(update, query)


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.message.text.strip()
    await do_search(update, query)


async def do_search(update: Update, query: str):
    await update.message.reply_text(f"🔍 Searching for \"{query}\"...")

    results = search_anime(query)
    if not results:
        await update.message.reply_text(
            "❌ No results found. Try a different spelling or title."
        )
        return

    if len(results) == 1:
        details = get_anime_details(results[0]["mal_id"])
        card = format_anime_card(details if details else results[0])
        await update.message.reply_text(card, parse_mode="Markdown")
        return

    # Multiple results — show buttons to pick one
    buttons = [
        [InlineKeyboardButton(
            f"{r['title']} ({r.get('year', 'N/A')})",
            callback_data=f"anime_{r['mal_id']}"
        )]
        for r in results
    ]
    markup = InlineKeyboardMarkup(buttons)
    await update.message.reply_text(
        f"Found {len(results)} results for \"{query}\" — pick one:",
        reply_markup=markup,
    )


async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.data.startswith("anime_"):
        mal_id = int(query.data.replace("anime_", ""))
        details = get_anime_details(mal_id)
        if details:
            card = format_anime_card(details)
            await query.message.reply_text(card, parse_mode="Markdown")
        else:
            await query.message.reply_text("Could not fetch details, try again.")


# ============================================================
# MAIN
# ============================================================
def main():
    if BOT_TOKEN == "PASTE_YOUR_BOT_TOKEN_HERE":
        print("[FATAL] Set your BOT_TOKEN before running.")
        return

    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("search", search_command))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    app.add_handler(__import__("telegram.ext", fromlist=["CallbackQueryHandler"]).CallbackQueryHandler(button_callback))

    print("[INFO] Anime Search Bot starting...")
    app.run_polling()


if __name__ == "__main__":
    main()
