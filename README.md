# Hyperliquid Agent Feed

Small, clean collector for building a 30-second Hyperliquid market/wallet state feed from
the official free Hyperliquid API and WebSocket.

It is intentionally not an L4 historical archive project. It answers:

- What are the current top-volume Hyperliquid markets?
- Which markets cover 90/95/99% of current 24h notional volume?
- How do I subscribe to those markets over the official WebSocket?
- How do I write raw events plus compact snapshots that an agent can read every 30 seconds?

Official endpoints used:

- Info API: `https://api.hyperliquid.xyz/info`
- WebSocket: `wss://api.hyperliquid.xyz/ws`

Official docs:

- [WebSocket subscriptions](https://hyperliquid.gitbook.io/hyperliquid-docs/for-developers/api/websocket/subscriptions)
- [WebSocket heartbeats](https://hyperliquid.gitbook.io/hyperliquid-docs/for-developers/api/websocket/timeouts-and-heartbeats)
- [Info endpoint](https://hyperliquid.gitbook.io/hyperliquid-docs/for-developers/api/info-endpoint)

## Install

```bash
cd hyperliquid-agent-feed
uv sync --extra dev
```

## Current Volume Coverage

Report current 90/95/99% coverage for main perps, spot, and combined markets:

```bash
uv run hlaf coverage --top-n 25 --out data/reports/coverage.json
```

Include a HIP-3 builder dex such as `xyz`:

```bash
uv run hlaf coverage --builder-dex xyz --top-n 40
```

## Run A 30-Second Agent Feed

For current high-volume crypto markets:

```bash
uv run hlaf stream \
  --top-perps 53 \
  --top-spots 15 \
  --interval-seconds 30 \
  --print-selection
```

Include macro / equity / commodity builder markets:

```bash
uv run hlaf stream \
  --top-perps 53 \
  --top-spots 15 \
  --builder-dex xyz \
  --top-builder-perps 40 \
  --coin xyz:CL \
  --coin xyz:BRENTOIL \
  --coin xyz:SP500 \
  --interval-seconds 30 \
  --print-selection
```

Include wallet streams:

```bash
uv run hlaf stream \
  --top-perps 20 \
  --top-spots 10 \
  --wallet 0xYOUR_WALLET \
  --interval-seconds 30
```

Outputs:

```text
data/hyperliquid_agent_feed/raw/date=YYYY-MM-DD/events.jsonl
data/hyperliquid_agent_feed/snapshots/date=YYYY-MM-DD/snapshots.jsonl
```

## Snapshot Shape

Each snapshot is compact enough to feed to an agent:

```json
{
  "snapshot_time_ms": 1780010000000,
  "source": "hyperliquid_official_ws",
  "selection": {"symbols": ["BTC", "ETH"], "wallet": null},
  "markets": {
    "BTC": {
      "mid": "73500.0",
      "mark": "73501.0",
      "open_interest": "32395.0",
      "day_notional_volume": "3244138716.0",
      "l2": {
        "best_bid": {"px": "73499.0", "sz": "1.2", "n": 4},
        "best_ask": {"px": "73500.0", "sz": "0.8", "n": 2},
        "spread": "1",
        "bid_depth_20": "100.1",
        "ask_depth_20": "88.5",
        "top20_imbalance": "0.0615"
      },
      "last_window": {
        "trade_count": 42,
        "trade_notional": "1234567.89",
        "book_updates": 18,
        "bbo_changes": 7
      }
    }
  },
  "wallet": null,
  "health": {
    "seconds_since_last_message": 0.4,
    "message_counts": {"l2Book": 120, "trades": 32}
  }
}
```

## What This Is And Is Not

This repo collects **official public WebSocket market state**:

- L2 top-20 books
- BBO
- trades
- active asset context
- wallet state/events for a specified wallet

It does **not** reconstruct global L3/L4 queue state. Official public WebSocket L2 is
aggregate price-level depth, not every individual order. See [docs/data_levels.md](docs/data_levels.md)
for the difference.

## Tests

```bash
uv run ruff check .
uv run pytest
```
