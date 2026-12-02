import os, requests, asyncio
from datetime import datetime, timezone
from flask import Flask, request
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes

TOKEN = os.getenv("TELEGRAM_TOKEN") or os.getenv("TOKEN")
ODDS_API_KEY = os.getenv("ODDS_API_KEY")

app = Flask(__name__)
application = ApplicationBuilder().token(TOKEN).build()

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Bot en ligne ✅\nTape /prono pour les matchs du jour.")

async def prono(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Je récupère tous les matchs du jour... 🏓")
    try:
        url = f"https://api.the-odds-api.com/v4/sports/table_tennis/odds?apiKey={ODDS_API_KEY}&regions=eu&markets=h2h&oddsFormat=decimal"
        r = requests.get(url, timeout=20).json()

        if not r or not isinstance(r, list) or len(r) == 0:
            await update.message.reply_text("😴 L'API ne donne aucun match de ping pour aujourd'hui.\nCe n'est pas le bot, c'est l'API qui est vide aujourd'hui. Retente demain matin.")
            return

        # ON NE FILTRE PLUS PAR HEURE - On prend TOUS les matchs du jour
        matchs = []
        for m in r:
            try:
                dt = datetime.fromisoformat(m['commence_time'].replace("Z","+00:00"))
                heure = dt.strftime("%H:%M")
                home = m['home_team']; away = m['away_team']
                league = m.get('sport_title', 'Table Tennis')
                odds = m['bookmakers'][0]['markets'][0]['outcomes']
                o1 = [x for x in odds if x['name']==home][0]['price']
                o2 = [x for x in odds if x['name']==away][0]['price']
                pick, cote = (home, o1) if o1 < o2 else (away, o2)
                matchs.append((dt, heure, home, away, pick, cote, league))
            except: continue

        matchs.sort(key=lambda x: x[0])

        msg = f"🎯 MATCHS DU JOUR - {len(matchs)} matchs trouvés\n\n"
        for dt, heure, home, away, pick, cote, league in matchs[:10]:
            msg += f"🕐 {heure} UTC - {league}\n"
            msg += f"🏓 {home} vs {away}\n"
            msg += f"👉 Victoire {pick} @ {cote}\n\n"

        msg += "Voilà tous les matchs possibles du jour. Tu choisis lesquels tu joues."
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
