import os, requests, asyncio
from flask import Flask, request
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes

TOKEN = os.getenv("TELEGRAM_TOKEN") or os.getenv("TOKEN")
ODDS_API_KEY = os.getenv("ODDS_API_KEY")

app = Flask(__name__)
application = ApplicationBuilder().token(TOKEN).build()

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Bot en ligne ✅\nTape /prono pour voir les matchs du moment.")

def confiance(cote):
    if 1.30 <= cote <= 1.60:
        return "🔥 Forte"
    elif 1.61 <= cote <= 1.90:
        return "✅ Moyenne"
    else:
        return "⚠️ Faible"

async def prono(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Recherche des matchs de Ping Pong en cours... 🏓")
    try:
        url = f"https://api.the-odds-api.com/v4/sports/table_tennis/odds?apiKey={ODDS_API_KEY}&regions=eu&markets=h2h&oddsFormat=decimal"
        r = requests.get(url, timeout=20).json()

        if not r or not isinstance(r, list) or len(r) == 0:
            await update.message.reply_text("😴 Aucun match de Ping Pong dispo en ce moment sur l'API.\nRéessaie dans 1h, les Setka / TT Cup arrivent souvent l'après-midi.")
            return

        # On récupère tous les matchs valides
        matchs = []
        for m in r:
            try:
                home = m['home_team']
                away = m['away_team']
                league = m.get('sport_title', 'Table Tennis')
                commence = m.get('commence_time', '')[11:16]  # heure
                odds = m['bookmakers'][0]['markets'][0]['outcomes']
                o1 = [x for x in odds if x['name']==home][0]['price']
                o2 = [x for x in odds if x['name']==away][0]['price']
                # On prend le favori
                if o1 < o2:
                    pick, cote = home, o1
                else:
                    pick, cote = away, o2
                # Score : on préfère les cotes proches de 1.55 (les plus fiables)
                score = abs(cote - 1.55)
                matchs.append((score, home, away, pick, cote, league, commence))
            except:
                continue

        if len(matchs) == 0:
            await update.message.reply_text("Matchs trouvés mais cotes incomplètes. Réessaie dans quelques minutes.")
            return

        # On trie : les meilleurs d'abord
        matchs.sort(key=lambda x: x[0])

        msg = f"🎯 PRONO DU JOUR - {len(matchs)} matchs trouvés\n\n"
        for score, home, away, pick, cote, league, commence in matchs[:5]:
            msg += f"🏓 {home} vs {away}\n"
            msg += f"🏆 {league} - {commence} UTC\n"
            msg += f"👉 Victoire {pick} @ {cote}\n"
            msg += f"Confiance : {confiance(cote)}\n\n"

        msg += "⚠️ Joue avec modération, ce ne sont que des stats."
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
