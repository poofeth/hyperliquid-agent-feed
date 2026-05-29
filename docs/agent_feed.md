# Agent Feed Design

The collector keeps two layers:

1. **Raw evidence:** every WebSocket message is appended to JSONL.
2. **Agent state:** every `interval_seconds` it writes a compact market/wallet snapshot.

This split matters. Raw JSONL lets you debug and replay. Snapshots keep the agent prompt
small and stable.

## Recommended Collection Tiers

| Tier | Scope | Streams |
|---|---|---|
| all-market overview | all markets | `allMids` |
| top-volume market state | top perps/spots/builder perps | `l2Book`, `bbo`, `trades`, `activeAssetCtx` |
| wallet state | one configured wallet | `clearinghouseState`, `spotState`, `openOrders`, `orderUpdates`, `userEvents`, `userFills` |

## Market Selection

The `coverage` command uses `dayNtlVlm` from:

- `metaAndAssetCtxs` for main perps
- `spotMetaAndAssetCtxs` for spot
- `metaAndAssetCtxs` with `dex=<name>` for HIP-3 builder perps such as `xyz`

Typical current result: 90% of main perp notional volume is only a handful of markets,
while 99% needs dozens. Re-run the coverage report instead of hardcoding this forever.

## Snapshot Fields

Per market:

- latest mid/mark/oracle/funding/open interest when available
- L2 best bid/ask, spread, top-20 bid depth, top-20 ask depth, top-20 imbalance
- rolling trade count and notional over the snapshot window
- rolling book update and BBO change counts

Per wallet:

- clearinghouse positions
- spot balances
- open orders
- fills/order updates/funding/ledger events seen in the last window

## Operational Notes

- A WebSocket stream is event-driven. If no wallet event occurs, the latest wallet state
  can remain unchanged for multiple snapshots.
- Use `--max-seconds` for smoke tests.
- For production, supervise the command with launchd, systemd, tmux, or a small process
  manager and rotate/compress raw JSONL.
- The first snapshot may be sparse until initial WebSocket snapshots arrive.
