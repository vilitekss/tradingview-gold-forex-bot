"""Minimal XStable REST client. Python 3.9+, standard library only."""
import hashlib
import hmac
import json
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from decimal import Decimal

BASE_URL = "https://api.xstable.ai"


class ApiError(Exception):
    def __init__(self, status, body):
        super().__init__(f"HTTP {status}: {body}")
        self.status, self.body = status, body


def canonical_query(params):
    q = lambda v: urllib.parse.quote(str(v), safe="~")
    return "&".join(f"{q(k)}={q(v)}" for k, v in sorted((params or {}).items()))


def sign(secret, method, path, query, body, timestamp, nonce):
    digest = hashlib.sha256(body.encode()).hexdigest()
    text = "\n".join([method, path, query, digest, timestamp, nonce])
    return hmac.new(secret.encode(), text.encode(), hashlib.sha256).hexdigest()


class Client:
    def __init__(self, key=None, secret=None, base_url=BASE_URL, timeout=15):
        self.key, self.secret, self.base_url, self.timeout = key, secret, base_url, timeout

    def request(self, method, path, params=None, body=None, private=True):
        query = canonical_query(params)
        raw = json.dumps(body, separators=(",", ":")) if body is not None else ""
        headers = {"Content-Type": "application/json"} if raw else {}
        if private:
            if not (self.key and self.secret):
                raise ValueError("Set XSTABLE_API_KEY and XSTABLE_API_SECRET first")
            ts, nonce = str(int(time.time() * 1000)), str(uuid.uuid4())
            headers.update({
                "X-XSTABLE-API-KEY": self.key,
                "X-XSTABLE-TIMESTAMP": ts,
                "X-XSTABLE-NONCE": nonce,
                "X-XSTABLE-SIGNATURE": sign(self.secret, method, path, query, raw, ts, nonce),
            })
        url = self.base_url + path + (f"?{query}" if query else "")
        req = urllib.request.Request(url, data=raw.encode() or None, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                return json.loads(r.read())["data"]
        except urllib.error.HTTPError as e:
            raise ApiError(e.code, e.read().decode(errors="replace")[:500]) from None

    # public
    def markets(self):
        return {m["symbol"]: m for m in self.request("GET", "/api/v1/markets", private=False)["symbols"]}

    def price(self, symbol):
        return Decimal(self.request("GET", "/api/v1/ticker", {"symbol": symbol}, private=False)["price"])

    # private
    def balance(self):
        return self.request("GET", "/api/v1/account/balance")

    def positions(self, symbol=None):
        return [p for p in self.request("GET", "/api/v1/positions") if symbol in (None, p["symbol"])]

    def place(self, order):
        return self.request("POST", "/api/v1/orders", body=order)

    def close(self, position_id):
        return self.request("POST", "/api/v1/positions/close", body={"positionId": position_id})


def market_order(market, side, quantity, leverage, price, stop_pct, client_order_id):
    """Build a market order with a stop loss, checked against the symbol's own limits."""
    qty = Decimal(str(quantity))
    step = Decimal(next(f["stepSize"] for f in market["filters"] if f["filterType"] == "lot_size"))
    lo, hi = Decimal(market["minOrderQuantity"]), Decimal(market["maxOrderQuantity"])
    if side not in ("long", "short"):
        raise ValueError("side must be long or short")
    if not lo <= qty <= hi or qty % step:
        raise ValueError(f"{market['symbol']} quantity must be {lo.normalize():f} to {hi.normalize():f}, step {step.normalize():f}")
    if leverage not in market["leverageRange"]:
        raise ValueError(f"{market['symbol']} leverage must be one of {market['leverageRange']}")
    pct = Decimal(str(stop_pct))
    if not 0 < pct < 100:
        raise ValueError("stop_pct must be between 0 and 100")
    stop = price * (1 - pct / 100 if side == "long" else 1 + pct / 100)
    return {
        "symbol": market["symbol"], "side": side, "type": "market",
        "quantityType": "base_quantity", "quantity": f"{qty:f}", "leverage": leverage,
        "stopLossPrice": f"{stop:.{market['pricePrecision']}f}",
        "marginMode": "cross", "positionMode": "atomic", "clientOrderId": client_order_id,
    }
