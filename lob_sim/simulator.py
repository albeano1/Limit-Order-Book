from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field

import numpy as np

from lob_sim.execution import CostModel, LatencyModel
from lob_sim.orderbook import OrderBook
from lob_sim.types import MatchResult, Order, OrderKind, Side


@dataclass(slots=True)
class _Pending:
    release_time_ns: int
    order: Order


@dataclass(slots=True)
class MicrostructureSimulator:
    """
    Event-driven-ish simulator: fixed clock steps; pending orders released when due.

    Order flow can be driven externally or via ``default_intensity`` Poisson draws.
    """

    book: OrderBook = field(default_factory=OrderBook)
    latency: LatencyModel = field(default_factory=LatencyModel)
    costs: CostModel = field(default_factory=CostModel)
    clock_ns: int = 0
    next_order_id: int = 1
    pending: deque[_Pending] = field(default_factory=deque)
    rng: np.random.Generator = field(default_factory=lambda: np.random.default_rng(0))

    def advance_time(self, dt_ns: int) -> None:
        self.clock_ns += int(dt_ns)

    def schedule_order(self, order: Order) -> None:
        """Apply latency to order.arrival_time_ns and queue."""
        delay = self.latency.sample_delay_ns(self.rng)
        order.arrival_time_ns = self.clock_ns + delay
        self.pending.append(_Pending(order.arrival_time_ns, order))

    def _release_due(self) -> list[Order]:
        """Release all pending orders with release_time <= clock (FIFO among due)."""
        released: list[Order] = []
        # sort pending by release time for determinism when multiple due
        if not self.pending:
            return released
        # linear scan: typical queue is small; else heap would be better
        still: list[_Pending] = []
        for p in list(self.pending):
            if p.release_time_ns <= self.clock_ns:
                released.append(p.order)
            else:
                still.append(p)
        self.pending.clear()
        self.pending.extend(sorted(still, key=lambda x: x.release_time_ns))
        released.sort(key=lambda o: o.arrival_time_ns)
        return released

    def step(self, dt_ns: int) -> list[tuple[Order, MatchResult, float | None]]:
        """
        Advance clock by dt_ns, release due orders, submit to book.

        Returns (order, match_result, mid_ticks_before_submit) per processed order.
        """
        self.advance_time(dt_ns)
        out: list[tuple[Order, MatchResult, float | None]] = []
        for o in self._release_due():
            mid_before = self.book.mid()
            mr = self.book.submit(
                o,
                fee_maker_bps=self.costs.maker_fee_bps,
                fee_taker_bps=self.costs.taker_fee_bps,
            )
            out.append((o, mr, mid_before))
        return out

    def make_order(
        self,
        side: Side,
        kind: OrderKind,
        qty: int,
        limit_price: int | None = None,
    ) -> Order:
        oid = self.next_order_id
        self.next_order_id += 1
        return Order(
            order_id=oid,
            side=side,
            kind=kind,
            qty=qty,
            limit_price=limit_price,
            arrival_time_ns=self.clock_ns,
        )
