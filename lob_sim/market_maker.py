from __future__ import annotations

from dataclasses import dataclass

from lob_sim.types import Order, OrderKind, Side


@dataclass(slots=True)
class InventorySkewMM:
    """
    Stylized market maker: posts one lot bid/ask around a reference, widens with inventory.

    Not a full Avellaneda–Stoikov model; demonstrates feedback between inventory and quotes.
    """

    lot_size: int = 1
    base_half_spread_ticks: int = 1
    skew_per_unit_inventory_ticks: int = 1

    def quotes(
        self,
        reference_mid: float,
        inventory: int,
        order_id_bid: int,
        order_id_ask: int,
    ) -> tuple[Order, Order]:
        mid = int(round(reference_mid))
        widen = self.skew_per_unit_inventory_ticks * inventory
        bid_px = mid - self.base_half_spread_ticks - max(0, widen)
        ask_px = mid + self.base_half_spread_ticks + max(0, -widen)
        bid = Order(
            order_id=order_id_bid,
            side=Side.BUY,
            kind=OrderKind.LIMIT,
            qty=self.lot_size,
            limit_price=bid_px,
        )
        ask = Order(
            order_id=order_id_ask,
            side=Side.SELL,
            kind=OrderKind.LIMIT,
            qty=self.lot_size,
            limit_price=ask_px,
        )
        return bid, ask
