import os, requests, asyncio
from datetime import datetime, timedelta, timezone
from flask import Flask, request
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes

TOKEN = os.getenv("TELEGRAM_TOKEN") or os.getenv("TOKEN")
API_KEY = os.getenv("API_SPORTS_KEY")

app = Flask(__name__)
application = ApplicationBuilder().token(TOKEN).build()

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Bot en ligne ✅\nTape /prono pour les matchs qui arrivent dans 5-10 min.")

async def prono(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Je scanne tous les circuits Setka / TT Cup / Challenger... 🏓")
    try:
        headers = {"x-apisports-key": API_KEY}
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        # On prend les matchs d'aujourd'hui
        url = f"https://v1.table-tennis.api-sports.io/fixtures?date={today}"
        r = requests.get(url, headers=headers, timeout=20).json()
        fixtures = r.get("response", [])

        if not fixtures:
            await update.message.reply_text("Aucun match trouvé aujourd'hui. Réessaie dans 30 min.")
            return

        now = datetime.now(timezone.utc)
        prochains = []
        for f in fixtures:
            try:
                date_str = f["date"]  # ex: 2026-12-02T12:15:00+00:00
                dt = datetime.fromisoformat(date_str.replace("Z","+00:00"))
                diff_min = (dt - now).total_seconds() / 60
                # On veut : dans 5 min à 120 min, et pas encore commencé
                if 0 <= diff_min <= 120:
                    league = f["league"]["name"]
                    home = f["players"]["home"]["name"]
                    away = f["players"]["away"]["name"]
                    prochains.append((diff_min, league, home, away, dt))
            except: continue

        if not prochains:
            await update.message.reply_text("😴 Pas de match dans les 2 prochaines heures.\nLes Setka / TT Cup reprennent souvent toutes les 30 min, retape /prono dans 15 min.")
            return

        prochains.sort(key=lambda x: x[0])
        msg = f"🎯 {len(prochains)} MATCHS QUI ARRIVENT\n\n"
        for diff, league, home, away, dt in prochains[:8]:
            heure = dt.strftime("%H:%M")
            if diff < 10:
                tag = "🔥 DANS 5-10 MIN"
            elif diff < 30:
                tag = "⏳ DANS <30 MIN"
            else:
                tag = f"🕐 Dans {int(diff)} min"
            msg += f"{tag}\n🏆 {league} - {heure} UTC\n🏓 {home} vs {away}\n👉 Favori : {home} (à confirmer sur la forme)\n\n"
        msg += "Tape /prono dans 15 min pour les suivants."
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
