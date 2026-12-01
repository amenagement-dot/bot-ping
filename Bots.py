import os
import asyncio
import threading
from flask import Flask
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes

TOKEN = os.environ.get("TOKEN")
app = Flask(__name__)

@app.route('/')
def home():
    return "Bot is running V5!"

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "👋 Bot Pronostic V5 - H2H\n\n"
        "/prono Neterda 1.65 vs Vidourek 2.134 total 74.5 h2h 2-1\n"
        "h2h = victoires du Joueur 1 sur les 3 derniers face-à-face\n"
        "Ex: h2h 2-1 = J1 a gagné 2, J2 a gagné 1\n"
        "Si tu ne mets pas h2h, je calcule juste avec les cotes."
    )

def analyse_un_match(ligne):
    ligne_origine = ligne
    ligne = ligne.replace("/prono", "").replace("/pronos", "").strip()
    total_val = None
    set1_val = None
    h2h1 = None
    h2h2 = None
    low = ligne.lower()

    # H2H
    if "h2h" in low:
        try:
            after = low.split("h2h")[1].strip().split()[0].replace(",", "-")
            a, b = after.split("-")
            h2h1, h2h2 = int(a), int(b)
            ligne = ligne[:ligne.lower().find("h2h")].strip()
            low = ligne.lower()
        except:
            pass
    # SET1
    if "set1" in low:
        try:
            after = low.split("set1")[1].strip().split()[0].replace(",", ".")
            set1_val = float(after)
            ligne = ligne[:ligne.lower().find("set1")].strip()
            low = ligne.lower()
        except:
            pass
    # TOTAL
    if "total" in low:
        try:
            after_total = low.split("total")[1].strip().split()[0].replace(",", ".")
            total_val = float(after_total)
            ligne = ligne[:low.find("total")].strip()
        except:
            pass

    ligne = ligne.replace(",", ".")
    if " vs " not in ligne.lower():
        return None
    partie1, partie2 = ligne.lower().split(" vs ", 1)
    p1 = partie1.strip().split()
    p2 = partie2.strip().split()
    cote1 = float(p1[-1]); cote2 = float(p2[-1])
    nom1 = " ".join(p1[:-1]).title()
    nom2 = " ".join(p2[:-1]).title()

    prob1 = (1/cote1) / ((1/cote1)+(1/cote2)) * 100
    prob2 = 100 - prob1

    # --- AJUSTEMENT H2H (3 derniers) ---
    bonus_txt = ""
    if h2h1 is not None:
        # Si un joueur mène 3-0 ou 2-1, on booste sa proba de 7% / 4%
        if h2h1 == 3 and h2h2 == 0:
            prob1 += 7; prob2 -= 7
            bonus_txt = f"\n📈 H2H 3-0 pour {nom1} : forme forte"
        elif h2h2 == 3 and h2h1 == 0:
            prob2 += 7; prob1 -= 7
            bonus_txt = f"\n📈 H2H 0-3 pour {nom1} : {nom2} domine"
        elif h2h1 == 2 and h2h2 == 1:
            prob1 += 4; prob2 -= 4
            bonus_txt = f"\n📈 H2H 2-1 pour {nom1}"
        elif h2h2 == 2 and h2h1 == 1:
            prob2 += 4; prob1 -= 4
            bonus_txt = f"\n📈 H2H 1-2 pour {nom1} : {nom2} mène"

    if cote1 < cote2:
        fav_nom, fav_cote, fav_prob = nom1, cote1, prob1
    else:
        fav_nom, fav_cote, fav_prob = nom2, cote2, prob2

    # --- HANDICAP + TOTAL (V4) ---
    if fav_cote < 1.50:
        handicap = f"{fav_nom} -2.5"; confiance = "Haute"
        total_prono = f"Moins de {total_val}" if total_val else ""
        set1_prono = f"Moins de {set1_val}" if set1_val else ""
    elif fav_cote < 1.65:
        handicap = f"{fav_nom} -2.5"; confiance = "Moyenne"
        total_prono = f"Moins de {total_val + 1}" if total_val else ""
        set1_prono = f"Moins de {set1_val + 1}" if set1_val else ""
    elif fav_cote < 1.80:
        handicap = f"{fav_nom} -1.5"; confiance = "Moyenne"
        total_prono = f"Plus de {total_val}" if total_val else ""
        set1_prono = f"Plus de {set1_val}" if set1_val else ""
    elif fav_cote < 1.90:
        handicap = f"{fav_nom} -0.5"; confiance = "Faible"
        total_prono = f"Plus de {total_val}" if total_val else ""
        set1_prono = f"Plus de {set1_val}" if set1_val else ""
    else:
        handicap = "Aucun"; confiance = "Très faible"
        total_prono = "Éviter"; set1_prono = "Éviter"

    # --- 50/50 ---
    if abs(cote1 - cote2) < 0.12 and h2h1 is None:
        txt = f"🏓 {nom1} ({cote1}) vs {nom2} ({cote2})\n⚠️ ÉVITER - 50/50\n{nom1}: {prob1:.0f}% - {nom2}: {prob2:.0f}%\n🎯 Handicap: Aucun"
        if total_val: txt += f"\n📊 Total Match: Plus de {total_val}"
        if set1_val: txt += f"\n📊 Total 1er Set: Plus de {set1_val}"
        return txt + f"\nConfiance: Très faible"

    # Si H2H casse le 50/50, on donne un vainqueur
    if abs(cote1 - cote2) < 0.12 and h2h1 is not None:
        confiance = "Faible (H2H)"

    txt = f"🏓 {nom1} ({cote1}) vs {nom2} ({cote2})\n✅ Vainqueur: {fav_nom} ({fav_cote}) - {fav_prob:.0f}%\n🎯 Handicap: {handicap}\nConfiance: {confiance}"
    if total_val: txt += f"\n📊 Total Match: {total_prono}"
    if set1_val: txt += f"\n📊 Total 1er Set: {set1_prono}"
    if bonus_txt: txt += bonus_txt
    return txt

async def prono_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    full_text = update.message.text or ""
    if full_text.startswith("/prono"):
        full_text = full_text.split(" ", 1)[1] if " " in full_text else ""
    lignes = [l.strip() for l in full_text.split("\n") if l.strip()]
    if not lignes:
        await update.message.reply_text("❌ Tape:\n/prono Neterda 1.65 vs Vidourek 2.134 total 74.5 h2h 2-1")
        return
    resultats = []
    for ligne in lignes:
        try:
            r = analyse_un_match(ligne)
            if r: resultats.append(r)
        except:
            resultats.append(f"❌ Erreur sur: {ligne}")
    await update.message.reply_text("\n\n".join(resultats))

def run_flask():
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)

if __name__ == "__main__":
    threading.Thread(target=run_flask, daemon=True).start()
    asyncio.set_event_loop(asyncio.new_event_loop())
    application = ApplicationBuilder().token(TOKEN).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("prono", prono_cmd))
    application.add_handler(CommandHandler("pronos", prono_cmd))
    application.run_polling()
