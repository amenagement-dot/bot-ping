import os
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
    param = "-n" if platform.system().lower() == "windows" else "-c"
    try:
        result = subprocess.run(["ping", param, "4", host], capture_output=True, text=True, timeout=15)
        output = result.stdout
        times = re.findall(r'time[=<]([\d\.]+)', output)
        if times:
            avg = sum(float(t) for t in times) / len(times)
            return f"✅ Ping {host}\nMoyenne: {avg:.1f} ms\nRéponses: {len(times)}/4"
        else:
            return f"❌ {host} ne répond pas\n{output[:500]}"
    except Exception as e:
        return f"❌ Erreur: {e}"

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

def run_bot():
    application = ApplicationBuilder().token(TOKEN).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("ping", ping_cmd))
    application.run_polling()

if __name__ == "__main__":
    threading.Thread(target=run_bot, daemon=True).start()
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
