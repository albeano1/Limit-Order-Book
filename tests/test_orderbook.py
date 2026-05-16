import numpy as np
import pytest

from lob_sim.algo_exec import TWAPSchedule, VWAPSchedule, vwap_child_orders
from lob_sim.orderbook import OrderBook
from lob_sim.replay import DepthSnapshotEvent, apply_snapshot, replay_orders
from lob_sim.types import Order, OrderKind, Side


def test_limit_cross_walks_best_prices_first():
    ob = OrderBook()
    ob.submit(Order(1, Side.SELL, OrderKind.LIMIT, 3, limit_price=105), fee_taker_bps=10)
    ob.submit(Order(2, Side.SELL, OrderKind.LIMIT, 2, limit_price=106), fee_taker_bps=10)
    r = ob.submit(Order(3, Side.BUY, OrderKind.LIMIT, 4, limit_price=106), fee_taker_bps=10)
    assert r.remaining_qty == 0
    assert [(f.price, f.qty) for f in r.fills] == [(105, 3), (106, 1)]
    assert ob.best_ask() == 106
    assert ob.best_bid() is None
    assert sum(f.qty for f in r.fills) == 4


def test_market_buy_walks_book():
    ob = OrderBook()
    ob.submit(Order(1, Side.SELL, OrderKind.LIMIT, 2, limit_price=100), fee_taker_bps=10)
    ob.submit(Order(2, Side.SELL, OrderKind.LIMIT, 3, limit_price=101), fee_taker_bps=10)
    r = ob.submit(Order(3, Side.BUY, OrderKind.MARKET, 4), fee_taker_bps=10)
    assert [(f.price, f.qty) for f in r.fills] == [(100, 2), (101, 2)]
    assert ob.best_ask() == 101
    assert ob.depth_side(Side.SELL, 5)[0] == (101, 1)


def test_snapshot_reset():
    ob = OrderBook()
    apply_snapshot(
        ob,
        DepthSnapshotEvent(0, bids=[(50, 10)], asks=[(52, 10)]),
    )
    assert ob.best_bid() == 50
    assert ob.best_ask() == 52
    assert ob.spread_ticks() == 2


def test_replay_deterministic():
    ob = OrderBook()
    orders = [
        Order(1, Side.SELL, OrderKind.LIMIT, 5, limit_price=200),
        Order(2, Side.BUY, OrderKind.MARKET, 3),
    ]
    replay_orders(ob, orders, fee_taker_bps=0)
    assert ob.best_ask() == 200
    assert ob.depth_side(Side.SELL, 1)[0][1] == 2


def test_twap_sum():
    tw = TWAPSchedule(100, 7, Side.SELL)
    assert sum(tw.slice_quantities()) == 100


def test_vwap_weights():
    vw = VWAPSchedule(100, np.array([1.0, 3.0, 1.0]), Side.BUY)
    assert sum(vw.slice_quantities()) == 100
    kids = vwap_child_orders(vw, start_order_id=1)
    assert sum(o.qty for o in kids) == 100


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
