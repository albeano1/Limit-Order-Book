# Limit order book and market microstructure simulator

Python-first LOB with integer tick prices, price-time priority, market and limit orders, stochastic latency, taker/maker fee model, spread and slippage metrics, optional Numba kernels, and hooks for historical replay and execution algos (TWAP / VWAP).

## Quick start

```bash
cd "/Users/seannickerson/Limit order"
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python examples/run_sim.py
```

Optional acceleration:

```bash
pip install -e ".[numba]"
```

## Architecture

| Module | Role |
|--------|------|
| `lob_sim/orderbook.py` | `OrderBook`: bids/asks, matching, `reset_from_depth` for snapshots |
| `lob_sim/execution.py` | `LatencyModel`, `CostModel` |
| `lob_sim/simulator.py` | Pending orders, clock steps, pre-trade mid for slippage |
| `lob_sim/stats.py` | Spread samples, VWAP slippage vs mid |
| `lob_sim/replay.py` | Snapshot apply, CSV loader factory, `replay_orders` |
| `lob_sim/algo_exec.py` | `TWAPSchedule`, `VWAPSchedule` |
| `lob_sim/market_maker.py` | `InventorySkewMM` stylized quotes |
| `lob_sim/numba_kernels.py` | JIT helpers when Numba is installed |

## Systems and performance path

1. Correctness and clarity in pure Python (`OrderBook`).
2. Vectorized analytics with NumPy (`stats`).
3. JIT numeric helpers with Numba (`numba_kernels`).
4. Next steps for C++ / Rust: rewrite matching inner loop behind a small C API (pybind11) or Rust extension (PyO3), keep Python orchestration and replay I/O.

## Data sources (stretch: replay)

- [Binance public data](https://data.binance.vision/) — historical depth and trades.
- [Nasdaq market data](https://data.nasdaq.com/) — ITCH / equities feeds (licensed).
- [Polygon.io](https://polygon.io/) — aggregates and tick history (API key).

Wire CSV or Parquet into `replay.make_csv_loader` by mapping rows to `Order` or build delta streams that call `OrderBook.submit` in timestamp order.

## License

MIT (add a `LICENSE` file if you open-source the repo).
