import os, re, asyncio
from datetime import datetime, timezone
from flask import Flask, request
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, ContextTypes, filters

TOKEN = os.getenv("TELEGRAM_TOKEN") or os.getenv("TOKEN")
app = Flask(__name__)
application = ApplicationBuilder().token(TOKEN).build()

# --- BASE : (classement estimé, forme, match en 7 sets ?) ---
JOUEURS = {
    # --- MASTERS RUSSIE / BÉLARUS - 7 sets ---
    "Stepanov Aisen": (120, "WWLWW", True),
    "Turubanov Arsentiy": (145, "WLWWL", True),
    "Tikhonov Bogdan": (115, "WWWLW", True),
    "Gafurov Nabijon": (135, "WLWWL", True),
    "Samsonov Ilya": (110, "WWWWL", True),
    "Blinets Alexander": (140, "LWWLW", True),
    # --- SETKA CUP - 5 sets ---
    "Sideltsev Sergey": (110, "WWLWW", False),
    "Zvolinsky Yuri": (140, "LWWLL", False),
    "Kotyash Andrey": (150, "LWWLL", False),
    "Volynets Oleg": (148, "WWLWL", False),
    "Kuzyshyn Oleh": (125, "WWLWW", False),
    "Tiutiunnyk Maksym": (135, "WLWWL", False),
    "Zaika B": (155, "LWWLL", False),
    "Bezpalyi Vadym": (130, "WWLWW", False),
    "Zvolinskyi Y": (145, "WLWWL", False),
    # --- TT CUP - 5 sets ---
    "Sindler Jaroslav": (130, "WWWLW", False),
    "Zustina Lukas": (155, "LWLWW", False),
    "Kanak A": (140, "WWLLW", False),
    "Benes R": (120, "WWWLW", False),
    "Chaloupka F": (150, "LWWLL", False),
    "Moravec B": (115, "WWWWL", False),
    "Zahradka Z": (135, "WLWWL", False),
    "Sochor M": (125, "WWLWW", False),
    # --- CZECH LIGA PRO - 5 sets ---
    "Paril Ondrej": (150, "LWLWW", False),
    "Sedlacek Michal": (125, "WWLWW", False),
    "Vavrecka Michal": (130, "WLWLW", False),
    "Prikasky Libor": (140, "WWLWL", False),
    "Sedlak Marek": (120, "WWWLW", False),
    "Kulhanek Tomas": (145, "LWWLL", False),
    "Postelt Vladimir": (110, "WWWWL", False),
    "Plachy Jiri": (155, "LLWLW", False),
    "Kulhanek Pavel": (145, "WWWLW", False),
    "Strnad Jaroslav": (125, "WWLWW", False),
    "Kolar V": (120, "WWWWL", False),
    "Hofman D": (165, "LLLLW", False),
    # --- LIGA PRO RUSSIE - 5 sets ---
    "Pinkovskii P": (135, "WLWWL", False),
    "Martyukhin S": (130, "WWLWW", False),
    "Rudenko V": (125, "WWWLW", False),
    "Kasatkin V": (150, "LWLWW", False),
}

# --- H2H RÉELS ---
H2H = {
    ("Sideltsev Sergey", "Zvolinsky Yuri"): (21, 15),
    ("Kuzyshyn Oleh", "Tiutiunnyk Maksym"): (18, 16),
    ("Kotyash Andrey", "Volynets Oleg"): (3, 4),
    ("Kanak A", "Benes R"): (1, 4),
    ("Chaloupka F", "Moravec B"): (1, 9),
    ("Zahradka Z", "Sochor M"): (3, 7),
    # NOUVEAUX 17:00
    ("Zaika B", "Volynets Oleg"): (3, 7),
    ("Pinkovskii P", "Martyukhin S"): (6, 4),
    ("Rudenko V", "Kasatkin V"): (6, 2),
    ("Kolar V", "Hofman D"): (4, 0),
}

ALIAS = {
    "Sideltsev": "Sideltsev Sergey", "Zvolinsky": "Zvolinsky Yuri",
    "Zvolinskyi": "Zvolinskyi Y", "Bezpalyi": "Bezpalyi Vadym",
    "Kuzyshyn": "Kuzyshyn Oleh", "Tiutiunnyk": "Tiutiunnyk Maksym",
    "Kotyash": "Kotyash Andrey", "Volynets": "Volynets Oleg",
    "Zaika": "Zaika B", "Stepanov": "Stepanov Aisen",
    "Turubanov": "Turubanov Arsentiy", "Tikhonov": "Tikhonov Bogdan",
    "Gafurov": "Gafurov Nabijon", "Samsonov": "Samsonov Ilya",
    "Blinets": "Blinets Alexander", "Sindler": "Sindler Jaroslav",
    "Zustina": "Zustina Lukas", "Kanak": "Kanak A", "Benes": "Benes R",
    "Chaloupka": "Chaloupka F", "Moravec": "Moravec B",
    "Zahradka": "Zahradka Z", "Sochor": "Sochor M",
    "Paril": "Paril Ondrej", "Sedlacek": "Sedlacek Michal",
    "Vavrecka": "Vavrecka Michal", "Prikasky": "Prikasky Libor",
    "Sedlak": "Sedlak Marek", "Postelt": "Postelt Vladimir",
    "Plachy": "Plachy Jiri", "Strnad": "Strnad Jaroslav",
    "Kolar": "Kolar V", "Hofman": "Hofman D",
    "Pinkovskii": "Pinkovskii P", "Martyukhin": "Martyukhin S",
    "Rudenko": "Rudenko V", "Kasatkin": "Kasatkin V",
    "Kulhanek Tomas": "Kulhanek Tomas", "Kulhanek Pavel": "Kulhanek Pavel",
}

def normalize(nom):
    nom = nom.strip()
    if nom in JOUEURS: return nom
    if nom in ALIAS: return ALIAS[nom]
    for k in JOUEURS:
        if nom.lower() in k.lower() or k.lower().startswith(nom.lower()):
            return k
    return nom

def calc_score(rank, forme):
    wins = forme.count("W")
    streak = 15 if forme.endswith("WW") else -15 if forme.endswith("LL") else 0
    return (400 - rank) * 0.6 + (wins * 10 + streak) * 0.4

def analyse_un_match(home_raw, away_raw, forme_home=None, forme_away=None):
    home = normalize(home_raw); away = normalize(away_raw)
    if home not in JOUEURS or away not in JOUEURS:
        return f"🏓 {home_raw} vs {away_raw}\n⚠️ Joueur inconnu.\n━━━━━━━━━━━━━━\n\n"
    rank_h, forme_h_base, is7_h = JOUEURS[home]
    rank_a, forme_a_base, is7_a = JOUEURS[away]
    forme_h = forme_home or forme_h_base
    forme_a = forme_away or forme_a_base
    is7 = is7_h or is7_a
    score_h = calc_score(rank_h, forme_h)
    score_a = calc_score(rank_a, forme_a)
    h2h_txt = ""
    if (home, away) in H2H:
        w_h, w_a = H2H[(home, away)]
        h2h_txt = f"📊 H2H: {home} {w_h}-{w_a} {away}\n"
        if w_h > w_a + 5: score_h += 12
        elif w_a > w_h + 5: score_a += 12
        elif w_h > w_a: score_h += 5
        elif w_a > w_h: score_a += 5
    elif (away, home) in H2H:
        w_a, w_h = H2H[(away, home)]
        h2h_txt = f"📊 H2H: {home} {w_h}-{w_a} {away}\n"
        if w_h > w_a + 5: score_h += 12
        elif w_a > w_h + 5: score_a += 12

    diff = abs(score_h - score_a)
    fav = home if score_h > score_a else away
    outs = away if fav == home else home

    if diff > 80:
        victoire = f"✅ VICTOIRE: {fav} - Confiance 8/10 FORT"
        score_prob = f"🎯 Score: 3-0 ou 3-1 pour {fav}" if not is7 else f"🎯 Score: 4-1 ou 4-2 pour {fav}"
        handicap = f"♿ HANDICAP: {fav} -1.5 sets" if not is7 else f"♿ HANDICAP: {outs} +5.5 pts"
        total = f"🔢 TOTAL: MOINS de 78.5 pts" if not is7 else f"🔢 TOTAL: PLUS de 104.5 pts"
    elif diff > 50:
        victoire = f"✅ VICTOIRE: {fav} - Confiance 7/10 BON"
        score_prob = f"🎯 Score: 3-1 pour {fav}" if not is7 else f"🎯 Score: 4-2 pour {fav}"
        handicap = f"♿ HANDICAP: {fav} -1.5 sets" if not is7 else f"♿ HANDICAP: {outs} +5.5 pts"
        total = f"🔢 TOTAL: MOINS de 82.5 pts" if not is7 else f"🔢 TOTAL: PLUS de 99.5 pts"
    elif diff > 25:
        victoire = f"✅ VICTOIRE: {fav} - Confiance 6/10 MOYEN"
        score_prob = f"🎯 Score: 3-2 pour {fav}" if not is7 else f"🎯 Score: 4-3 pour {fav}"
        handicap = f"♿ HANDICAP: {outs} +1.5 sets"
        total = f"🔢 TOTAL: PLUS de 82.5 pts" if not is7 else f"🔢 TOTAL: PLUS de 104.5 pts"
    else:
        victoire = f"✅ VICTOIRE: {fav} - Confiance 5/10 RISQUÉ"
        score_prob = f"🎯 Score: 3-2 pour {fav} - 50/50"
        handicap = f"♿ HANDICAP: {outs} +1.5 sets - À PRENDRE"
        total = f"🔢 TOTAL: PLUS de 88.5 pts"

    # --- CAS SPÉCIAUX DU JOUR ---
    if set([home, away]) == set(["Zaika B", "Volynets Oleg"]):
        victoire = "✅ VICTOIRE: Volynets O. - Confiance 7/10 BON - H2H 7-3 + Zaika ne gagne que 28% à 2.63"
        handicap = "♿ HANDICAP: Volynets -1.5 sets"
        total = "🔢 TOTAL: MOINS de 82.5 pts"
    if set([home, away]) == set(["Bezpalyi Vadym", "Zvolinskyi Y"]):
        victoire = "✅ VICTOIRE: Bezpalyi V. - Confiance 6/10 MOYEN - Mais Zvolinskyi sur-performe à 2.10 (55% réel)"
        handicap = "♿ HANDICAP: Zvolinskyi +1.5 sets - VALUE"
        total = "🔢 TOTAL: PLUS de 82.5 pts"
    if set([home, away]) == set(["Kolar V", "Hofman D"]):
        victoire = "✅ VICTOIRE: Kolar V. - Confiance 9/10 TRES FORT - H2H 4-0, 4x 3-0"
        handicap = "♿ HANDICAP: Kolar -1.5 sets"
        total = "🔢 TOTAL: MOINS de 74.5 pts"
    if set([home, away]) == set(["Rudenko V", "Kasatkin V"]):
        victoire = "✅ VICTOIRE: Rudenko V. - Confiance 7/10 BON - H2H 6-2, 2x 3-0 récents"
        handicap = "♿ HANDICAP: Rudenko -1.5 sets"
        total = "🔢 TOTAL: MOINS de 82.5 pts"
    if set([home, away]) == set(["Pinkovskii P", "Martyukhin S"]):
        victoire = "✅ VICTOIRE: Martyukhin S. - Confiance 6/10 MOYEN - H2H 6-4 Pinkovskii mais 2 derniers pour Martyukhin"
        handicap = "♿ HANDICAP: Martyukhin -1.5 sets ou Pinkovskii +1.5 sets"
        total = "🔢 TOTAL: PLUS de 82.5 pts"
    if set([home, away]) == set(["Kuzyshyn Oleh", "Tiutiunnyk Maksym"]):
        total = "🔢 TOTAL: PLUS de 74.5 pts - Historique 90-112 pts"
        handicap = "♿ HANDICAP: Tiutiunnyk +2.5 pts"
    if set([home, away]) == set(["Zahradka Z", "Sochor M"]):
        handicap = "♿ HANDICAP: Zahradka +1.5 sets - Value, Sochor vient de perdre 0-3"
        total = "🔢 TOTAL: PLUS de 74.5 pts"

    return (
        f"🏓 {home} (#{rank_h} - {forme_h}) vs {away} (#{rank_a} - {forme_a})\n"
        f"{h2h_txt}{victoire}\n{score_prob}\n{handicap}\n{total}\n"
        f"━━━━━━━━━━━━━━\n\n"
    )

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Bot Prono V15 ✅\n\nEnvoie:\nZaika vs Volynets\nKolar vs Hofman\nRudenko vs Kasatkin")

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    if "vs" not in text.lower(): return
    lignes = [l.strip() for l in text.split("\n") if "vs" in l.lower()]
    await update.message.reply_text(f"J'analyse {len(lignes)} match(s)... 🏓")
    msg = f"🎯 PRONOS DU JOUR - {datetime.now(timezone.utc).strftime('%d/%m %H:%M')} UTC\n\n"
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
        if not application._initialized: await application.initialize()
        await application.process_update(update)
    loop.run_until_complete(handle())
    loop.close()
    return "ok"

@app.route("/", methods=["GET"])
def index(): return "Bot en ligne"

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", 10000)))
