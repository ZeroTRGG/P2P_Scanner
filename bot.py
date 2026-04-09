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
AMOUNT = float(os.getenv("AMOUNT", "0"))

PAIRS = ["USDT", "BTC", "ETH"]
FIAT = "UAH"

BN_HEADERS = {
    "Content-Type": "application/json",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
}


def binance_price(asset, side):
    try:
        payload = {
            "page": 1, "rows": 20, "payTypes": [], "asset": asset,
            "tradeType": side, "fiat": FIAT, "publisherType": None, "merchantCheck": False,
        }
        if AMOUNT > 0:
            payload["transAmount"] = str(AMOUNT)

        ads = requests.post(
            "https://p2p.binance.com/bapi/c2c/v2/friendly/c2c/adv/search",
            json=payload, headers=BN_HEADERS, timeout=10,
        ).json().get("data", [])

        for ad in ads:
            if AMOUNT > 0:
                mn = float(ad["adv"]["minSingleTransAmount"])
                mx = float(ad["adv"]["dynamicMaxSingleTransAmount"])
                if not (mn <= AMOUNT <= mx):
                    continue
            return float(ad["adv"]["price"])
    except Exception as e:
        log.error(f"binance {asset} {side}: {e}")
    return None


def bybit_price(asset, side):
    try:
        items = requests.post(
            "https://api2.bybit.com/fiat/otc/item/online",
            json={"tokenId": asset, "currencyId": FIAT, "payment": "0",
                  "side": side, "size": "20", "page": "1", "amount": str(AMOUNT) if AMOUNT > 0 else ""},
            timeout=10,
        ).json().get("result", {}).get("items", [])

        for item in items:
            if AMOUNT > 0:
                mn = float(item["minAmount"])
                mx = float(item["maxAmount"])
                if not (mn <= AMOUNT <= mx):
                    continue
            return float(item["price"])
    except Exception as e:
        log.error(f"bybit {asset} {side}: {e}")
    return None


def spread(buy, sell):
    return (sell - buy) / buy * 100


def fmt(price):
    return f"{price:,.2f}" if price < 100_000 else f"{price:,.0f}"


async def scan():
    out = []
    amount_tag = f" for {fmt(AMOUNT)} {FIAT}" if AMOUNT > 0 else ""
    for asset in PAIRS:
        buy = binance_price(asset, "BUY")
        sell = binance_price(asset, "SELL")
        if buy and sell:
            s = spread(buy, sell)
            log.info(f"binance {asset}: {s:.2f}%")
            if s >= THRESHOLD:
                out.append(f"🟡 *Binance* `{asset}/{FIAT}`{amount_tag}\n  Buy: `{fmt(buy)}` → Sell: `{fmt(sell)}`\n  Spread: *{s:.2f}%*")

        buy = bybit_price(asset, "1")
        sell = bybit_price(asset, "0")
        if buy and sell:
            s = spread(buy, sell)
            log.info(f"bybit {asset}: {s:.2f}%")
            if s >= THRESHOLD:
                out.append(f"🔵 *Bybit* `{asset}/{FIAT}`{amount_tag}\n  Buy: `{fmt(buy)}` → Sell: `{fmt(sell)}`\n  Spread: *{s:.2f}%*")

    return out


async def job_scan(ctx: ContextTypes.DEFAULT_TYPE):
    hits = await scan()
    now = datetime.now().strftime("%d.%m %H:%M")
    if hits:
        await ctx.bot.send_message(CHAT_ID, f"🚨 *P2P Alert* \\[{now}\\]\n\n" + "\n\n".join(hits), parse_mode="Markdown")
    else:
        log.info(f"[{now}] nothing above {THRESHOLD}%")


async def cmd_start(upd: Update, ctx: ContextTypes.DEFAULT_TYPE):
    amt = f"{fmt(AMOUNT)} {FIAT}" if AMOUNT > 0 else "not set"
    await upd.message.reply_text(
        f"*P2P Spread Bot*\n\nBinance + Bybit | {', '.join(PAIRS)}/{FIAT}\n"
        f"threshold: {THRESHOLD}% | every {INTERVAL // 60}min | amount: {amt}\n\n"
        f"/scan /status /setamount <value>",
        parse_mode="Markdown",
    )


async def cmd_scan(upd: Update, ctx: ContextTypes.DEFAULT_TYPE):
    m = await upd.message.reply_text("scanning...")
    hits = await scan()
    now = datetime.now().strftime("%d.%m %H:%M")
    text = f"🚨 *P2P Alert* \\[{now}\\]\n\n" + "\n\n".join(hits) if hits else f"nothing above {THRESHOLD}% \\[{now}\\]"
    await m.edit_text(text, parse_mode="Markdown")


async def cmd_status(upd: Update, ctx: ContextTypes.DEFAULT_TYPE):
    amt = f"{fmt(AMOUNT)} {FIAT}" if AMOUNT > 0 else "not set"
    await upd.message.reply_text(
        f"running | threshold: {THRESHOLD}% | interval: {INTERVAL // 60}min | amount: {amt} | jobs: {len(ctx.job_queue.jobs())}",
    )


async def cmd_setamount(upd: Update, ctx: ContextTypes.DEFAULT_TYPE):
    global AMOUNT
    try:
        AMOUNT = float(ctx.args[0])
        await upd.message.reply_text(f"amount set to {fmt(AMOUNT)} {FIAT}")
    except (IndexError, ValueError):
        await upd.message.reply_text("usage: /setamount 10000")


def main():
    import asyncio
    asyncio.set_event_loop(asyncio.new_event_loop())

    assert TOKEN, "TELEGRAM_TOKEN not set"
    assert CHAT_ID, "CHAT_ID not set"

    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("scan", cmd_scan))
    app.add_handler(CommandHandler("status", cmd_status))
    app.add_handler(CommandHandler("setamount", cmd_setamount))
    app.job_queue.run_repeating(job_scan, interval=INTERVAL, first=10)

    log.info(f"started, threshold={THRESHOLD}% interval={INTERVAL}s amount={AMOUNT}")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
