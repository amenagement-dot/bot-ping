import os, requests, asyncio
from datetime import datetime, timezone
from flask import Flask, request
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes

TOKEN = os.getenv("TELEGRAM_TOKEN") or os.getenv("TOKEN")
TT_KEY = os.getenv("TABLE_TENNIS_API_KEY")

app = Flask(__name__)
application = ApplicationBuilder().token(TOKEN).build()

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Bot en ligne ✅\nTape /prono pour les matchs du jour.")

async def prono(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Je récupère les matchs du jour... 🏓")
    try:
        headers = {"Authorization": f"Bearer {TT_KEY}", "Accept": "application/json"}
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        # LE BON ENDPOINT GRATUIT
        url = f"https://api.tabletennisapi.com/v1/matches?date={today}"
        r = requests.get(url, headers=headers, timeout=20)
        j = r.json()
        data = j.get("data") or j.get("matches") or []
        if isinstance(j, list):
            data = j

        if not data:
            await update.message.reply_text(f"Aucun match pour {today} sur cette API.\nCode: {r.status_code}\nRéponse: {str(j)[:300]}")
            return

        msg = f"🎯 MATCHS DU JOUR - {len(data)} matchs\n\n"
        for m in data[:10]:
            # Format de cette API : event, start_time, sides[]
            event = m.get("event", "Ping")
            if isinstance(event, dict): event = event.get("name", "Ping")
            heure = m.get("start_time", "") or m.get("date", "")
            sides = m.get("sides", [])
            if len(sides) >= 2:
                # sides = [{player: {name: ...}}, ...]
                def get_name(s):
                    if isinstance(s, dict):
                        p = s.get("player") or s.get("team") or s
                        if isinstance(p, dict): return p.get("name", "?")
                        return str(p)
                    return str(s)
                home = get_name(sides[0]); away = get_name(sides[1])
            else:
                home = m.get("home", "?"); away = m.get("away", "?")

            status = m.get("status", "")
            msg += f"🏆 {event}\n"
            msg += f"🏓 {home} vs {away}\n"
            msg += f"🕐 {heure} - {status}\n\n"

        await update.message.reply_text(msg)

    except Exception as e:
        await update.message.reply_text(f"Erreur: {e}")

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
