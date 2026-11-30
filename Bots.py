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
        "👋 Salut ! Bot Pronostic Intelligent en ligne.\n\n"
        "Commandes:\n"
        "/ping 8.8.8.8 - Tester un ping\n"
        "/prono Danilov 1.57 vs Rudenko 2.28 - Pronostic auto\n"
        "Exemple: /prono Theodor 1.48 vs Ogrocki 2.55"
    )

async def ping_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Usage: /ping 8.8.8.8 ou /ping google.com")
        return
    host = context.args[0]
    await update.message.reply_text(f"⏳ Ping de {host}...")
    res = ping_host(host)
    await update.message.reply_text(res)

def calcul_handicap(cote_fav):
    if cote_fav < 1.50:
        return "-8.5 pts", "Haute"
    elif cote_fav < 1.60:
        return "-6.5 pts", "Moyenne"
    elif cote_fav < 1.70:
        return "-5.5 pts", "Moyenne"
    elif cote_fav < 1.80:
        return "-4.5 pts", "Moyenne"
    elif cote_fav < 1.90:
        return "-3.5 pts", "Faible"
    else:
        return "Aucun", "Très faible"

async def prono_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # On récupère tout le texte après /prono
    text = " ".join(context.args)
    if "vs" not in text.lower():
        await update.message.reply_text(
            "❌ Format pas bon.\n"
            "Utilise:\n"
            "/prono Danilov 1.57 vs Rudenko 2.28"
        )
        return
    try:
        partie1, partie2 = text.lower().split("vs")
        # Partie 1: "danilov 1.57" -> nom = tout sauf dernier mot, cote = dernier mot
        p1_mots = partie1.strip().split()
        p2_mots = partie2.strip().split()
        cote1 = float(p1_mots[-1].replace(",", "."))
        cote2 = float(p2_mots[-1].replace(",", "."))
        nom1 = " ".join(p1_mots[:-1]).title()
        nom2 = " ".join(p2_mots[:-1]).title()

        # Calcul des probas
        prob1_brut = 1 / cote1
        prob2_brut = 1 / cote2
        total = prob1_brut + prob2_brut
        prob1 = prob1_brut / total * 100
        prob2 = prob2_brut / total * 100

        # Qui est favori ?
        if cote1 < cote2:
            fav_nom, fav_cote, fav_prob = nom1, cote1, prob1
            out_nom, out_cote = nom2, cote2
        else:
            fav_nom, fav_cote, fav_prob = nom2, cote2, prob2
            out_nom, out_cote = nom1, cote1

        handicap, confiance = calcul_handicap(fav_cote)

        # Si match trop serré
        if abs(cote1 - cote2) < 0.15:
            await update.message.reply_text(
                f"🏓 {nom1} ({cote1}) vs {nom2} ({cote2})\n\n"
                f"⚠️ Prono: ÉVITER - 50/50\n"
                f"{nom1}: {prob1:.0f}% - {nom2}: {prob2:.0f}%\n"
                f"🎯 Handicap: Aucun, trop serré\n"
                f"Confiance: Très faible"
            )
            return

        await update.message.reply_text(
            f"🏓 {nom1} ({cote1}) vs {nom2} ({cote2})\n\n"
            f"✅ Prono: {fav_nom} gagne (cote {fav_cote})\n"
            f"📊 Probabilité: {fav_prob:.0f}% vs {100-fav_prob:.0f}%\n"
            f"🎯 Handicap: {fav_nom} {handicap}\n"
            f"Confiance: {confiance}\n\n"
            f"💡 Le bot a calculé ça tout seul à partir des cotes."
        )
    except Exception as e:
        await update.message.reply_text("❌ Erreur. Exemple:\n/prono Danilov 1.57 vs Rudenko 2.28")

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
    application.run_polling()
