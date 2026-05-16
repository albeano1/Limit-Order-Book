#!/usr/bin/env python3
"""Rough throughput of raw ``OrderBook.submit`` (no I/O)."""

from __future__ import annotations

import time

from lob_sim.orderbook import OrderBook
from lob_sim.types import Order, OrderKind, Side


def main() -> None:
    n = 50_000
    ob = OrderBook()
    ob.submit(Order(0, Side.SELL, OrderKind.LIMIT, 1_000_000, limit_price=100), fee_taker_bps=10)
    t0 = time.perf_counter()
    for i in range(1, n + 1):
        ob.submit(Order(i, Side.BUY, OrderKind.MARKET, 1), fee_taker_bps=10)
    dt = time.perf_counter() - t0
    print(f"{n} market buys in {dt:.3f}s ({n / dt:,.0f} orders/s)")


if __name__ == "__main__":
    main()
