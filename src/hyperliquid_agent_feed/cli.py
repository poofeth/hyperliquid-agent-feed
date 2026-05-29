from __future__ import annotations

import argparse
import asyncio
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from hyperliquid_agent_feed.hyperliquid import (
    fetch_perp_markets,
    fetch_spot_markets,
    market_coverage,
    rank_markets,
    select_top_markets,
)
from hyperliquid_agent_feed.storage import append_jsonl
from hyperliquid_agent_feed.stream import run_collector

DEFAULT_DATA_DIR = Path("data")


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")


def coverage_command(args: argparse.Namespace) -> None:
    perps = fetch_perp_markets()
    spots = fetch_spot_markets()
    groups = {
        "perp": perps,
        "spot": spots,
        "combined": [*perps, *spots],
    }
    if args.builder_dex:
        builder = fetch_perp_markets(args.builder_dex)
        groups[f"builder:{args.builder_dex}"] = builder
        groups["combined_with_builder"] = [*groups["combined"], *builder]

    report = {
        "as_of": datetime.now(UTC).isoformat(),
        "groups": {name: market_coverage(markets, args.top_n) for name, markets in groups.items()},
    }
    print(json.dumps(report, indent=2, sort_keys=True))
    if args.out:
        write_json(args.out, report)


def stream_command(args: argparse.Namespace) -> None:
    symbols = select_top_markets(
        top_perps=args.top_perps,
        top_spots=args.top_spots,
        top_builder_perps=args.top_builder_perps,
        builder_dex=args.builder_dex,
        extra_symbols=args.coin,
    )
    if args.print_selection:
        print(json.dumps({"symbols": symbols}, indent=2))
    asyncio.run(
        run_collector(
            symbols=symbols,
            wallet=args.wallet,
            out_dir=args.out_dir,
            interval_seconds=args.interval_seconds,
            max_seconds=args.max_seconds,
            market_streams=tuple(args.market_streams.split(",")),
            candle_interval=args.candle_interval,
        )
    )


def once_command(args: argparse.Namespace) -> None:
    symbols = select_top_markets(
        top_perps=args.top_perps,
        top_spots=args.top_spots,
        top_builder_perps=args.top_builder_perps,
        builder_dex=args.builder_dex,
        extra_symbols=args.coin,
    )
    rows = []
    for market in rank_markets([*fetch_perp_markets(), *fetch_spot_markets()]):
        if market.symbol in symbols:
            rows.append(market.to_dict())
    payload = {
        "as_of": datetime.now(UTC).isoformat(),
        "symbols": symbols,
        "markets": rows,
    }
    if args.out:
        append_jsonl(args.out, payload)
    print(json.dumps(payload, indent=2, sort_keys=True))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="hlaf",
        description="Hyperliquid official WebSocket market/wallet agent feed.",
    )
    sub = parser.add_subparsers(required=True)

    coverage = sub.add_parser("coverage", help="Report current 90/95/99% volume coverage.")
    coverage.add_argument(
        "--builder-dex",
        default=None,
        help="Optional HIP-3 builder dex, e.g. xyz",
    )
    coverage.add_argument("--top-n", type=int, default=30)
    coverage.add_argument("--out", type=Path, default=None)
    coverage.set_defaults(func=coverage_command)

    stream = sub.add_parser("stream", help="Collect raw WebSocket events and snapshots.")
    add_selection_args(stream)
    stream.add_argument("--wallet", default=None)
    stream.add_argument("--out-dir", type=Path, default=DEFAULT_DATA_DIR / "hyperliquid_agent_feed")
    stream.add_argument("--interval-seconds", type=float, default=30.0)
    stream.add_argument("--max-seconds", type=float, default=None)
    stream.add_argument(
        "--market-streams",
        default="l2Book,bbo,trades,activeAssetCtx",
        help="Comma-separated market streams: l2Book,bbo,trades,activeAssetCtx,candle",
    )
    stream.add_argument("--candle-interval", default="1m")
    stream.add_argument("--print-selection", action="store_true")
    stream.set_defaults(func=stream_command)

    once = sub.add_parser("once", help="Print selected markets as a small static state object.")
    add_selection_args(once)
    once.add_argument("--out", type=Path, default=None)
    once.set_defaults(func=once_command)
    return parser


def add_selection_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--coin",
        action="append",
        default=[],
        help="Extra symbol, e.g. BTC or xyz:SP500",
    )
    parser.add_argument("--top-perps", type=int, default=0)
    parser.add_argument("--top-spots", type=int, default=0)
    parser.add_argument("--builder-dex", default=None)
    parser.add_argument("--top-builder-perps", type=int, default=0)


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
