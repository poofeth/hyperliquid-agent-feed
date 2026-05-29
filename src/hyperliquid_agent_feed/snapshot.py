from __future__ import annotations

from collections import defaultdict, deque
from collections.abc import Iterable
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from typing import Any


def decimal_or_zero(value: Any) -> Decimal:
    try:
        return Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return Decimal("0")


def as_string(value: Decimal) -> str:
    return format(value.normalize(), "f")


def event_time_ms(payload: dict[str, Any], fallback_ms: int) -> int:
    for key in ("time", "timestamp", "statusTimestamp"):
        value = payload.get(key)
        if isinstance(value, int | float):
            return int(value)
    return fallback_ms


def rolling_count(times: Iterable[int], now_ms: int, window_ms: int) -> int:
    return sum(1 for ts in times if ts >= now_ms - window_ms)


@dataclass
class MarketState:
    symbol: str
    l2: dict[str, Any] | None = None
    bbo: dict[str, Any] | None = None
    active_asset_ctx: dict[str, Any] | None = None
    candle: dict[str, Any] | None = None
    book_update_times: deque[int] = field(default_factory=deque)
    bbo_update_times: deque[int] = field(default_factory=deque)
    trades: deque[dict[str, Any]] = field(default_factory=deque)

    def apply_l2(self, data: dict[str, Any], received_at_ms: int) -> None:
        self.l2 = data
        self.book_update_times.append(event_time_ms(data, received_at_ms))

    def apply_bbo(self, data: dict[str, Any], received_at_ms: int) -> None:
        self.bbo = data
        self.bbo_update_times.append(event_time_ms(data, received_at_ms))

    def apply_trades(self, trades: list[dict[str, Any]], received_at_ms: int) -> None:
        for trade in trades:
            trade = dict(trade)
            trade["_received_at_ms"] = received_at_ms
            self.trades.append(trade)

    def prune(self, now_ms: int, window_ms: int) -> None:
        cutoff = now_ms - window_ms
        while self.book_update_times and self.book_update_times[0] < cutoff:
            self.book_update_times.popleft()
        while self.bbo_update_times and self.bbo_update_times[0] < cutoff:
            self.bbo_update_times.popleft()
        while (
            self.trades
            and event_time_ms(self.trades[0], self.trades[0]["_received_at_ms"]) < cutoff
        ):
            self.trades.popleft()

    def l2_summary(self) -> dict[str, Any] | None:
        if not self.l2:
            return None
        levels = self.l2.get("levels") or [[], []]
        bids = levels[0] if len(levels) > 0 else []
        asks = levels[1] if len(levels) > 1 else []
        best_bid = bids[0] if bids else None
        best_ask = asks[0] if asks else None
        bid_depth = sum(decimal_or_zero(level.get("sz")) for level in bids)
        ask_depth = sum(decimal_or_zero(level.get("sz")) for level in asks)
        total_depth = bid_depth + ask_depth
        spread = None
        if best_bid and best_ask:
            spread = as_string(
                decimal_or_zero(best_ask.get("px")) - decimal_or_zero(best_bid.get("px"))
            )
        return {
            "time": self.l2.get("time"),
            "best_bid": best_bid,
            "best_ask": best_ask,
            "spread": spread,
            "bid_depth_20": as_string(bid_depth),
            "ask_depth_20": as_string(ask_depth),
            "top20_imbalance": as_string((bid_depth - ask_depth) / total_depth)
            if total_depth
            else None,
        }

    def trade_summary(self) -> dict[str, Any]:
        count = len(self.trades)
        notional = Decimal("0")
        buy_notional = Decimal("0")
        sell_notional = Decimal("0")
        for trade in self.trades:
            trade_notional = decimal_or_zero(trade.get("px")) * decimal_or_zero(trade.get("sz"))
            notional += trade_notional
            if trade.get("side") == "B":
                buy_notional += trade_notional
            elif trade.get("side") == "A":
                sell_notional += trade_notional
        return {
            "trade_count": count,
            "trade_notional": as_string(notional),
            "aggressor_buy_notional": as_string(buy_notional),
            "aggressor_sell_notional": as_string(sell_notional),
        }

    def snapshot(self, now_ms: int, window_ms: int) -> dict[str, Any]:
        self.prune(now_ms, window_ms)
        ctx = self.active_asset_ctx or {}
        return {
            "mid": ctx.get("midPx"),
            "mark": ctx.get("markPx"),
            "oracle": ctx.get("oraclePx"),
            "funding": ctx.get("funding"),
            "open_interest": ctx.get("openInterest"),
            "day_notional_volume": ctx.get("dayNtlVlm"),
            "l2": self.l2_summary(),
            "bbo": self.bbo,
            "candle": self.candle,
            "last_window": {
                **self.trade_summary(),
                "book_updates": rolling_count(self.book_update_times, now_ms, window_ms),
                "bbo_changes": rolling_count(self.bbo_update_times, now_ms, window_ms),
            },
        }


@dataclass
class WalletState:
    address: str
    clearinghouse_state: dict[str, Any] | None = None
    spot_state: dict[str, Any] | None = None
    open_orders: list[dict[str, Any]] = field(default_factory=list)
    order_updates: deque[dict[str, Any]] = field(default_factory=deque)
    user_events: deque[dict[str, Any]] = field(default_factory=deque)
    user_fills: deque[dict[str, Any]] = field(default_factory=deque)
    fundings: deque[dict[str, Any]] = field(default_factory=deque)
    ledger_updates: deque[dict[str, Any]] = field(default_factory=deque)

    def prune(self, now_ms: int, window_ms: int) -> None:
        cutoff = now_ms - window_ms
        for queue in (
            self.order_updates,
            self.user_events,
            self.user_fills,
            self.fundings,
            self.ledger_updates,
        ):
            while queue and queue[0].get("_received_at_ms", now_ms) < cutoff:
                queue.popleft()

    def snapshot(self, now_ms: int, window_ms: int) -> dict[str, Any]:
        self.prune(now_ms, window_ms)
        positions = []
        if self.clearinghouse_state:
            positions = self.clearinghouse_state.get("assetPositions", [])
        balances = []
        if self.spot_state:
            balances = self.spot_state.get("balances", [])
        return {
            "positions": positions,
            "spot_balances": balances,
            "open_orders": self.open_orders,
            "last_window": {
                "order_updates": list(self.order_updates),
                "user_events": list(self.user_events),
                "fills": list(self.user_fills),
                "fundings": list(self.fundings),
                "ledger_updates": list(self.ledger_updates),
            },
        }


class AgentFeedState:
    def __init__(self, symbols: list[str], wallet: str | None = None) -> None:
        self.markets = {symbol: MarketState(symbol) for symbol in symbols}
        self.wallet = WalletState(wallet) if wallet else None
        self.all_mids: dict[str, str] = {}
        self.last_message_ms: int | None = None
        self.message_counts: dict[str, int] = defaultdict(int)

    def market(self, symbol: str) -> MarketState:
        if symbol not in self.markets:
            self.markets[symbol] = MarketState(symbol)
        return self.markets[symbol]

    def apply_message(self, message: dict[str, Any], received_at_ms: int) -> None:
        self.last_message_ms = received_at_ms
        channel = message.get("channel")
        data = message.get("data")
        self.message_counts[str(channel)] += 1

        if channel == "allMids" and isinstance(data, dict):
            self.all_mids = data
            return

        if channel == "l2Book" and isinstance(data, dict):
            self.market(data["coin"]).apply_l2(data, received_at_ms)
            return

        if channel == "bbo" and isinstance(data, dict):
            coin = data.get("coin")
            if coin:
                self.market(coin).apply_bbo(data, received_at_ms)
            return

        if channel == "trades" and isinstance(data, list):
            for trade in data:
                coin = trade.get("coin")
                if coin:
                    self.market(coin).apply_trades([trade], received_at_ms)
            return

        if channel == "activeAssetCtx" and isinstance(data, dict):
            coin = data.get("coin")
            ctx = data.get("ctx", data)
            if coin:
                self.market(coin).active_asset_ctx = ctx
            return

        if channel == "candle" and isinstance(data, dict):
            coin = data.get("s") or data.get("coin")
            if coin:
                self.market(coin).candle = data
            return

        if self.wallet is None:
            return

        stamped = data
        if isinstance(stamped, dict):
            stamped = {**stamped, "_received_at_ms": received_at_ms}

        if channel == "clearinghouseState" and isinstance(data, dict):
            self.wallet.clearinghouse_state = data
        elif channel == "spotState" and isinstance(data, dict):
            self.wallet.spot_state = data
        elif channel == "openOrders" and isinstance(data, list):
            self.wallet.open_orders = data
        elif channel == "orderUpdates" and isinstance(data, list):
            self.wallet.order_updates.extend(
                {**row, "_received_at_ms": received_at_ms} for row in data
            )
        elif channel == "userEvents":
            self.wallet.user_events.append(stamped)
        elif channel == "userFills" and isinstance(data, dict):
            for fill in data.get("fills", []):
                self.wallet.user_fills.append({**fill, "_received_at_ms": received_at_ms})
        elif channel == "userFundings":
            self.wallet.fundings.append(stamped)
        elif channel == "userNonFundingLedgerUpdates":
            self.wallet.ledger_updates.append(stamped)

    def snapshot(self, now_ms: int, window_ms: int, symbols: list[str]) -> dict[str, Any]:
        return {
            "snapshot_time_ms": now_ms,
            "source": "hyperliquid_official_ws",
            "selection": {
                "symbols": symbols,
                "wallet": self.wallet.address if self.wallet else None,
            },
            "all_mids": self.all_mids,
            "markets": {
                symbol: self.market(symbol).snapshot(now_ms, window_ms) for symbol in symbols
            },
            "wallet": self.wallet.snapshot(now_ms, window_ms) if self.wallet else None,
            "health": {
                "seconds_since_last_message": (
                    round((now_ms - self.last_message_ms) / 1000, 3)
                    if self.last_message_ms
                    else None
                ),
                "message_counts": dict(self.message_counts),
            },
        }
