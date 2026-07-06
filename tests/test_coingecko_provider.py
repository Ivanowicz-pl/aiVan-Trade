import unittest

from packages.market_data.coingecko import CoinGeckoMarketDataProvider


class CoinGeckoProviderTests(unittest.TestCase):
    def test_parse_market_rows(self):
        provider = CoinGeckoMarketDataProvider({"BTC": "bitcoin", "ETH": "ethereum"})
        rows = [
            {
                "id": "bitcoin",
                "current_price": 100.0,
                "price_change_percentage_24h": 10.0,
                "price_change_percentage_24h_in_currency": 10.0,
                "high_24h": 110.0,
                "low_24h": 90.0,
                "total_volume": 1000.0,
                "last_updated": "2026-07-02T10:00:00.000Z",
            },
            {
                "id": "ethereum",
                "current_price": 50.0,
                "price_change_percentage_24h": -5.0,
                "price_change_percentage_24h_in_currency": -5.0,
                "high_24h": 55.0,
                "low_24h": 49.0,
                "total_volume": 500.0,
                "last_updated": "2026-07-02T10:00:00.000Z",
            },
        ]
        snapshots = provider._parse(rows)
        self.assertEqual(len(snapshots), 2)
        self.assertEqual(snapshots[0].asset, "BTC")
        self.assertTrue(snapshots[0].is_real_data)
        self.assertEqual(snapshots[0].source, "coingecko:bitcoin")
        self.assertAlmostEqual(snapshots[0].previous_price_pln, 90.90909091)


if __name__ == "__main__":
    unittest.main()
