from __future__ import annotations

from typing import Any

DEFAULT_MARKET_STREAMS = ("l2Book", "bbo", "trades", "activeAssetCtx")
DEFAULT_WALLET_STREAMS = (
    "clearinghouseState",
    "spotState",
    "openOrders",
    "orderUpdates",
    "userEvents",
    "userFills",
    "userFundings",
    "userNonFundingLedgerUpdates",
)


def subscription(stream_type: str, **kwargs: Any) -> dict[str, Any]:
    return {"method": "subscribe", "subscription": {"type": stream_type, **kwargs}}


def market_subscriptions(
    symbols: list[str],
    market_streams: tuple[str, ...] = DEFAULT_MARKET_STREAMS,
    candle_interval: str = "1m",
) -> list[dict[str, Any]]:
    subscriptions = [subscription("allMids")]
    for symbol in symbols:
        for stream in market_streams:
            if stream == "candle":
                subscriptions.append(subscription("candle", coin=symbol, interval=candle_interval))
            elif stream in {"l2Book", "bbo", "trades", "activeAssetCtx"}:
                subscriptions.append(subscription(stream, coin=symbol))
            else:
                raise ValueError(f"unsupported market stream: {stream}")
    return subscriptions


def wallet_subscriptions(
    wallet: str | None,
    wallet_streams: tuple[str, ...] = DEFAULT_WALLET_STREAMS,
) -> list[dict[str, Any]]:
    if not wallet:
        return []
    out = []
    for stream in wallet_streams:
        if stream in {"clearinghouseState", "activeAssetData"}:
            out.append(subscription(stream, user=wallet, dex=""))
        else:
            out.append(subscription(stream, user=wallet))
    return out


def build_subscriptions(
    symbols: list[str],
    wallet: str | None = None,
    market_streams: tuple[str, ...] = DEFAULT_MARKET_STREAMS,
    wallet_streams: tuple[str, ...] = DEFAULT_WALLET_STREAMS,
    candle_interval: str = "1m",
) -> list[dict[str, Any]]:
    return [
        *market_subscriptions(symbols, market_streams, candle_interval),
        *wallet_subscriptions(wallet, wallet_streams),
    ]
