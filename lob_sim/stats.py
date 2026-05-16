from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from lob_sim.types import Fill, Order, Side


@dataclass(slots=True)
class SlippageRecord:
    order_id: int
    side: Side
    mid_at_submit: float | None
    vwap_fill: float | None
    slippage_ticks: float | None
    """Positive = paid more (buy) or received less (sell) than mid, in tick units."""


@dataclass(slots=True)
class MetricsCollector:
    """Online stats for spreads, flow, and slippage vs mid."""

    spread_samples: list[int] = field(default_factory=list)
    slippage: list[SlippageRecord] = field(default_factory=list)

    def record_spread(self, spread_ticks: int | None) -> None:
        if spread_ticks is not None:
            self.spread_samples.append(int(spread_ticks))

    def record_fills_vs_mid(
        self,
        order: Order,
        fills: list[Fill],
        mid_at_submit: float | None,
    ) -> None:
        if not fills or mid_at_submit is None:
            self.slippage.append(
                SlippageRecord(
                    order.order_id,
                    order.side,
                    mid_at_submit,
                    None,
                    None,
                )
            )
            return
        notional = sum(f.price * f.qty for f in fills)
        qty = sum(f.qty for f in fills)
        vwap = notional / qty
        if order.side == Side.BUY:
            slip = vwap - mid_at_submit
        else:
            slip = mid_at_submit - vwap
        self.slippage.append(
            SlippageRecord(
                order.order_id,
                order.side,
                mid_at_submit,
                vwap,
                float(slip),
            )
        )

    def spread_summary(self) -> dict[str, float]:
        if not self.spread_samples:
            return {"mean": float("nan"), "p50": float("nan"), "p95": float("nan")}
        a = np.asarray(self.spread_samples, dtype=np.float64)
        return {
            "mean": float(a.mean()),
            "p50": float(np.percentile(a, 50)),
            "p95": float(np.percentile(a, 95)),
        }

    def slippage_summary(self) -> dict[str, float]:
        vals = [s.slippage_ticks for s in self.slippage if s.slippage_ticks is not None]
        if not vals:
            return {"mean": float("nan"), "p50": float("nan")}
        a = np.asarray(vals, dtype=np.float64)
        return {"mean": float(a.mean()), "p50": float(np.percentile(a, 50))}
