import sys
import unittest
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from webhook import handle, order_id
from xstable import Client, canonical_query, market_order

GOLD = {"symbol": "XAU/USD", "pricePrecision": 2, "leverageRange": [20, 50], "minOrderQuantity": "1", "maxOrderQuantity": "300",
        "filters": [{"filterType": "price_filter", "tickSize": "0.01"}, {"filterType": "lot_size", "stepSize": "1"}]}
CFG = {"token": "t" * 16, "symbols": ["XAU/USD"], "leverage": 20, "stop_pct": 1, "max_quantity": Decimal(2), "max_positions": 1}
ALERT = {"token": "t" * 16, "id": "1", "symbol": "XAU/USD", "action": "long", "quantity": 1}


class Fake:
    def __init__(self, held=0):
        self.held, self.sent, self.closed = held, [], []
    def markets(self): return {"XAU/USD": GOLD}
    def price(self, s): return Decimal(4000)
    def positions(self, s=None): return [{"positionId": str(i)} for i in range(self.held)]
    def place(self, o): self.sent.append(o); return o
    def close(self, p): self.closed.append(p); return p


class T(unittest.TestCase):
    def test_query(self):
        self.assertEqual(canonical_query({"symbol": "XAU/USD", "a": "x y~"}), "a=x%20y~&symbol=XAU%2FUSD")
    def test_markets_shape(self):
        c = Client(); c.request = lambda *a, **k: {"timezone": "UTC", "symbols": [GOLD]}
        self.assertEqual(c.markets(), {"XAU/USD": GOLD})
    def test_stop_side(self):
        for side, stop in (("long", "3960.00"), ("short", "4040.00")):
            self.assertEqual(market_order(GOLD, side, 1, 20, Decimal(4000), 1, "x")["stopLossPrice"], stop)
    def test_limits(self):
        for qty, lev in ((0, 20), (1.5, 20), (301, 20), (1, 7)):
            with self.assertRaises(ValueError):
                market_order(GOLD, "long", qty, lev, Decimal(4000), 1, "x")
    def test_dry_run_sends_nothing(self):
        f = Fake(1); self.assertTrue(handle(ALERT, f, CFG, False)["dry_run"])
        handle({**ALERT, "action": "close"}, f, CFG, False); self.assertEqual((f.sent, f.closed), ([], []))
    def test_live(self):
        f = Fake(); handle(ALERT, f, CFG, True); self.assertEqual(len(f.sent), 1)
        f = Fake(2); handle({**ALERT, "action": "close"}, f, CFG, True); self.assertEqual(f.closed, ["0", "1"])
    def test_refusals(self):
        with self.assertRaises(PermissionError): handle({**ALERT, "token": "no"}, Fake(), CFG, True)
        for bad in ({"symbol": "BTC/USD"}, {"quantity": 3}, {"id": ""}):
            with self.assertRaises(ValueError): handle({**ALERT, **bad}, Fake(), CFG, True)
        with self.assertRaises(ValueError): handle(ALERT, Fake(1), CFG, True)
    def test_repeat_alert_same_id(self):
        self.assertEqual(order_id(ALERT), order_id(dict(ALERT))); self.assertNotEqual(order_id(ALERT), order_id({**ALERT, "id": "2"}))


if __name__ == "__main__":
    unittest.main()
