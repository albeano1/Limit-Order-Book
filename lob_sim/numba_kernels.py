"""
Optional Numba kernels for hot numeric paths.

Install: ``pip install numba`` (see pyproject optional-dependencies).
"""

from __future__ import annotations

import numpy as np

try:
    from numba import njit
except ImportError:  # pragma: no cover

    def njit(_func=None, **_kwargs):
        def decorator(fn):
            return fn

        if _func is not None:
            return decorator(_func)
        return decorator


@njit(cache=True)
def vwap_from_fills(prices: np.ndarray, qtys: np.ndarray) -> float:
    """VWAP in tick space; prices and qtys same length."""
    num = 0.0
    den = 0.0
    for i in range(prices.shape[0]):
        num += prices[i] * qtys[i]
        den += qtys[i]
    if den == 0.0:
        return np.nan
    return num / den


@njit(cache=True)
def slippage_ticks_buy(vwap: float, mid: float) -> float:
    return vwap - mid


@njit(cache=True)
def slippage_ticks_sell(vwap: float, mid: float) -> float:
    return mid - vwap
