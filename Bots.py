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
    return "Bot is running!"

def ping_host(host):
    import socket, time
    host = host.replace("http://", "").replace("https://", "").split("/")[0].split(":")[0]
    try:
        ip = socket.gethostbyname(host)
    except:
        return f"❌ {host} introuvable"
    times = []
    for i in range(4):
        try:
            start_t = time.time()
            s = socket.create_connection((ip, 80), timeout=3)
            s.close()
            times.append((time.time() - start_t) * 1000)
        except:
            try:
                start_t = time.time()
                s = socket.create_connection((ip, 443), timeout=3)
                s.close()
                times.append((time.time() - start_t) * 1000)
            except:
                pass
    if times:
        avg = sum(times) / len(times)
        return f"✅ Ping {host} ({ip})\nMoyenne: {avg:.1f} ms\nReponses: {len(times)}/4"
    else:
        return f"❌ {host} ne repond pas"

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "👋 Bot Pronostic V4 en ligne.\n\n"
        "/ping 8.8.8.8\n"
        "/prono Benak 1.81 vs Vorisek 1.89 total 75.5 set1 18.5\n"
        "Tu peux mettre plusieurs lignes d'un coup"
    )

async def ping_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Usage: /ping 8.8.8.8")
        return
    host = context.args[0]
    await update.message.reply_text(f"⏳ Ping de {host}...")
    await update.message.reply_text(ping_host(host))

def analyse_un_match(ligne):
    ligne = ligne.replace("/prono", "").replace("/pronos", "").strip()
    total_val = None
    set1_val = None

    # On extrait set1 si présent : "set1 18.5" ou "s1 18.5"
    low = ligne.lower()
    if "set1" in low:
        try:
            after = low.split("set1")[1].strip().split()[0].replace(",", ".")
            set1_val = float(after)
            ligne = ligne[:ligne.lower().find("set1")].strip()
        except:
            pass
    if "total" in ligne.lower():
        try:
            after_total = ligne.lower().split("total")[1].strip().split()[0].replace(",", ".")
            total_val = float(after_total)
            ligne = ligne[:ligne.lower().find("total")].strip()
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

    if cote1 < cote2:
        fav_nom, fav_cote, fav_prob = nom1, cote1, prob1
    else:
        fav_nom, fav_cote, fav_prob = nom2, cote2, prob2

    # Handicap + Total Match + Total 1er Set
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

    if abs(cote1 - cote2) < 0.12:
        txt = f"🏓 {nom1} ({cote1}) vs {nom2} ({cote2})\n⚠️ ÉVITER - 50/50\n{nom1}: {prob1:.0f}% - {nom2}: {prob2:.0f}%\n🎯 Handicap: Aucun"
        if total_val: txt += f"\n📊 Total Match: Plus de {total_val}"
        if set1_val: txt += f"\n📊 Total 1er Set: Plus de {set1_val} (set serré)"
        return txt + f"\nConfiance: Très faible"

    txt = f"🏓 {nom1} ({cote1}) vs {nom2} ({cote2})\n✅ Vainqueur: {fav_nom} ({fav_cote}) - {fav_prob:.0f}%\n🎯 Handicap: {handicap}\nConfiance: {confiance}"
    if total_val: txt += f"\n📊 Total Match: {total_prono}"
    if set1_val: txt += f"\n📊 Total 1er Set: {set1_prono}"
    return txt

async def prono_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    full_text = update.message.text or ""
    if full_text.startswith("/prono"):
        full_text = full_text.split(" ", 1)[1] if " " in full_text else ""
    lignes = [l.strip() for l in full_text.split("\n") if l.strip()]
    if not lignes:
        await update.message.reply_text("❌ Tape:\n/prono Benak 1.81 vs Vorisek 1.89 total 75.5 set1 18.5")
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
    application.add_handler(CommandHandler("ping", ping_cmd))
    application.add_handler(CommandHandler("prono", prono_cmd))
    application.add_handler(CommandHandler("pronos", prono_cmd))
    application.run_polling()
