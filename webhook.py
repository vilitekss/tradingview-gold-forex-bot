"""TradingView alert -> XStable order. Prints orders by default; pass --live to send them."""
import argparse
import hashlib
import hmac
import json
import os
import threading
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from xstable import ApiError, Client, market_order

LOCK = threading.Lock()   # one alert at a time


def order_id(alert):
    """Same alert, same id: the exchange ignores a repeat for 7 days."""
    raw = "|".join(str(alert.get(k, "")) for k in ("id", "symbol", "action", "quantity"))
    return "tv-" + hashlib.sha256(raw.encode()).hexdigest()[:28]


def handle(alert, client, cfg, live):
    if not hmac.compare_digest(str(alert.get("token", "")).encode(), cfg["token"].encode()):
        raise PermissionError("bad token")
    symbol, action = alert["symbol"], alert["action"]
    if symbol not in cfg["symbols"]:
        raise ValueError(f"{symbol} is not in the allowed symbols")
    if action == "close":
        if not live:
            return {"dry_run": True, "close": symbol}
        return {"closed": [client.close(p["positionId"]) for p in client.positions(symbol)]}
    if not alert.get("id"):
        raise ValueError("id is required, use {{timenow}}")
    if Decimal(str(alert["quantity"])) > cfg["max_quantity"]:
        raise ValueError(f"quantity is above --max-quantity {cfg['max_quantity']}")
    market = client.markets()[symbol]
    if live and len(client.positions(symbol)) >= cfg["max_positions"]:
        raise ValueError("--max-positions reached")
    order = market_order(market, action, alert["quantity"], cfg["leverage"],
                         client.price(symbol), cfg["stop_pct"], order_id(alert))
    return client.place(order) if live else {"dry_run": True, "order": order}


def make_handler(client, cfg, live):
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            try:
                size = int(self.headers.get("Content-Length", 0))
                if not 0 < size <= 10_000:
                    raise ValueError("bad body size")
                alert = json.loads(self.rfile.read(size))
                if not isinstance(alert, dict):
                    raise ValueError("body must be a JSON object")
                with LOCK:
                    code, out = 200, handle(alert, client, cfg, live)
            except PermissionError as e:
                code, out = 401, {"error": str(e)}
            except (ValueError, KeyError, ArithmeticError) as e:
                code, out = 400, {"error": f"{type(e).__name__}: {e}"}
            except (ApiError, OSError) as e:
                code, out = 502, {"error": str(e)}
            print(code, json.dumps(out), flush=True)
            body = json.dumps(out).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass
    return Handler


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--symbols", default="XAU/USD", help="comma separated")
    ap.add_argument("--leverage", type=int, default=20)
    ap.add_argument("--stop-pct", type=float, default=1.0)
    ap.add_argument("--max-quantity", type=Decimal, default=Decimal(1), help="largest single order, in base units")
    ap.add_argument("--max-positions", type=int, default=1, help="per symbol")
    ap.add_argument("--live", action="store_true", help="send orders with your key")
    a = ap.parse_args()
    token = os.environ.get("WEBHOOK_TOKEN", "")
    if len(token) < 16:
        ap.error("set WEBHOOK_TOKEN to a random string of 16+ characters")
    client = Client(os.environ.get("XSTABLE_API_KEY"), os.environ.get("XSTABLE_API_SECRET"))
    if a.live:
        client.balance()   # fail now, not on the first alert
    cfg = {"token": token, "symbols": a.symbols.split(","), "leverage": a.leverage, "stop_pct": a.stop_pct,
           "max_quantity": a.max_quantity, "max_positions": a.max_positions}
    print(f"{'LIVE' if a.live else 'DRY RUN'} on 127.0.0.1:{a.port}, symbols {a.symbols}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", a.port), make_handler(client, cfg, a.live)).serve_forever()


if __name__ == "__main__":
    main()
