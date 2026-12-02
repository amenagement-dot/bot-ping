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
    await update.message.reply_text("Bot en ligne ✅\nTape /prono pour les matchs qui arrivent.")

async def prono(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Je scanne les matchs qui arrivent dans les prochaines heures... 🏓")
    try:
        url = f"https://api.the-odds-api.com/v4/sports/table_tennis/odds?apiKey={ODDS_API_KEY}&regions=eu&markets=h2h&oddsFormat=decimal"
        r = requests.get(url, timeout=20).json()

        if not r or not isinstance(r, list):
            await update.message.reply_text("😴 Aucun match dispo en ce moment sur l'API. Retente dans 15-30 min.")
            return

        now = datetime.now(timezone.utc)
        prochains = []
        for m in r:
            try:
                dt = datetime.fromisoformat(m['commence_time'].replace("Z","+00:00"))
                diff = (dt - now).total_seconds()/60
                # On garde : de maintenant à +6h, pour avoir les matchs dans 5-10 min ET les suivants
                if -10 <= diff <= 360:
                    home = m['home_team']; away = m['away_team']
                    odds = m['bookmakers'][0]['markets'][0]['outcomes']
                    o1 = [x for x in odds if x['name']==home][0]['price']
                    o2 = [x for x in odds if x['name']==away][0]['price']
                    pick, cote = (home, o1) if o1 < o2 else (away, o2)
                    prochains.append((diff, home, away, pick, cote, dt))
            except: continue

        if not prochains:
            await update.message.reply_text(f"J'ai trouvé {len(r)} matchs mais aucun dans les 6 prochaines heures.\nLes prochains sont plus tard. Retente dans 1h.")
            return

        prochains.sort(key=lambda x: x[0])
        msg = f"🎯 {len(prochains)} MATCHS QUI ARRIVENT\n\n"
        for diff, home, away, pick, cote, dt in prochains[:8]:
            heure = dt.strftime("%H:%M")
            if diff < 10:
                tag = "🔥 DANS 5-10 MIN"
            elif diff < 60:
                tag = f"⏳ Dans {int(diff)} min"
            else:
                tag = f"🕐 Dans {int(diff//60)}h{int(diff%60):02d} - {heure} UTC"
            msg += f"{tag}\n🏓 {home} vs {away}\n👉 Victoire {pick} @ {cote}\n\n"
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
