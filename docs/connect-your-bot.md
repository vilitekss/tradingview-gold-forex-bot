# Connect your own bot

`xstable.py` is one file with no dependencies. Copy it next to your bot and call it wherever your bot already places orders.

## 1. Read prices, no account needed

```python
from xstable import Client
c = Client()
print(c.price("BTC/USD"), c.markets()["BTC/USD"]["leverageRange"])
```

## 2. Build an order and look at it

```python
from xstable import Client, market_order
c = Client()
s = "BTC/USD"
order = market_order(c.markets()[s], "long", "0.01", 20, c.price(s), 1.0, "mybot-1")
print(order)
```

This checks the size, step and leverage against the live limits and adds a stop loss 1% away. It sends nothing.

## 3. Send it from a demo account

1. [Open an account](https://www.xstable.ai/trade?ref=198791&utm_source=guide&utm_medium=shelf) (referral link) and switch to Demo in the top bar.
2. Create an API key there with read and trade permission.
3. Pass the key and place the order you printed in step 2:

```python
import os
c = Client(os.environ["XSTABLE_API_KEY"], os.environ["XSTABLE_API_SECRET"])
print(c.place(order))
```

Give every signal its own `clientOrderId`. If your bot retries the same one, the exchange ignores the repeat for 7 days.

Demo and real accounts share one address, and the key decides which one you trade. Check in the web app before you switch keys.

Leveraged trading can lose your capital. Perpetuals are not available everywhere, so check the rules where you live. This is example code, not advice.
