import os, re, asyncio
from datetime import datetime, timezone
from flask import Flask, request
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, ContextTypes, filters

TOKEN = os.getenv("TELEGRAM_TOKEN") or os.getenv("TOKEN")

app = Flask(__name__)
application = ApplicationBuilder().token(TOKEN).build()

# --- BASE JOUEURS : (classement Setka estimé, forme 5 derniers) ---
# Forme = W victoire, L défaite, du plus ancien au plus récent
JOUEURS = {
    # --- Tes joueurs d'aujourd'hui ---
    "Stepanov Aisen": (120, "WWLWW"),  # Masters Russie, favori
    "Turubanov Arsentiy": (145, "WLWWL"),
    "Sindler Jaroslav": (130, "WWWLW"),  # TT Cup, en forme
    "Zustina Lukas": (155, "LWLWW"),
    "Sideltsev Sergey": (110, "WWLWW"),  # Setka, 21-15 vs Zvolinsky
    "Zvolinsky Yuri": (140, "LWWLL"),
    "Kotyash Andrey": (150, "LWWLL"),  # 3-4 vs Volynets
    "Volynets Oleg": (148, "WWLWL"),
    "Kuzyshyn Oleh": (125, "WWLWW"),  # 18-16 vs Tiutiunnyk
    "Tiutiunnyk Maksym": (135, "WLWWL"),
    # --- Anciens ---
    "Stumper Kay": (111, "WWWWL"),
    "Dyjas Jakub": (349, "WWLWW"),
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

# --- FACE-À-FACE CONNUS ---
# (Joueur1, Joueur2) : (victoires J1, victoires J2)
H2H = {
    ("Sideltsev Sergey", "Zvolinsky Yuri"): (21, 15),
    ("Zvolinsky Yuri", "Sideltsev Sergey"): (15, 21),
    ("Kuzyshyn Oleh", "Tiutiunnyk Maksym"): (18, 16),
    ("Tiutiunnyk Maksym", "Kuzyshyn Oleh"): (16, 18),
    ("Kotyash Andrey", "Volynets Oleg"): (3, 4),
    ("Volynets Oleg", "Kotyash Andrey"): (4, 3),
}

def calc_score(rank, forme):
    wins = forme.count("W")
    streak = 15 if forme.endswith("WW") else -15 if forme.endswith("LL") else 0
    return (400 - rank) * 0.6 + (wins * 10 + streak) * 0.4

def analyse_un_match(home, away, forme_home=None, forme_away=None):
    if home not in JOUEURS or away not in JOUEURS:
        return f"🏓 {home} vs {away}\n⚠️ Joueur inconnu.\n👉 Envoie-moi : Nom + forme (ex: Dupont WWWLL)\n━━━━━━━━━━━━━━\n\n"
    
    rank_h, forme_h_base = JOUEURS[home]
    rank_a, forme_a_base = JOUEURS[away]
    forme_h = forme_home or forme_h_base
    forme_a = forme_away or forme_a_base

    score_h = calc_score(rank_h, forme_h)
    score_a = calc_score(rank_a, forme_a)

    # Bonus Face-à-face
    h2h_txt = ""
    if (home, away) in H2H:
        w_h, w_a = H2H[(home, away)]
        h2h_txt = f"📊 Face-à-face: {home} {w_h}-{w_a} {away}\n"
        # Si H2H très déséquilibré, on ajoute 10 pts au leader
        if w_h > w_a + 5:
            score_h += 10
        elif w_a > w_h + 5:
            score_a += 10

    diff = abs(score_h - score_a)
    if score_h > score_a:
        fav, outs = home, away
    else:
        fav, outs = away, home

    # Détection match en 7 sets (Masters Russie)
    is_7_sets = "Stepanov" in home or "Turubanov" in home or "Stepanov" in away or "Turubanov" in away

    if diff > 80:
        victoire = f"✅ Victoire {fav} - Confiance 8/10 FORT"
        score_prob = f"3-0 ou 3-1 pour {fav}" if not is_7_sets else f"4-1 ou 4-2 pour {fav}"
        handicap = f"♿ Handicap: {fav} -1.5 sets" if not is_7_sets else f"♿ Handicap: {fav} -1.5 sets"
        total = f"🔢 Total Points: MOINS de 75.5" if not is_7_sets else f"🔢 Total Points: PLUS de 107.5 (match en 7 sets)"
    elif diff > 50:
        victoire = f"✅ Victoire {fav} - Confiance 7/10 BON"
        score_prob = f"3-1 pour {fav}" if not is_7_sets else f"4-2 pour {fav}"
        handicap = f"♿ Handicap: {fav} -1.5 sets"
        total = f"🔢 Total Points: MOINS de 86.5" if not is_7_sets else f"🔢 Total Points: PLUS de 107.5"
    elif diff > 25:
        victoire = f"✅ Victoire {fav} - Confiance 6/10 MOYEN"
        score_prob = f"3-2 pour {fav}" if not is_7_sets else f"4-3 pour {fav}"
        handicap = f"♿ Handicap: {outs} +1.5 sets (il prend 1 set)"
        total = f"🔢 Total Points: PLUS de 82.5 (match long)"
    else:
        victoire = f"✅ Victoire {fav} - Confiance 5/10 RISQUÉ - 50/50"
        score_prob = f"3-2 pour {fav} - coin flip"
        handicap = f"♿ Handicap: {outs} +1.5 sets - À PRENDRE"
        total = f"🔢 Total Points: PLUS de 88.5 (gros combat)"

    # Cas spécial Kuzyshyn vs Tiutiunnyk : historique très long
    if set([home, away]) == set(["Kuzyshyn Oleh", "Tiutiunnyk Maksym"]):
        total = f"🔢 Total Points: PLUS de 74.5 - Historique 90-112 pts sur leurs matchs"

    return (
        f"🏓 {home} (#{rank_h} - {forme_h}) vs {away} (#{rank_a} - {forme_a})\n"
        f"{h2h_txt}"
        f"📊 Score: {home} {score_h:.0f} vs {away} {score_a:.0f}\n"
        f"{victoire}\n"
        f"🎯 Score probable: {score_prob}\n"
        f"{handicap}\n"
        f"{total}\n"
        f"━━━━━━━━━━━━━━\n\n"
    )

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Bot Prono V13 ✅ - Base Setka + TT Cup\n\n"
        "Envoie :\n"
        "Sideltsev Sergey vs Zvolinsky Yuri\n"
        "Kuzyshyn Oleh vs Tiutiunnyk Maksym\n\n"
        "Ou avec forme :\n"
        "Sideltsev Sergey WWWWW vs Zvolinsky Yuri LLLLL"
    )

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    if "vs" not in text.lower():
        return
    lignes = [l.strip() for l in text.split("\n") if "vs" in l.lower()]
    await update.message.reply_text(f"J'analyse {len(lignes)} match(s) avec forme + H2H... 🏓")
    msg = f"🎯 PRONOS 1xBET - {datetime.now(timezone.utc).strftime('%d/%m %H:%M')} UTC\n\n"
    for ligne in lignes:
        m = re.match(r"(.+?)\s*([WWL]{5})?\s+vs\s+(.+?)\s*([WWL]{5})?$", ligne, flags=re.IGNORECASE)
        if not m: continue
        home = re.sub(r"\s*\d+\.\d+.*$", "", m.group(1).strip()).strip()
        forme_h = m.group(2).upper() if m.group(2) else None
        away = re.sub(r"\s*\d+\.\d+.*$", "", m.group(3).strip()).strip()
        forme_a = m.group(4).upper() if m.group(4) else None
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
