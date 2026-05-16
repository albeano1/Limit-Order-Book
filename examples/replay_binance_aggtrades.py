#!/usr/bin/env python3
"""
Replay Binance aggTrades CSV through the LOB.

Trade tape alone does not restore the full historical book. For each row we seed
one passive level at the printed trade price (enough size), then submit the
aggressor as a market order so fills occur at that price (integer tick scaling).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lob_sim.binance_aggtrades import (
    DEFAULT_PRICE_SCALE,
    DEFAULT_QTY_SCALE,
    load_aggtrades_csv,
    passive_order_for_trade,
    row_to_ticks,
    taker_order,
)
from lob_sim.orderbook import OrderBook


def main() -> None:
    p = argparse.ArgumentParser(description="Replay Binance aggTrades CSV")
    p.add_argument(
        "csv",
        nargs="?",
        default=str(ROOT / "data/raw/1000CATBNB-aggTrades-2025-09-12.csv"),
        help="Path to aggTrades CSV (no header)",
    )
    p.add_argument("--fee-bps", type=int, default=0, help="Taker fee in basis points")
    args = p.parse_args()

    path = Path(args.csv)
    if not path.is_file():
        print(f"File not found: {path}", file=sys.stderr)
        sys.exit(1)

    rows = load_aggtrades_csv(str(path))
    print(f"Loaded {len(rows)} aggTrades from {path}")
    print(f"price_scale={DEFAULT_PRICE_SCALE} qty_scale={DEFAULT_QTY_SCALE} (integer book)")
    print()

    next_id = 1
    total_fees = 0
    print(f"{'agg_id':>8} {'time':>18} {'side':^5} {'px_raw':>14} {'qty_raw':>14} {'vwap_ticks':>12} {'fees':>8}")

    for r in rows:
        px_ticks, qty_int, taker_side = row_to_ticks(r)
        book = OrderBook()
        oid = next_id
        next_id += 2
        passive = passive_order_for_trade(
            px_ticks, qty_int, taker_side, order_id=oid
        )
        taker = taker_order(qty_int, taker_side, order_id=oid + 1)
        book.submit(passive, fee_taker_bps=0, fee_maker_bps=0)
        mr = book.submit(taker, fee_taker_bps=args.fee_bps, fee_maker_bps=0)
        total_fees += mr.fees_ticks
        if not mr.fills or mr.remaining_qty:
            print(f"ERROR row {r.agg_id}: fills={mr.fills} rem={mr.remaining_qty}")
            sys.exit(2)
        notional = sum(f.price * f.qty for f in mr.fills)
        vwap = notional / sum(f.qty for f in mr.fills)
        side = "BUY" if taker_side.name == "BUY" else "SELL"
        print(
            f"{r.agg_id:8d} {r.time:18d} {side:^5} {r.price:>14} {r.quantity:>14} "
            f"{vwap:12.4f} {mr.fees_ticks:8d}"
        )

    print()
    print(f"All {len(rows)} rows replayed at reported trade price (synthetic passive liquidity).")
    print(f"Total taker fees (tick units): {total_fees}")


if __name__ == "__main__":
    main()
