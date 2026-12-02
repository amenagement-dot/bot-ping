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
        # On essaie 2 endpoints : live + fixtures du jour
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        urls = [
            f"https://api.tabletennisapi.com/v1/fixtures?date={today}",
            f"https://api.tabletennisapi.com/v1/events?date={today}",
            f"https://api.tabletennisapi.com/v1/live",
        ]
        events = []
        debug = ""
        for url in urls:
            r = requests.get(url, headers=headers, timeout=20)
            debug += f"{url} -> {r.status_code} | "
            try:
                j = r.json()
                # On prend ce qu'il y a, peu importe le nom du champ
                data = j.get("data") or j.get("events") or j.get("fixtures") or j.get("matches") or []
                if isinstance(data, list) and len(data) > 0:
                    events = data
                    break
            except: pass

        if not events:
            await update.message.reply_text(f"Debug: {debug}\n\nToujours vide, envoie-moi ce message debug, je te dis ce qui bloque.")
            return

        msg = f"🎯 MATCHS DU JOUR - {len(events)} trouvés\n\n"
        for e in events[:10]:
            # On essaie de lire les noms peu importe le format
            home = e.get("home_player") or e.get("homeTeam") or e.get("player1") or str(e)[:50]
            away = e.get("away_player") or e.get("awayTeam") or e.get("player2") or ""
            league = e.get("tournament") or e.get("league") or e.get("event") or "Ping"
            if isinstance(league, dict): league = league.get("name", "Ping")
            if isinstance(home, dict): home = home.get("name", "?")
            if isinstance(away, dict): away = away.get("name", "?")
            heure = e.get("start_time") or e.get("date") or e.get("time") or ""
            msg += f"🏆 {league}\n🏓 {home} vs {away}\n🕐 {heure}\n\n"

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
