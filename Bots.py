import os, requests, asyncio
from datetime import datetime, timezone
from flask import Flask, request
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes

TOKEN = os.getenv("TELEGRAM_TOKEN") or os.getenv("TOKEN")

app = Flask(__name__)
application = ApplicationBuilder().token(TOKEN).build()

HEADERS = {
    "User-Agent": "Mozilla/5.0",
    "Accept": "application/json",
}

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Bot en ligne ✅\nTape /prono pour les matchs du jour.")

async def prono(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Je récupère tous les matchs du jour sur SofaScore... 🏓")
    try:
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        url = f"https://www.sofascore.com/api/v1/sport/table-tennis/scheduled-events/{today}"
        r = requests.get(url, headers=HEADERS, timeout=20).json()
        events = r.get("events", [])

        if not events:
            await update.message.reply_text("😴 Aucun match aujourd'hui sur SofaScore. Retente demain.")
            return

        # On trie par heure
        events.sort(key=lambda x: x.get("startTimestamp", 0))

        msg = f"🎯 MATCHS DU JOUR - {len(events)} matchs trouvés\n\n"
        # On affiche les 10 premiers, sinon le message est trop long
        for e in events[:10]:
            ts = e.get("startTimestamp", 0)
            heure = datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%H:%M")
            tournoi = e.get("tournament", {}).get("name", "Ping")
            home = e.get("homeTeam", {}).get("name", "?")
            away = e.get("awayTeam", {}).get("name", "?")
            msg += f"🕐 {heure} UTC - {tournoi}\n"
            msg += f"🏓 {home} vs {away}\n"
            msg += f"👉 À suivre\n\n"

        if len(events) > 10:
            msg += f"... et {len(events)-10} autres matchs aujourd'hui.\nRetape /prono pour voir les suivants."

        await update.message.reply_text(msg)

    except Exception as e:
        await update.message.reply_text(f"Erreur SofaScore: {e}")

application.add_handler(CommandHandler("start", start))
application.add_handler(CommandHandler("prono", prono))

@app.route(f"/{TOKEN}", methods=["POST"])
def webhook():
    data = request.get_json(force=True)
    update = Update.de_json(data, application.bot)
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    async def handle():
        if not application._initialized:
            await application.initialize()
        await application.process_update(update)
    loop.run_until_complete(handle())
    loop.close()
    return "ok"

@app.route("/", methods=["GET"])
def index():
    return "Bot en ligne"

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", 10000)))
