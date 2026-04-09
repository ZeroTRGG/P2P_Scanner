#!/usr/bin/env python3
import logging
import os
from datetime import datetime

import requests
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(format="%(asctime)s - %(levelname)s - %(message)s", level=logging.INFO)
log = logging.getLogger(__name__)

TOKEN = os.getenv("TELEGRAM_TOKEN")
CHAT_ID = os.getenv("CHAT_ID")
THRESHOLD = float(os.getenv("SPREAD_THRESHOLD", "1.0"))
INTERVAL = int(os.getenv("SCAN_INTERVAL", "900"))

PAIRS = ["USDT", "BTC", "ETH"]
FIAT = "UAH"

BN_HEADERS = {
    "Content-Type": "application/json",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
}


def binance_price(asset, side):
    try:
        r = requests.post(
            "https://p2p.binance.com/bapi/c2c/v2/friendly/c2c/adv/search",
            json={"page": 1, "rows": 5, "payTypes": [], "asset": asset,
                  "tradeType": side, "fiat": FIAT, "publisherType": None, "merchantCheck": False},
            headers=BN_HEADERS, timeout=10,
        )
        ads = r.json().get("data", [])
        return float(ads[0]["adv"]["price"]) if ads else None
    except Exception as e:
        log.error(f"binance {asset} {side}: {e}")
        return None


def bybit_price(asset, side):
    try:
        r = requests.post(
            "https://api2.bybit.com/fiat/otc/item/online",
            json={"tokenId": asset, "currencyId": FIAT, "payment": "0",
                  "side": side, "size": "10", "page": "1", "amount": ""},
            timeout=10,
        )
        items = r.json().get("result", {}).get("items", [])
        return float(items[0]["price"]) if items else None
    except Exception as e:
        log.error(f"bybit {asset} {side}: {e}")
        return None


def spread(buy, sell):
    return (sell - buy) / buy * 100


def fmt(price):
    return f"{price:,.2f}" if price < 100_000 else f"{price:,.0f}"


async def scan():
    out = []
    for asset in PAIRS:
        buy = binance_price(asset, "BUY")
        sell = binance_price(asset, "SELL")
        if buy and sell:
            s = spread(buy, sell)
            log.info(f"binance {asset}: {s:.2f}%")
            if s >= THRESHOLD:
                out.append(f"🟡 *Binance* `{asset}/{FIAT}`\n  Buy: `{fmt(buy)}` → Sell: `{fmt(sell)}`\n  Spread: *{s:.2f}%*")

        buy = bybit_price(asset, "1")
        sell = bybit_price(asset, "0")
        if buy and sell:
            s = spread(buy, sell)
            log.info(f"bybit {asset}: {s:.2f}%")
            if s >= THRESHOLD:
                out.append(f"🔵 *Bybit* `{asset}/{FIAT}`\n  Buy: `{fmt(buy)}` → Sell: `{fmt(sell)}`\n  Spread: *{s:.2f}%*")

    return out


async def job_scan(ctx: ContextTypes.DEFAULT_TYPE):
    hits = await scan()
    now = datetime.now().strftime("%d.%m %H:%M")
    if hits:
        await ctx.bot.send_message(CHAT_ID, f"🚨 *P2P Alert* \\[{now}\\]\n\n" + "\n\n".join(hits), parse_mode="Markdown")
    else:
        log.info(f"[{now}] nothing above {THRESHOLD}%")


async def cmd_start(upd: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await upd.message.reply_text(
        f"*P2P Spread Bot*\n\nBinance + Bybit | {', '.join(PAIRS)}/{FIAT}\n"
        f"threshold: {THRESHOLD}% | every {INTERVAL // 60}min\n\n/scan /status",
        parse_mode="Markdown",
    )


async def cmd_scan(upd: Update, ctx: ContextTypes.DEFAULT_TYPE):
    m = await upd.message.reply_text("scanning...")
    hits = await scan()
    now = datetime.now().strftime("%d.%m %H:%M")
    text = f"🚨 *P2P Alert* \\[{now}\\]\n\n" + "\n\n".join(hits) if hits else f"nothing above {THRESHOLD}% \\[{now}\\]"
    await m.edit_text(text, parse_mode="Markdown")


async def cmd_status(upd: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await upd.message.reply_text(
        f"running | threshold: {THRESHOLD}% | interval: {INTERVAL // 60}min | jobs: {len(ctx.job_queue.jobs())}",
    )


def main():
    assert TOKEN, "TELEGRAM_TOKEN not set"
    assert CHAT_ID, "CHAT_ID not set"

    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("scan", cmd_scan))
    app.add_handler(CommandHandler("status", cmd_status))
    app.job_queue.run_repeating(job_scan, interval=INTERVAL, first=10)

    log.info(f"started, threshold={THRESHOLD}% interval={INTERVAL}s")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
