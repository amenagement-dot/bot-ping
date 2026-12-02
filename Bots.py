import os, re, asyncio
from datetime import datetime, timezone
from flask import Flask, request
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, ContextTypes, filters

TOKEN = os.getenv("TELEGRAM_TOKEN") or os.getenv("TOKEN")

app = Flask(__name__)
application = ApplicationBuilder().token(TOKEN).build()

# --- BASE : Classement + Forme sur les 5 derniers (W = win, L = lose) ---
JOUEURS = {
    # Nom: (classement, forme "WWWWL")
    "Stumper Kay": (111, "WWWWL"),  # 4 victoires à Gdansk, 1 défaite à Dusseldorf
    "Dyjas Jakub": (349, "WWLWW"),  # En forme à domicile, 3-0 vs Bobocica
    "Mladenovic Luka": (126, "LWWLL"),
    "Bardet Lilian": (100, "WWLWL"),
    "Kwon Hyuk": (140, "WLWLW"),
    "Brard Romain": (180, "LWLWW"),
    "Bobocica Mihai": (220, "LLWWL"),
    "Mengel Steffen": (256, "WWLLW"),
    "Freitas Marcos": (76, "WWWWW"),
    "Kouraichi Alexis": (101, "WLWWW"),
    "Gomez Gustavo": (121, "WWLWL"),
    "Lutz Camille": (114, "LWWWW"),
    "Piccolin Giorgia": (81, "WWWWL"),
}

def calc_score(rank, forme):
    # Forme : on compte les victoires, le plus récent compte double
    wins = forme.count("W")
    # Streak : si les 2 derniers sont W, bonus
    streak = 0
    if forme.endswith("WW"): streak = 15
    elif forme.endswith("LL"): streak = -15
    # Score final : classement inversé + forme
    # Classement : 400 - rank = plus le rank est petit, plus le score est grand
    score_rank = (400 - rank) * 0.6
    score_forme = (wins * 10 + streak) * 0.4
    return score_rank + score_forme

def analyse_un_match(home, away, forme_home=None, forme_away=None):
    if home not in JOUEURS or away not in JOUEURS:
        return f"🏓 {home} vs {away}\n⚠️ Joueur inconnu.\n👉 Envoie-moi : Nom + classement + forme (ex: Dupont 150 WWWLL)\n━━━━━━━━━━━━━━\n\n"
    
    rank_h, forme_h_base = JOUEURS[home]
    rank_a, forme_a_base = JOUEURS[away]
    forme_h = forme_home or forme_h_base
    forme_a = forme_away or forme_a_base

    score_h = calc_score(rank_h, forme_h)
    score_a = calc_score(rank_a, forme_a)
    diff = abs(score_h - score_a)

    if score_h > score_a:
        fav, outs, fav_score, outs_score = home, away, score_h, score_a
        fav_forme, outs_forme = forme_h, forme_a
        fav_rank, outs_rank = rank_h, rank_a
    else:
        fav, outs, fav_score, outs_score = away, home, score_a, score_h
        fav_forme, outs_forme = forme_a, forme_h
        fav_rank, outs_rank = rank_a, rank_h

    # --- 1. VICTOIRE ---
    if diff > 80:
        victoire = f"✅ Victoire {fav} - Confiance 8/10 FORT"
        score_prob = f"3-0 ou 3-1 pour {fav}"
    elif diff > 50:
        victoire = f"✅ Victoire {fav} - Confiance 7/10 BON"
        score_prob = f"3-1 pour {fav}"
    elif diff > 25:
        victoire = f"✅ Victoire {fav} - Confiance 6/10 MOYEN"
        score_prob = f"3-2 pour {fav}"
    else:
        victoire = f"✅ Victoire {fav} - Confiance 5/10 RISQUÉ"
        score_prob = f"3-2 pour {fav} - 50/50"

    # --- 2. HANDICAP ---
    if diff > 80:
        handicap = f"♿ Handicap: {fav} -1.5 sets"
    elif diff > 50:
        handicap = f"♿ Handicap: {fav} -1.5 sets"
    elif diff > 25:
        handicap = f"♿ Handicap: {outs} +1.5 sets (il prend 1 set)"
    else:
        handicap = f"♿ Handicap: {outs} +1.5 sets - À PRENDRE, match serré"

    # --- 3. TOTAL POINTS ---
    if diff > 80:
        total = f"🔢 Total Points: MOINS de 78.5 (match rapide)"
    elif diff > 50:
        total = f"🔢 Total Points: MOINS de 86.5"
    elif diff > 25:
        total = f"🔢 Total Points: PLUS de 82.5 (match long)"
    else:
        total = f"🔢 Total Points: PLUS de 88.5 (gros combat en 5 sets)"

    return (
        f"🏓 {home} (#{rank_h} - Forme {forme_h}) vs {away} (#{rank_a} - Forme {forme_a})\n"
        f"📊 Score calculé: {home} {score_h:.0f} pts vs {away} {score_a:.0f} pts\n"
        f"{victoire}\n"
        f"🎯 Score probable: {score_prob}\n"
        f"{handicap}\n"
        f"{total}\n"
        f"━━━━━━━━━━━━━━\n\n"
    )

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Bot Prono V12 ✅\n\n"
        "Envoie :\n"
        "Stumper Kay vs Dyjas Jakub\n\n"
        "Ou avec forme :\n"
        "Stumper Kay WWWWL vs Dyjas Jakub LWWLL"
    )

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    if "vs" not in text.lower():
        return
    lignes = [l.strip() for l in text.split("\n") if "vs" in l.lower()]
    await update.message.reply_text(f"J'analyse {len(lignes)} match(s) avec forme... 🏓")
    msg = f"🎯 PRONOS 1xBET - {datetime.now(timezone.utc).strftime('%d/%m %H:%M')} UTC\n\n"
    for ligne in lignes:
        # On cherche : Nom Forme vs Nom Forme
        # Ex: "Stumper Kay WWWWL vs Dyjas Jakub LWWLL"
        m = re.match(r"(.+?)\s*([WWL]{5})?\s+vs\s+(.+?)\s*([WWL]{5})?$", ligne, flags=re.IGNORECASE)
        if not m:
            continue
        home = m.group(1).strip()
        forme_h = m.group(2).upper() if m.group(2) else None
        away = m.group(3).strip()
        forme_a = m.group(4).upper() if m.group(4) else None
        # Nettoie cotes 1xBet si copié
        home = re.sub(r"\s*\d+\.\d+.*$", "", home).strip()
        away = re.sub(r"\s*\d+\.\d+.*$", "", away).strip()
        msg += analyse_un_match(home, away, forme_h, forme_a)
    msg += "⚠️ Jouez responsable."
    await update.message.reply_text(msg)

application.add_handler(CommandHandler("start", start))
application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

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
