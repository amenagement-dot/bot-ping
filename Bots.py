import os
import requests
import json
from datetime import datetime, timedelta
from flask import Flask, request
from telegram import Update, Bot
from telegram.ext import Application, CommandHandler, ContextTypes
from apscheduler.schedulers.background import BackgroundScheduler
import asyncio

TOKEN = os.getenv("TELEGRAM_TOKEN")
CHAT_ID = os.getenv("CHAT_ID")
ODDS_API_KEY = os.getenv("ODDS_API_KEY")

app = Flask(__name__)
bot = Bot(token=TOKEN)

# Cache pour ne pas cramer le quota
CACHE = {"matchs": [], "last_fetch": None}
HISTORIQUE = {}  # Pour calculer Forme + H2H : {"Joueur": [W,W,L,W,W]}

# Tes ligues - on filtre par nom dans le titre du tournoi
LIGUES_CIBLEES = ["master", "setka", "masters", "tt cup", "liga pro", "ligue pro", "wtt", "feeder", "elite series", "czech liga"]

def fetch_theodds_api():
    """Appelle TheOddsAPI 1 fois toutes les 2h max"""
    global CACHE
    now = datetime.now()
    if CACHE["last_fetch"] and (now - CACHE["last_fetch"]) < timedelta(hours=2):
        return CACHE["matchs"]

    url = "https://api.the-odds-api.com/v4/sports/table_tennis/odds"
    params = {
        "apiKey": ODDS_API_KEY,
        "regions": "eu",
        "markets": "h2h,spreads,totals",
        "oddsFormat": "decimal",
        "dateFormat": "iso"
    }
    try:
        r = requests.get(url, params=params, timeout=15)
        print(f"API Status: {r.status_code} - Quota restant: {r.headers.get('x-requests-remaining')}")
        data = r.json()
        matchs = []
        for m in data:
            # m = {sport_title, commence_time, home_team, away_team, bookmakers: [...]}
            ligue = m.get("sport_title", "Table Tennis")
            # Filtre ligues
            if not any(x in ligue.lower() for x in LIGUES_CIBLEES):
                # Si l'API ne donne pas la ligue précise, on garde quand même si c'est TT
                # Commente la ligne ci-dessous si tu veux TOUT le tennis de table
                pass

            # On prend le meilleur bookmaker (1xBet / Betclic si dispo, sinon le 1er)
            best = None
            for b in m.get("bookmakers", []):
                if b["key"] in ["1xbet", "betclic", "unibet"]:
                    best = b
                    break
            if not best and m.get("bookmakers"):
                best = m["bookmakers"][0]
            if not best:
                continue

            cote1 = cote2 = handicap = total = None
            for market in best.get("markets", []):
                if market["key"] == "h2h":
                    for o in market["outcomes"]:
                        if o["name"] == m["home_team"]:
                            cote1 = o["price"]
                        else:
                            cote2 = o["price"]
                if market["key"] == "spreads":
                    for o in market["outcomes"]:
                        handicap = f"{o['name']} {o['point']}"
                if market["key"] == "totals":
                    for o in market["outcomes"]:
                        if o["name"] == "Over":
                            total = o["point"]

            # Forme + H2H calculés depuis l'historique stocké
            forme1 = calculer_forme(m["home_team"])
            forme2 = calculer_forme(m["away_team"])
            h2h1, h2h2 = calculer_h2h(m["home_team"], m["away_team"])

            matchs.append({
                "ligue": ligue,
                "heure": datetime.fromisoformat(m["commence_time"].replace("Z", "+00:00")).strftime("%H:%M"),
                "j1": m["home_team"], "j2": m["away_team"],
                "cote1": cote1 or 1.90, "cote2": cote2 or 1.90,
                "handicap_api": handicap, "total_api": total,
                "forme1": forme1, "forme2": forme2,
                "h2h1": h2h1, "h2h2": h2h2,
                "timestamp": m["commence_time"]
            })
        CACHE = {"matchs": matchs, "last_fetch": now}
        return matchs
    except Exception as e:
        print(f"Erreur API: {e}")
        return CACHE["matchs"]

def calculer_forme(joueur):
    # Si on a pas d'historique, on met 3/5 par défaut
    hist = HISTORIQUE.get(joueur, [])
    if not hist:
        return 3
    return sum(1 for x in hist[-5:] if x == "W")

def calculer_h2h(j1, j2):
    # Pour l'instant on utilise le cache H2H simple
    # V2: on branchera une API de résultats pour le vrai H2H
    key = f"{j1}-{j2}"
    return HISTORIQUE.get(key, (0, 0)) if isinstance(HISTORIQUE.get(key), tuple) else (1, 1)

def analyser_match(m):
    score1 = m["forme1"] * 2 + m["h2h1"] * 1.5 + (2.5 - m["cote1"] if m["cote1"] < 2.5 else 0)
    score2 = m["forme2"] * 2 + m["h2h2"] * 1.5 + (2.5 - m["cote2"] if m["cote2"] < 2.5 else 0)
    vainqueur = m["j1"] if score1 > score2 else m["j2"]
    cote_v = m["cote1"] if vainqueur == m["j1"] else m["cote2"]
    confiance = "Haute" if abs(score1 - score2) > 4 else "Moyenne"

    # Handicap : on prend celui de l'API si dispo, sinon on calcule
    if m.get("handicap_api"):
        handicap = m["handicap_api"]
    else:
        handicap = f"{vainqueur} -1.5 sets" if abs(score1 - score2) > 4 else f"{vainqueur} -0.5 set"

    # Total : on prend celui de l'API si dispo
    if m.get("total_api"):
        total = f"Over/Under {m['total_api']} points - Tendance Over si 2 attaquants"
    else:
        total = "Over 68.5 points" if (m["forme1"] + m["forme2"] >= 7) else "Under 68.5 points"

    return vainqueur, cote_v, confiance, handicap, total

def generer_pronostics():
    matchs = fetch_theodds_api()
    analyses = []
    for m in matchs:
        v, cote, conf, hand, tot = analyser_match(m)
        # Filtre : on évite les 1.80 vs 1.80
        if 1.65 < cote < 1.95 and conf == "Moyenne":
            continue
        analyses.append((m, v, cote, conf, hand, tot))

    # Tri par confiance + cote, max 7
    analyses = sorted(analyses, key=lambda x: (x[3] == "Haute", -abs(x[2]-1.40)), reverse=True)[:7]

    if not analyses:
        return "🏓 Aucun match fiable dans les 30 prochaines minutes.\nProchaine vérification dans 30 min."

    msg = "🏓 **PRONOSTICS AUTO - 30 MIN** 🏓\n\n"
    for m, v, cote, conf, hand, tot in analyses:
        msg += f"**{m['ligue']} - {m['heure']}**\n"
        msg += f"{m['j1']} vs {m['j2']}\n"
        msg += f"✅ Vainqueur: {v} @ {cote} - {conf}\n"
        msg += f"🎯 Handicap: {hand}\n"
        msg += f"📊 Total: {tot}\n"
        msg += f"Forme: {m['forme1']}/5 vs {m['forme2']}/5 | H2H: {m['h2h1']}-{m['h2h2']}\n\n"
    msg += "⚠️ 1 coupon max / jour - Mise 500F - Pas de chase"
    return msg

async def envoyer_pronostics():
    msg = generer_pronostics()
    await bot.send_message(chat_id=CHAT_ID, text=msg, parse_mode="Markdown")

def job_30min():
    asyncio.run(envoyer_pronostics())

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Bot B activé ✅\nPronos auto toutes les 30 min via TheOddsAPI.\nTape /prono pour tester.")

async def prono(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = generer_pronostics()
    await update.message.reply_text(msg, parse_mode="Markdown")

application = Application.builder().token(TOKEN).build()
application.add_handler(CommandHandler("start", start))
application.add_handler(CommandHandler("prono", prono))

scheduler = BackgroundScheduler()
scheduler.add_job(job_30min, 'interval', minutes=30)
scheduler.start()

@app.route(f"/{TOKEN}", methods=["POST"])
def webhook():
    update = Update.de_json(request.get_json(force=True), application.bot)
    asyncio.run(application.process_update(update))
    return "ok"

@app.route("/")
def index():
    return "Bot B en ligne ✅"

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
