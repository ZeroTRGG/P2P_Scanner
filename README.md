# P2P Scanner

Telegram bot that monitors P2P spread on **Binance** and **Bybit** and alerts you when there's an opportunity worth acting on.

---

## What it does

Scans buy/sell P2P ads every 15 minutes across both exchanges for USDT, BTC, and ETH against UAH. If the spread between the best buy and best sell price exceeds **1%**, you get a Telegram message with the exact numbers.

```
🟡 Binance  USDT/UAH
   Buy: 41.20 → Sell: 41.80
   Spread: 1.46%

🔵 Bybit  USDT/UAH
   Buy: 41.10 → Sell: 41.75
   Spread: 1.58%
```

Spread is calculated as `(sell - buy) / buy * 100`.

---

## Setup

**1. Clone & install**

```bash
git clone https://github.com/vborysenko/P2P_Scanner.git
cd P2P_Scanner
pip install -r requirements.txt
```

**2. Create your bot**

Open [@BotFather](https://t.me/BotFather) on Telegram, send `/newbot`, copy the token.

To get your chat ID — start the bot, then open:
```
https://api.telegram.org/bot<YOUR_TOKEN>/getUpdates
```

**3. Configure**

```bash
cp .env.example .env
```

```env
TELEGRAM_TOKEN=your_token_here
CHAT_ID=your_chat_id_here
SPREAD_THRESHOLD=1.0   # alert if spread >= this value (%)
SCAN_INTERVAL=900      # seconds between scans
```

**4. Run**

```bash
python bot.py
```

---

## Commands

| Command | Description |
|---|---|
| `/start` | Show bot info |
| `/scan` | Trigger a scan right now |
| `/status` | Check if the bot is alive |

---

## Requirements

- Python 3.10+
- Binance / Bybit accounts not required — reads public P2P data
