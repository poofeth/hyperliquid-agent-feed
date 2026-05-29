from hyperliquid_agent_feed.subscriptions import build_subscriptions


def test_build_subscriptions_for_market_and_wallet():
    subs = build_subscriptions(["BTC"], wallet="0xabc", market_streams=("l2Book", "trades"))

    assert {"method": "subscribe", "subscription": {"type": "allMids"}} in subs
    assert {"method": "subscribe", "subscription": {"type": "l2Book", "coin": "BTC"}} in subs
    assert {"method": "subscribe", "subscription": {"type": "trades", "coin": "BTC"}} in subs
    assert {"method": "subscribe", "subscription": {"type": "openOrders", "user": "0xabc"}} in subs
    assert {"method": "subscribe", "subscription": {"type": "userFills", "user": "0xabc"}} in subs
