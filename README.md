# TradingView alerts to BTC, ETH, gold and forex orders

A small Python bot that turns a TradingView alert into an order on [XStable](https://www.xstable.ai/trade?ref=198791&utm_source=github&utm_medium=shelf), a perpetual exchange on Solana with BTC, ETH, XRP, gold, silver, EUR/USD, GBP/USD and the Nasdaq.

- Two files, standard library only. No `pip install`.
- Prints the order by default. Nothing is sent until you add `--live`.
- Every entry carries a stop loss.
- A repeated alert does not open a second position.

## Try it without an account

```bash
export WEBHOOK_TOKEN=$(openssl rand -hex 16)
python3 webhook.py
```

In another terminal, with the same `WEBHOOK_TOKEN`:

```bash
curl -s localhost:8080 -d "{\"token\":\"$WEBHOOK_TOKEN\",\"id\":\"1\",\"symbol\":\"XAU/USD\",\"action\":\"long\",\"quantity\":1}"
```

You get back the exact order it would send, with the stop worked out from the live gold price.

### BTC and ETH

Name the symbols you want when you start it. Sizes are in coins, so set the largest order you would accept:

```bash
python3 webhook.py --symbols BTC/USD,ETH/USD --max-quantity 0.1
```

```bash
curl -s localhost:8080 -d "{\"token\":\"$WEBHOOK_TOKEN\",\"id\":\"2\",\"symbol\":\"BTC/USD\",\"action\":\"short\",\"quantity\":0.01}"
```

## Connect TradingView

TradingView needs a public HTTPS address on port 443. Put a tunnel or reverse proxy in front of port 8080, then paste that URL into the alert's Webhook URL field. Webhooks depend on your TradingView plan.

Alert message for a Pine strategy:

```json
{"token":"YOUR_WEBHOOK_TOKEN","id":"{{timenow}}","symbol":"XAU/USD","action":"long","quantity":1}
```

`action` is `long`, `short` or `close`. `close` closes every open position in that symbol, including ones you opened by hand.

## Send orders

1. [Open an account](https://www.xstable.ai/trade?ref=198791&utm_source=github&utm_medium=shelf) (referral link) and switch to Demo in the top bar.
2. Create an API key there with read and trade permission. Add your server's IP to the key's whitelist.
3. Run it:

```bash
export XSTABLE_API_KEY=... XSTABLE_API_SECRET=...
python3 webhook.py --live
```

Demo and real accounts use the same address, and the key decides which one you trade. The balance response does not tell you which it is, so check in the web app before you use `--live`.

| Option | Default | Meaning |
|---|---|---|
| `--symbols` | `XAU/USD` | Symbols an alert may trade |
| `--leverage` | `20` | Must be on the symbol's list, see `/api/v1/markets`. GBP/USD currently takes 500 only |
| `--stop-pct` | `1.0` | Stop distance from the current price, in percent |
| `--max-quantity` | `1` | Largest single order in base units. Gold is in ounces |
| `--max-positions` | `1` | Open positions allowed per symbol |

## Use the client in your own bot

```python
from xstable import Client
c = Client()
print(c.price("XAU/USD"))
print(c.markets()["EUR/USD"]["leverageRange"])
```

Already have a bot? See [connect your own bot](docs/connect-your-bot.md). Sizing a gold trade first? Use the [lot size and liquidation calculator](https://vilitekss.github.io/tradingview-gold-forex-bot/). There are pages for [silver](https://vilitekss.github.io/tradingview-gold-forex-bot/silver-calculator.html), the [Nasdaq 100](https://vilitekss.github.io/tradingview-gold-forex-bot/nasdaq-calculator.html), [Bitcoin](https://vilitekss.github.io/tradingview-gold-forex-bot/btc-perp-calculator.html) and [EUR/USD](https://vilitekss.github.io/tradingview-gold-forex-bot/eurusd-calculator.html) too. [Backtest results](https://vilitekss.github.io/tradingview-gold-forex-bot/backtest-results.html) shows how four simple rules did against holding.

Full reference: [API docs](https://www.xstable.ai/api/docs). Tests: `python3 -m unittest discover tests`.

## Before you risk money

One ounce of gold at 20x is a real position, and a stop can fill worse than its price when the market gaps. If an API key leaks, stop the bot, delete the key, then create a new one with an IP whitelist. Perpetuals are not available everywhere, so check the rules where you live. This is example code, not advice.

MIT licensed.
