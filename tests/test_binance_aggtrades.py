from lob_sim.binance_aggtrades import (
    load_aggtrades_csv,
    parse_aggtrade_line,
    row_to_ticks,
)
from lob_sim.types import Side


def test_parse_aggtrade_line():
    line = "73079,0.00000879,3599.40000000,76360,76360,1757635650032083,False,True"
    r = parse_aggtrade_line(line)
    assert r.agg_id == 73079
    assert r.price == "0.00000879"
    assert r.is_buyer_maker is False


def test_row_to_ticks_buy_taker():
    r = parse_aggtrade_line(
        "73079,0.00000879,3599.40000000,76360,76360,1757635650032083,False,True"
    )
    px, q, side = row_to_ticks(r)
    assert side == Side.BUY
    assert px == 8790
    assert q == 35994000  # 3599.4 * 1e4 rounded


def test_load_sample_csv(tmp_path):
    p = tmp_path / "t.csv"
    p.write_text(
        "73079,0.00000879,3599.40000000,76360,76360,1757635650032083,False,True\n"
        "73086,0.00000870,1794.20000000,76367,76367,1757637559396098,True,True\n"
    )
    rows = load_aggtrades_csv(str(p))
    assert len(rows) == 2
    assert rows[1].is_buyer_maker is True
