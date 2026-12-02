import os, requests, asyncio
from flask import Flask, request
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes

TOKEN = os.getenv("TELEGRAM_TOKEN") or os.getenv("TOKEN")
ODDS_API_KEY = os.getenv("ODDS_API_KEY")

app = Flask(__name__)
application = ApplicationBuilder().token(TOKEN).build()

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Bot en ligne ✅ Tape /prono pour un pronostic.")

async def prono(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Recherche des matchs Setka Cup / TT Cup...")
    try:
        url = f"https://api.the-odds-api.com/v4/sports/table_tennis/odds?apiKey={ODDS_API_KEY}&regions=eu&markets=h2h&oddsFormat=decimal"
        r = requests.get(url, timeout=15).json()
        if not r or not isinstance(r, list):
            await update.message.reply_text("Aucun match fiable pour le moment.")
            return
        msg = "🎯 PRONO DU JOUR\n\n"
        count = 0
        for m in r:
            try:
                home = m['home_team']
                away = m['away_team']
                odds = m['bookmakers'][0]['markets'][0]['outcomes']
                o1 = [x for x in odds if x['name']==home][0]['price']
                o2 = [x for x in odds if x['name']==away][0]['price']
                if 1.45 <= min(o1,o2) <= 1.85:
                    pick = home if o1 < o2 else away
                    cote = min(o1,o2)
                    msg += f"🏓 {home} vs {away}\n👉 Victoire {pick} @ {cote}\n\n"
                    count += 1
                    if count >= 5: break
            except: continue
        if count==0:
            msg += "Aucun match fiable avec cote 1.45-1.85 pour le moment."
        await update.message.reply_text(msg)
    except Exception as e:
        await update.message.reply_text(f"Erreur API: {e}")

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
