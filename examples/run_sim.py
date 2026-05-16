#!/usr/bin/env python3
"""Run a short synthetic simulation: seed book, random flow, print spread and slippage stats."""

from __future__ import annotations

import numpy as np

from lob_sim.algo_exec import TWAPSchedule
from lob_sim.execution import CostModel, LatencyModel
from lob_sim.market_maker import InventorySkewMM
from lob_sim.replay import DepthSnapshotEvent, apply_snapshot
from lob_sim.simulator import MicrostructureSimulator
from lob_sim.stats import MetricsCollector
from lob_sim.types import OrderKind, Side


def main() -> None:
    rng = np.random.default_rng(42)
    sim = MicrostructureSimulator(
        latency=LatencyModel(min_ns=100_000, max_ns=900_000),
        costs=CostModel(maker_fee_bps=0, taker_fee_bps=10),
        rng=rng,
    )
    apply_snapshot(
        sim.book,
        DepthSnapshotEvent(
            ts_ns=0,
            bids=[(99, 5), (98, 3)],
            asks=[(101, 4), (102, 6)],
        ),
    )
    metrics = MetricsCollector()
    mm = InventorySkewMM()

    for step in range(200):
        metrics.record_spread(sim.book.spread_ticks())
        mid = sim.book.mid()

        if step % 10 == 0 and mid is not None:
            bid_o, ask_o = mm.quotes(mid, inventory=0, order_id_bid=sim.next_order_id, order_id_ask=sim.next_order_id + 1)
            sim.next_order_id += 2
            sim.schedule_order(bid_o)
            sim.schedule_order(ask_o)

        if rng.random() < 0.35:
            side = Side.BUY if rng.random() < 0.5 else Side.SELL
            q = int(rng.integers(1, 4))
            o = sim.make_order(side, OrderKind.MARKET, q)
            sim.schedule_order(o)

        for order, mr, mid_before in sim.step(50_000):
            metrics.record_fills_vs_mid(order, mr.fills, mid_before)

    print("Spread summary (ticks):", metrics.spread_summary())
    print("Slippage vs mid (ticks):", metrics.slippage_summary())

    tw = TWAPSchedule(total_qty=10, n_slices=4, side=Side.BUY, kind=OrderKind.MARKET)
    print("TWAP slice qtys:", tw.slice_quantities(), "sum", sum(tw.slice_quantities()))


if __name__ == "__main__":
    main()
