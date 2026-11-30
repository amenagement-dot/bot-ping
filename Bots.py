import os
import asyncio
import threading
import subprocess
import platform
import re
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
    # Enleve http:// si l'utilisateur le met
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
    await update.message.reply_text("👋 Salut ! Bot Ping en ligne.\n\nCommandes:\n/ping 8.8.8.8 - Tester un ping\n/pronos - Pronostics du jour")

async def ping_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Usage: /ping 8.8.8.8 ou /ping google.com")
        return
    host = context.args[0]
    await update.message.reply_text(f"⏳ Ping de {host}...")
    res = ping_host(host)
    await update.message.reply_text(res)

async def pronos_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🏓 PRONOSTICS DU 30.11 - 14h40\n\n"
        "1️⃣ Oleh Danilov vs Vasily Rudenko\n"
        "✅ Prono: Danilov V1 (1.57)\n"
        "🎯 Handicap: Danilov -6.5 pts\n"
        "Confiance: Moyenne\n\n"
        "2️⃣ Oleg Orlov vs Vladimir Nemashkalo\n"
        "⚠️ Prono: ÉVITER - 50/50 (1.85 / 1.85)\n"
        "🎯 Handicap: Aucun, match trop serré\n"
        "Confiance: Très faible\n\n"
        "3️⃣ Manuel Almeida vs Diego Arcos Canete\n"
        "✅ Prono: Arcos Canete V2 (1.71)\n"
        "🎯 Handicap: Arcos Canete -4.5 pts\n"
        "Confiance: Moyenne\n\n"
        "4️⃣ Jan Pribyl vs Dalibor Velky Jr.\n"
        "✅ Prono: Pribyl V1 (1.68)\n"
        "🎯 Handicap: Pribyl -5.5 pts\n"
        "Confiance: Moyenne\n\n"
        "5️⃣ Filip Theodor vs Tomas Ogrocki\n"
        "✅ Prono: Theodor V1 (1.48) - LE PLUS SÛR\n"
        "🎯 Handicap: Theodor -8.5 pts\n"
        "Confiance: Haute\n\n"
        "6️⃣ Bartlomiej Molka vs Jakub Chojnacki\n"
        "✅ Prono: Molka V1 (1.69)\n"
        "🎯 Handicap: Molka -5.5 pts\n"
        "Confiance: Moyenne\n\n"
        "🎯 Combiné prudent:\n"
        "Theodor + Danilov + Molka = ~3.92\n"
        "🎯 Combiné Handicap:\n"
        "Theodor -8.5 + Molka -5.5"
    )

def run_flask():
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)

if __name__ == "__main__":
    threading.Thread(target=run_flask, daemon=True).start()
    asyncio.set_event_loop(asyncio.new_event_loop())
    application = ApplicationBuilder().token(TOKEN).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("ping", ping_cmd))
    application.add_handler(CommandHandler("pronos", pronos_cmd))
    application.run_polling()
