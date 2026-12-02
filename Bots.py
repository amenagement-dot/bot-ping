import os, requests, asyncio
from datetime import datetime, timezone, timedelta
from flask import Flask, request
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes

TOKEN = os.getenv("TELEGRAM_TOKEN") or os.getenv("TOKEN")
TT_KEY = os.getenv("TABLE_TENNIS_API_KEY")

app = Flask(__name__)
application = ApplicationBuilder().token(TOKEN).build()

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Bot en ligne ✅\nTape /prono pour les prochains matchs.")

async def prono(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Je cherche les prochains matchs... 🏓")
    try:
        headers = {"Authorization": f"Bearer {TT_KEY}", "Accept": "application/json"}
        now = datetime.now(timezone.utc)
        futurs = []
        for i in range(3):
            d = (now + timedelta(days=i)).strftime("%Y-%m-%d")
            url = f"https://api.tabletennisapi.com/v1/matches?date={d}"
            r = requests.get(url, headers=headers, timeout=20)
            j = r.json()
            data = j.get("data") or []
            for m in data:
                status = str(m.get("status","")).lower()
                if status in ["finished","completed","cancelled","retired"]:
                    continue
                # On enlève les matchs qui ont commencé il y a plus de 1h
                try:
                    dt = datetime.fromisoformat(str(m.get("start_time","")).replace("Z","+00:00"))
                    if dt < now - timedelta(hours=1):
                        continue
                except: pass
                m["_dt"] = str(m.get("start_time",""))
                futurs.append(m)

        if not futurs:
            await update.message.reply_text("😴 Aucun match à venir.")
            return

        futurs.sort(key=lambda x: x.get("_dt",""))
        msg = f"🎯 PROCHAINS MATCHS - {len(futurs)} à venir\n\n"
        for m in futurs[:8]:
            event = m.get("event","Ping")
            if isinstance(event, dict): event = event.get("name","Ping")
            heure = m.get("start_time","")
            try:
                dt = datetime.fromisoformat(heure.replace("Z","+00:00"))
                heure_jolie = dt.strftime("%d/%m %H:%M")
                diff = int((dt-now).total_seconds()/60)
                if diff < 60: tag = f"🔥 Dans {diff} min"
                else: tag = f"⏳ Dans {diff//60}h{diff%60:02d}"
            except:
                heure_jolie = heure; tag = ""

            sides = m.get("sides", [])
            if len(sides) >= 2:
                def get_name(s):
                    if isinstance(s, dict):
                        p = s.get("player") or s.get("team") or s
                        if isinstance(p, dict): return p.get("name","?")
                        return str(p)
                    return str(s)
                home = get_name(sides[0]); away = get_name(sides[1])
            else:
                home="?"; away="?"

            msg += f"🏆 {event}\n"
            msg += f"🏓 {home} vs {away}\n"
            msg += f"🕐 {heure_jolie} UTC - {tag}\n"
            msg += f"👉 Prono à analyser : {home} vs {away}\n\n"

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
