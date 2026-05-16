from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from lob_sim.types import Order, OrderKind, Side


@dataclass(slots=True)
class TWAPSchedule:
    """
    Slice parent quantity into ``n_slices`` child orders spaced in sim time.

    ``slice_qtys`` are rounded so sum matches ``total_qty`` (last slice absorbs remainder).
    """

    total_qty: int
    n_slices: int
    side: Side
    kind: OrderKind = OrderKind.MARKET
    limit_price: int | None = None

    def slice_quantities(self) -> list[int]:
        if self.n_slices <= 0:
            raise ValueError("n_slices must be positive")
        base = self.total_qty // self.n_slices
        rem = self.total_qty % self.n_slices
        out = [base] * self.n_slices
        for i in range(rem):
            out[i] += 1
        return out

    def build_orders(self, start_order_id: int) -> list[Order]:
        qtys = self.slice_quantities()
        orders: list[Order] = []
        oid = start_order_id
        for q in qtys:
            if q <= 0:
                continue
            orders.append(
                Order(
                    order_id=oid,
                    side=self.side,
                    kind=self.kind,
                    qty=q,
                    limit_price=self.limit_price,
                )
            )
            oid += 1
        return orders


@dataclass(slots=True)
class VWAPSchedule:
    """
    Child order sizes proportional to ``volume_weights`` (e.g. historical bar volume).

    ``volume_weights`` must be non-negative and sum to a positive value.
    """

    total_qty: int
    volume_weights: np.ndarray
    side: Side
    kind: OrderKind = OrderKind.MARKET
    limit_price: int | None = None

    def slice_quantities(self) -> list[int]:
        w = np.asarray(self.volume_weights, dtype=np.float64)
        if w.ndim != 1:
            raise ValueError("volume_weights must be 1-D")
        if np.any(w < 0) or w.sum() <= 0:
            raise ValueError("volume_weights must be non-negative with positive sum")
        raw = self.total_qty * (w / w.sum())
        # largest remainder method for integers summing to total_qty
        floors = np.floor(raw).astype(int)
        deficit = self.total_qty - int(floors.sum())
        frac = raw - floors
        order = np.argsort(-frac)
        adj = floors.copy()
        for idx in order[:deficit]:
            adj[idx] += 1
        return [int(x) for x in adj.tolist()]


def vwap_child_orders(
    sched: VWAPSchedule,
    start_order_id: int,
) -> list[Order]:
    qtys = sched.slice_quantities()
    orders: list[Order] = []
    oid = start_order_id
    for q in qtys:
        if q <= 0:
            continue
        orders.append(
            Order(
                order_id=oid,
                side=sched.side,
                kind=sched.kind,
                qty=q,
                limit_price=sched.limit_price,
            )
        )
        oid += 1
    return orders
