from __future__ import annotations

import bisect
from collections import deque
from dataclasses import dataclass

from lob_sim.types import Fill, MatchResult, Order, OrderKind, Side


@dataclass(slots=True)
class _Level:
    """FIFO queue at one price tick."""

    price: int
    orders: deque[tuple[int, int]]  # (order_id, remaining_qty)


class OrderBook:
    """
    Price-time priority limit order book.

    Prices are integer ticks (avoids float issues; scale real prices as needed).
    """

    def __init__(self) -> None:
        # bid: higher price better -> store negated price in ascending sorted list
        self._bid_neg_prices: list[int] = []
        self._bid_levels: dict[int, _Level] = {}
        # ask: lower price better
        self._ask_prices: list[int] = []
        self._ask_levels: dict[int, _Level] = {}

    def best_bid(self) -> int | None:
        if not self._bid_neg_prices:
            return None
        return -self._bid_neg_prices[-1]

    def best_ask(self) -> int | None:
        if not self._ask_prices:
            return None
        return self._ask_prices[0]

    def mid(self) -> float | None:
        bb, ba = self.best_bid(), self.best_ask()
        if bb is None or ba is None:
            return None
        return (bb + ba) / 2.0

    def spread_ticks(self) -> int | None:
        bb, ba = self.best_bid(), self.best_ask()
        if bb is None or ba is None:
            return None
        return ba - bb

    def depth_side(self, side: Side, max_levels: int = 10) -> list[tuple[int, int]]:
        """Return [(price, total_qty_at_level), ...] best first."""
        out: list[tuple[int, int]] = []
        if side == Side.BUY:
            for neg in reversed(self._bid_neg_prices[-max_levels:]):
                p = -neg
                lvl = self._bid_levels[p]
                q = sum(qty for _, qty in lvl.orders)
                out.append((p, q))
        else:
            for p in self._ask_prices[:max_levels]:
                lvl = self._ask_levels[p]
                q = sum(qty for _, qty in lvl.orders)
                out.append((p, q))
        return out

    def _remove_bid_level_if_empty(self, price: int) -> None:
        lvl = self._bid_levels.get(price)
        if lvl is None or lvl.orders:
            return
        del self._bid_levels[price]
        neg = -price
        idx = bisect.bisect_left(self._bid_neg_prices, neg)
        if idx < len(self._bid_neg_prices) and self._bid_neg_prices[idx] == neg:
            self._bid_neg_prices.pop(idx)

    def _remove_ask_level_if_empty(self, price: int) -> None:
        lvl = self._ask_levels.get(price)
        if lvl is None or lvl.orders:
            return
        del self._ask_levels[price]
        idx = bisect.bisect_left(self._ask_prices, price)
        if idx < len(self._ask_prices) and self._ask_prices[idx] == price:
            self._ask_prices.pop(idx)

    def _match_incoming_buy(
        self,
        order_id: int,
        qty: int,
        limit_price: int | None,
        fee_taker_bps: int,
        fee_maker_bps: int,
    ) -> MatchResult:
        fills: list[Fill] = []
        left = qty
        fees = 0
        while left > 0 and self._ask_prices:
            ap = self._ask_prices[0]
            if limit_price is not None and ap > limit_price:
                break
            lvl = self._ask_levels[ap]
            while left > 0 and lvl.orders:
                oid, rem = lvl.orders[0]
                take = min(left, rem)
                fills.append(Fill(order_id, Side.BUY, ap, take, "taker"))
                notional = ap * take
                fees += notional * fee_taker_bps // 10_000
                left -= take
                rem -= take
                if rem == 0:
                    lvl.orders.popleft()
                else:
                    lvl.orders[0] = (oid, rem)
            self._remove_ask_level_if_empty(ap)
        return MatchResult(fills=fills, remaining_qty=left, fees_ticks=fees)

    def _match_incoming_sell(
        self,
        order_id: int,
        qty: int,
        limit_price: int | None,
        fee_taker_bps: int,
        fee_maker_bps: int,
    ) -> MatchResult:
        fills: list[Fill] = []
        left = qty
        fees = 0
        while left > 0 and self._bid_neg_prices:
            bp = -self._bid_neg_prices[-1]
            if limit_price is not None and bp < limit_price:
                break
            lvl = self._bid_levels[bp]
            while left > 0 and lvl.orders:
                oid, rem = lvl.orders[0]
                take = min(left, rem)
                fills.append(Fill(order_id, Side.SELL, bp, take, "taker"))
                notional = bp * take
                fees += notional * fee_taker_bps // 10_000
                left -= take
                rem -= take
                if rem == 0:
                    lvl.orders.popleft()
                else:
                    lvl.orders[0] = (oid, rem)
            self._remove_bid_level_if_empty(bp)
        return MatchResult(fills=fills, remaining_qty=left, fees_ticks=fees)

    def _enqueue_bid(self, order_id: int, price: int, qty: int) -> None:
        neg = -price
        lvl = self._bid_levels.get(price)
        if lvl is None:
            bisect.insort(self._bid_neg_prices, neg)
            self._bid_levels[price] = _Level(price, deque([(order_id, qty)]))
        else:
            lvl.orders.append((order_id, qty))

    def _enqueue_ask(self, order_id: int, price: int, qty: int) -> None:
        lvl = self._ask_levels.get(price)
        if lvl is None:
            bisect.insort(self._ask_prices, price)
            self._ask_levels[price] = _Level(price, deque([(order_id, qty)]))
        else:
            lvl.orders.append((order_id, qty))

    def reset_from_depth(
        self,
        bids: list[tuple[int, int]],
        asks: list[tuple[int, int]],
        *,
        synthetic_id: int = -1,
    ) -> None:
        """
        Replace the book with aggregated depth (price, qty) per level.

        Intended for replay / calibration from snapshots, not for live trading IDs.
        """
        self._bid_neg_prices.clear()
        self._bid_levels.clear()
        self._ask_prices.clear()
        self._ask_levels.clear()
        for price, qty in sorted(bids, key=lambda t: -t[0]):
            if qty > 0:
                self._enqueue_bid(synthetic_id, price, qty)
        for price, qty in sorted(asks, key=lambda t: t[0]):
            if qty > 0:
                self._enqueue_ask(synthetic_id, price, qty)

    def submit(
        self,
        order: Order,
        *,
        fee_maker_bps: int = 0,
        fee_taker_bps: int = 10,
    ) -> MatchResult:
        """
        Process one order. Limit remainder rests on the book.

        fee_*_bps: basis points on notional (price * qty) in tick space.
        """
        if order.qty <= 0:
            return MatchResult()

        if order.kind == OrderKind.MARKET:
            lp: int | None = None
        else:
            if order.limit_price is None:
                raise ValueError("limit order requires limit_price")
            lp = order.limit_price

        if order.side == Side.BUY:
            res = self._match_incoming_buy(
                order.order_id, order.qty, lp, fee_taker_bps, fee_maker_bps
            )
            if res.remaining_qty > 0 and order.kind == OrderKind.LIMIT:
                assert lp is not None
                self._enqueue_bid(order.order_id, lp, res.remaining_qty)
                res = MatchResult(
                    fills=res.fills,
                    remaining_qty=0,
                    fees_ticks=res.fees_ticks,
                )
        else:
            res = self._match_incoming_sell(
                order.order_id, order.qty, lp, fee_taker_bps, fee_maker_bps
            )
            if res.remaining_qty > 0 and order.kind == OrderKind.LIMIT:
                assert lp is not None
                self._enqueue_ask(order.order_id, lp, res.remaining_qty)
                res = MatchResult(
                    fills=res.fills,
                    remaining_qty=0,
                    fees_ticks=res.fees_ticks,
                )

        return res
