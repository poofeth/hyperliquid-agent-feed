from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

import requests

INFO_URL = "https://api.hyperliquid.xyz/info"
WS_URL = "wss://api.hyperliquid.xyz/ws"


@dataclass(frozen=True)
class Market:
    market_type: str
    symbol: str
    index: int | None
    base: str | None
    quote: str | None
    dex: str | None
    day_ntl_vlm: float
    mid_px: str | None
    mark_px: str | None
    open_interest: str | None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def parse_float(value: Any) -> float:
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


def info_post(payload: dict[str, Any], timeout_seconds: float = 20.0) -> Any:
    response = requests.post(INFO_URL, json=payload, timeout=timeout_seconds)
    response.raise_for_status()
    data = response.json()
    if isinstance(data, dict) and data.get("status") == "err":
        raise RuntimeError(data)
    return data


def fetch_perp_markets(dex: str | None = None) -> list[Market]:
    payload: dict[str, Any] = {"type": "metaAndAssetCtxs"}
    if dex:
        payload["dex"] = dex
    meta, ctxs = info_post(payload)

    markets: list[Market] = []
    for index, (asset, ctx) in enumerate(zip(meta.get("universe", []), ctxs, strict=False)):
        if asset.get("isDelisted"):
            continue
        symbol = asset["name"]
        base = symbol.split(":", 1)[-1]
        markets.append(
            Market(
                market_type="builder_perp" if dex else "perp",
                symbol=symbol,
                index=index,
                base=base,
                quote="USD",
                dex=dex,
                day_ntl_vlm=parse_float(ctx.get("dayNtlVlm")),
                mid_px=ctx.get("midPx"),
                mark_px=ctx.get("markPx"),
                open_interest=ctx.get("openInterest"),
            )
        )
    return markets


def fetch_spot_markets() -> list[Market]:
    spot_meta, ctxs = info_post({"type": "spotMetaAndAssetCtxs"})
    tokens = {token["index"]: token for token in spot_meta.get("tokens", [])}

    markets: list[Market] = []
    for asset, ctx in zip(spot_meta.get("universe", []), ctxs, strict=False):
        token_ids = asset.get("tokens") or []
        base = tokens.get(token_ids[0], {}).get("name") if len(token_ids) > 0 else None
        quote = tokens.get(token_ids[1], {}).get("name") if len(token_ids) > 1 else None
        markets.append(
            Market(
                market_type="spot",
                symbol=asset["name"],
                index=asset.get("index"),
                base=base,
                quote=quote,
                dex=None,
                day_ntl_vlm=parse_float(ctx.get("dayNtlVlm")),
                mid_px=ctx.get("midPx"),
                mark_px=ctx.get("markPx"),
                open_interest=None,
            )
        )
    return markets


def rank_markets(markets: list[Market]) -> list[Market]:
    return sorted(markets, key=lambda market: market.day_ntl_vlm, reverse=True)


def coverage_counts(
    markets: list[Market],
    thresholds: tuple[float, ...] = (0.9, 0.95, 0.99),
) -> dict:
    ranked = rank_markets(markets)
    total = sum(market.day_ntl_vlm for market in ranked)
    counts: dict[str, int] = {}
    for threshold in thresholds:
        cumulative = 0.0
        count = 0
        for market in ranked:
            cumulative += market.day_ntl_vlm
            count += 1
            if total and cumulative / total >= threshold:
                break
        counts[str(threshold)] = count if total else 0
    return counts


def market_coverage(markets: list[Market], top_n: int = 25) -> dict[str, Any]:
    ranked = rank_markets(markets)
    total = sum(market.day_ntl_vlm for market in ranked)
    cumulative = 0.0
    top = []
    for market in ranked[:top_n]:
        cumulative += market.day_ntl_vlm
        row = market.to_dict()
        row["cum_share"] = cumulative / total if total else 0.0
        top.append(row)
    return {
        "market_count": len(ranked),
        "total_day_ntl_vlm": total,
        "threshold_counts": coverage_counts(ranked),
        "top": top,
    }


def select_top_markets(
    *,
    top_perps: int = 0,
    top_spots: int = 0,
    top_builder_perps: int = 0,
    builder_dex: str | None = None,
    extra_symbols: list[str] | None = None,
) -> list[str]:
    symbols: list[str] = []
    if top_perps > 0:
        symbols.extend(market.symbol for market in rank_markets(fetch_perp_markets())[:top_perps])
    if top_spots > 0:
        symbols.extend(market.symbol for market in rank_markets(fetch_spot_markets())[:top_spots])
    if top_builder_perps > 0:
        if not builder_dex:
            raise ValueError("--builder-dex is required with --top-builder-perps")
        symbols.extend(
            market.symbol
            for market in rank_markets(fetch_perp_markets(builder_dex))[:top_builder_perps]
        )
    symbols.extend(extra_symbols or [])
    return ordered_unique(symbols)


def ordered_unique(values: list[str]) -> list[str]:
    seen: set[str] = set()
    output: list[str] = []
    for value in values:
        if value and value not in seen:
            seen.add(value)
            output.append(value)
    return output
