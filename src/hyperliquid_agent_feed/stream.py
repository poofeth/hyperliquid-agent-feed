from __future__ import annotations

import asyncio
import json
import time
from pathlib import Path
from typing import Any

import websockets

from hyperliquid_agent_feed.hyperliquid import WS_URL
from hyperliquid_agent_feed.snapshot import AgentFeedState
from hyperliquid_agent_feed.storage import append_jsonl, dated_path, utc_ms
from hyperliquid_agent_feed.subscriptions import build_subscriptions


async def run_collector(
    *,
    symbols: list[str],
    wallet: str | None,
    out_dir: Path,
    interval_seconds: float = 30.0,
    max_seconds: float | None = None,
    ws_url: str = WS_URL,
    market_streams: tuple[str, ...] = ("l2Book", "bbo", "trades", "activeAssetCtx"),
    candle_interval: str = "1m",
) -> None:
    if not symbols and not wallet:
        raise ValueError("provide at least one symbol or wallet")

    subscriptions = build_subscriptions(
        symbols,
        wallet=wallet,
        market_streams=market_streams,
        candle_interval=candle_interval,
    )
    state = AgentFeedState(symbols, wallet)
    raw_path = dated_path(out_dir / "raw", "events.jsonl")
    snapshot_path = dated_path(out_dir / "snapshots", "snapshots.jsonl")
    started = time.monotonic()
    next_snapshot = time.monotonic() + interval_seconds
    window_ms = int(interval_seconds * 1000)

    async with websockets.connect(ws_url, ping_interval=None, close_timeout=10) as ws:
        for payload in subscriptions:
            await ws.send(json.dumps(payload))
            append_jsonl(
                raw_path,
                {"received_at_ms": utc_ms(), "kind": "subscription_sent", "payload": payload},
            )

        while True:
            now = time.monotonic()
            if max_seconds is not None and now - started >= max_seconds:
                write_snapshot(state, snapshot_path, symbols, window_ms)
                return

            timeout = max(0.1, min(5.0, next_snapshot - now))
            try:
                raw = await asyncio.wait_for(ws.recv(), timeout=timeout)
            except TimeoutError:
                await ws.ping()
            else:
                received_at_ms = utc_ms()
                message = parse_message(raw)
                append_jsonl(
                    raw_path,
                    {"received_at_ms": received_at_ms, "kind": "message", "payload": message},
                )
                if isinstance(message, dict):
                    state.apply_message(message, received_at_ms)

            if time.monotonic() >= next_snapshot:
                write_snapshot(state, snapshot_path, symbols, window_ms)
                next_snapshot += interval_seconds


def parse_message(raw: str | bytes) -> Any:
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return raw.decode("utf-8", errors="replace") if isinstance(raw, bytes) else raw


def write_snapshot(
    state: AgentFeedState,
    snapshot_path: Path,
    symbols: list[str],
    window_ms: int,
) -> None:
    append_jsonl(snapshot_path, state.snapshot(utc_ms(), window_ms, symbols))
