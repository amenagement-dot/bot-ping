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
    await update.message.reply_text("👋 Salut ! Bot Ping en ligne.\n\nCommandes:\n/ping 8.8.8.8 - Tester un ping\n/ping google.com")

async def ping_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Usage: /ping 8.8.8.8 ou /ping google.com")
        return
    host = context.args[0]
    await update.message.reply_text(f"⏳ Ping de {host}...")
    res = ping_host(host)
    await update.message.reply_text(res)

def run_flask():
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)

if __name__ == "__main__":
    threading.Thread(target=run_flask, daemon=True).start()
    asyncio.set_event_loop(asyncio.new_event_loop())
    application = ApplicationBuilder().token(TOKEN).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("ping", ping_cmd))
    application.run_polling()
