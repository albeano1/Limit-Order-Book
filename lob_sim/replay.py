from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from lob_sim.orderbook import OrderBook
from lob_sim.types import MatchResult, Order


@dataclass(slots=True)
class DepthSnapshotEvent:
    """Placeholder for historical depth row (e.g. Binance depth snapshot)."""

    ts_ns: int
    bids: list[tuple[int, int]]  # price, qty
    asks: list[tuple[int, int]]


def apply_snapshot(book: OrderBook, snap: DepthSnapshotEvent) -> None:
    """
    Replace book contents from a snapshot (clears then reloads).

    For production replay you would diff deltas instead of full replace.
    """
    book.reset_from_depth(snap.bids, snap.asks)


def replay_orders(
    book: OrderBook,
    events: list[Order],
    *,
    fee_maker_bps: int = 0,
    fee_taker_bps: int = 10,
) -> list[MatchResult]:
    """Deterministic replay without latency model."""
    results: list[MatchResult] = []
    for o in events:
        results.append(book.submit(o, fee_maker_bps=fee_maker_bps, fee_taker_bps=fee_taker_bps))
    return results


def make_csv_loader(
    map_row: Callable[[dict[str, str]], Order],
) -> Callable[[str], list[Order]]:
    """
    Stretch: wire to pandas/csv.

    map_row converts a CSV dict row to Order; path returns orders sorted by time.
    """

    def load(path: str) -> list[Order]:
        import csv

        out: list[Order] = []
        with open(path, newline="") as f:
            for row in csv.DictReader(f):
                out.append(map_row(row))
        return out

    return load
