import unittest

from packages.market_data.coinbase import CoinbaseMarketDataProvider


class CoinbaseProviderTests(unittest.TestCase):
    def test_parse_market_payload(self):
        provider = CoinbaseMarketDataProvider({"BTC": "BTC-USD"})
        payload = {
            "usd_pln": 4.0,
            "products": {
                "BTC": {
                    "product_id": "BTC-USD",
                    "ticker": {
                        "price": "100.0",
                        "bid": "99.9",
                        "ask": "100.1",
                        "volume": "50",
                        "time": "2026-07-02T10:00:00Z",
                    },
                    "stats": {
                        "open": "90.0",
                        "high": "110.0",
                        "low": "80.0",
                        "volume": "50",
                    },
                }
            },
        }
        snapshots = provider._parse(payload)
        self.assertEqual(len(snapshots), 1)
        snapshot = snapshots[0]
        self.assertEqual(snapshot.asset, "BTC")
        self.assertEqual(snapshot.price_pln, 400.0)
        self.assertEqual(snapshot.previous_price_pln, 360.0)
        self.assertEqual(snapshot.source, "coinbase:BTC-USD")
        self.assertTrue(snapshot.is_real_data)


if __name__ == "__main__":
    unittest.main()
