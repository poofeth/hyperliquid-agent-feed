from hyperliquid_agent_feed.hyperliquid import (
    Market,
    coverage_counts,
    market_coverage,
    rank_markets,
)


def test_rank_and_coverage_counts():
    markets = [
        Market("perp", "A", 0, "A", "USD", None, 90.0, None, None, None),
        Market("perp", "B", 1, "B", "USD", None, 9.0, None, None, None),
        Market("perp", "C", 2, "C", "USD", None, 1.0, None, None, None),
    ]

    assert [market.symbol for market in rank_markets(markets)] == ["A", "B", "C"]
    assert coverage_counts(markets) == {"0.9": 1, "0.95": 2, "0.99": 2}
    assert market_coverage(markets, top_n=2)["threshold_counts"]["0.99"] == 2
