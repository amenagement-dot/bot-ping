import os, datetime, requests, asyncio
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes
from flask import Flask, request

TOKEN = os.environ.get("TOKEN")
PORT = int(os.environ.get("PORT", 10000))
WEBHOOK_URL = os.environ.get("WEBHOOK_URL")

async def start(update, context):
    await update.message.reply_text("🏓 Bot prêt !\n/predict Joueur1 points forme | Joueur2 points forme\n/matchs")

async def matchs(update, context):
    await update.message.reply_text("🔍 Je cherche les matchs...")
    try:
        today = datetime.date.today().isoformat()
        url = f"https://api.sofascore.com/api/v1/sport/table-tennis/scheduled-events/{today}"
        r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
        events = r.json().get("events", [])[:10]
        if not events:
            await update.message.reply_text("😴 Aucun match aujourd'hui.")
            return
        msg = "🏓 MATCHS DU JOUR :\n\n"
        for e in events:
            msg += f"• {e['homeTeam']['name']} vs {e['awayTeam']['name']}\n"
        await update.message.reply_text(msg)
    except:
        await update.message.reply_text("❌ Impossible de récupérer les matchs.")

async def predict(update, context):
    try:
        text = " ".join(context.args)
        p1, p2 = text.split("|")
        n1, r1, f1 = p1.strip().split()
        n2, r2, f2 = p2.strip().split()
        s1 = float(r1)*0.6 + float(f1)*400
        s2 = float(r2)*0.6 + float(f2)*400
        prob1 = 1/(1+10**((s2-s1)/400))*100
        winner = n1 if prob1>50 else n2
        await update.message.reply_text(f"🏓 {n1} vs {n2}\n🏆 Vainqueur : {winner} ({max(prob1,100-prob1):.0f}%)")
    except:
        await update.message.reply_text("Exemple:\n/predict Calderano 1850 0.7 | Moregardh 1780 0.6")

app_flask = Flask(__name__)
app_tg = ApplicationBuilder().token(TOKEN).build()
app_tg.add_handler(CommandHandler("start", start))
app_tg.add_handler(CommandHandler("matchs", matchs))
app_tg.add_handler(CommandHandler("predict", predict))

@app_flask.route(f"/{TOKEN}", methods=["POST"])
def webhook():
    update = Update.de_json(request.get_json(force=True), app_tg.bot)
    asyncio.run(app_tg.process_update(update))
    return "ok"

@app_flask.route("/")
def home():
    return "Bot en ligne !"

if __name__ == "__main__":
    async def setup():
        await app_tg.initialize()
        await app_tg.bot.set_webhook(url=f"{WEBHOOK_URL}/{TOKEN}")
        await app_tg.start()
    asyncio.run(setup())
    app_flask.run(host="0.0.0.0", port=PORT)
