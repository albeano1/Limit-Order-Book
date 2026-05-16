from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Optional


class Side(Enum):
    BUY = auto()
    SELL = auto()


class OrderKind(Enum):
    LIMIT = auto()
    MARKET = auto()


@dataclass(slots=True)
class Order:
    """Single-sided instruction at one point in (sim) time."""

    order_id: int
    side: Side
    kind: OrderKind
    qty: int
    limit_price: Optional[int] = None
    """Tick price for limit orders; ignored for market orders."""
    arrival_time_ns: int = 0
    """When the order reaches the matching engine after latency."""


@dataclass(slots=True)
class Fill:
    order_id: int
    side: Side
    price: int
    qty: int
    liquidity: str  # "maker" | "taker"


@dataclass(slots=True)
class MatchResult:
    fills: list[Fill] = field(default_factory=list)
    remaining_qty: int = 0
    fees_ticks: int = 0
    """Fees expressed in same tick units as prices (scaled integer economics)."""


@dataclass(slots=True)
class BookSnapshot:
    best_bid: Optional[int]
    best_ask: Optional[int]
    mid: Optional[float]
    spread_ticks: Optional[int]
