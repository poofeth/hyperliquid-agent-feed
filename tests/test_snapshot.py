from hyperliquid_agent_feed.snapshot import AgentFeedState


def test_market_snapshot_reduces_l2_and_trades():
    state = AgentFeedState(["BTC"])
    now = 1_780_010_000_000
    state.apply_message(
        {
            "channel": "l2Book",
            "data": {
                "coin": "BTC",
                "time": now,
                "levels": [
                    [
                        {"px": "100", "sz": "2", "n": 1},
                        {"px": "99", "sz": "3", "n": 2},
                    ],
                    [
                        {"px": "101", "sz": "1", "n": 1},
                        {"px": "102", "sz": "4", "n": 1},
                    ],
                ],
            },
        },
        now,
    )
    state.apply_message(
        {
            "channel": "trades",
            "data": [{"coin": "BTC", "side": "B", "px": "100", "sz": "0.5", "time": now}],
        },
        now,
    )

    snapshot = state.snapshot(now, 30_000, ["BTC"])
    btc = snapshot["markets"]["BTC"]

    assert btc["l2"]["spread"] == "1"
    assert btc["l2"]["bid_depth_20"] == "5"
    assert btc["l2"]["ask_depth_20"] == "5"
    assert btc["last_window"]["trade_count"] == 1
    assert btc["last_window"]["trade_notional"] == "50"
