from __future__ import annotations

from dataclasses import dataclass

from lob_sim.types import Order, OrderKind, Side

# Binance spot aggTrades: prices are decimal strings; scale to integer ticks.
DEFAULT_PRICE_SCALE = 10**9
DEFAULT_QTY_SCALE = 10**4  # 0.0001 lot granularity for integer book qty


@dataclass(slots=True)
class AggTradeRow:
    agg_id: int
    price: str
    quantity: str
    first_trade_id: int
    last_trade_id: int
    time: int
    """Exchange timestamp (microseconds on recent Binance CSV dumps)."""
    is_buyer_maker: bool
    is_best_match: bool


def parse_bool(s: str) -> bool:
    return s.strip().lower() in ("true", "1", "yes")


def parse_aggtrade_line(line: str) -> AggTradeRow:
    parts = line.strip().split(",")
    if len(parts) < 8:
        raise ValueError(f"expected 8 columns, got {len(parts)}: {line!r}")
    return AggTradeRow(
        agg_id=int(parts[0]),
        price=parts[1],
        quantity=parts[2],
        first_trade_id=int(parts[3]),
        last_trade_id=int(parts[4]),
        time=int(parts[5]),
        is_buyer_maker=parse_bool(parts[6]),
        is_best_match=parse_bool(parts[7]),
    )


def load_aggtrades_csv(path: str) -> list[AggTradeRow]:
    """Load Binance aggTrades file (no header, eight comma-separated fields per line)."""
    rows: list[AggTradeRow] = []
    with open(path, newline="") as f:
        for line in f:
            if line.strip():
                rows.append(parse_aggtrade_line(line))
    return rows


def row_to_ticks(
    r: AggTradeRow,
    *,
    price_scale: int = DEFAULT_PRICE_SCALE,
    qty_scale: int = DEFAULT_QTY_SCALE,
) -> tuple[int, int, Side]:
    """
    Map one aggTrade to (price_ticks, qty_int, taker_side).

    is_buyer_maker False => buyer took liquidity => aggressive BUY.
    is_buyer_maker True  => seller took liquidity => aggressive SELL.
    """
    px = float(r.price)
    qy = float(r.quantity)
    price_ticks = int(round(px * price_scale))
    qty_int = max(1, int(round(qy * qty_scale)))
    if r.is_buyer_maker:
        taker_side = Side.SELL
    else:
        taker_side = Side.BUY
    return price_ticks, qty_int, taker_side


def passive_order_for_trade(
    price_ticks: int,
    qty_int: int,
    taker_side: Side,
    *,
    order_id: int,
    cushion: int = 4,
) -> Order:
    """
    Resting order on the passive side at the trade price, sized to absorb the taker.

    Aggressive BUY needs resting ASK (sell limit) at price_ticks.
    Aggressive SELL needs resting BID (buy limit) at price_ticks.
    """
    q_rest = max(qty_int * cushion, qty_int + 1)
    if taker_side == Side.BUY:
        return Order(
            order_id,
            Side.SELL,
            OrderKind.LIMIT,
            q_rest,
            limit_price=price_ticks,
        )
    return Order(
        order_id,
        Side.BUY,
        OrderKind.LIMIT,
        q_rest,
        limit_price=price_ticks,
    )


def taker_order(
    qty_int: int,
    taker_side: Side,
    *,
    order_id: int,
) -> Order:
    """Market order in taker direction (fills against passive at same price)."""
    return Order(
        order_id,
        taker_side,
        OrderKind.MARKET,
        qty_int,
        limit_price=None,
        arrival_time_ns=0,
    )
