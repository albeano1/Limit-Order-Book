from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class LatencyModel:
    """
    Simple stochastic latency: order arrival at exchange = submit_time + delay.

    delay_ns ~ Uniform[min_ns, max_ns] when sample() is used by simulator.
    """

    min_ns: int = 0
    max_ns: int = 1_000_000  # 1 ms default bracket

    def sample_delay_ns(self, rng) -> int:
        return int(rng.integers(self.min_ns, self.max_ns + 1))


@dataclass(slots=True)
class CostModel:
    """Linear fee schedule in basis points."""

    maker_fee_bps: int = 0
    taker_fee_bps: int = 10

    def fees_for_notional_ticks(self, notional_ticks: int, *, liquidity: str) -> int:
        bps = self.maker_fee_bps if liquidity == "maker" else self.taker_fee_bps
        return notional_ticks * bps // 10_000
