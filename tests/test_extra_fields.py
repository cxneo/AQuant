from datetime import datetime

from aquant.core.context import Context
from aquant.portfolio.portfolio import Portfolio
from aquant.data.bar import Bar


def test_context_should_store_extra_data_history():
    portfolio = Portfolio(initial_cash=100000)
    context = Context(portfolio=portfolio)

    context.update_extra_data(datetime(2024, 1, 2), {
        "600000.SH": {"market_cap": 1000, "factor_score": 0.8}
    })
    context.update_extra_data(datetime(2024, 1, 3), {
        "600000.SH": {"market_cap": 1100, "factor_score": 0.9}
    })

    assert context.extra_history["600000.SH"]["market_cap"] == [1000, 1100]
    assert context.extra_history["600000.SH"]["factor_score"] == [0.8, 0.9]


def test_data_portal_should_read_bar_and_extra_fields_together():
    portfolio = Portfolio(initial_cash=100000)
    context = Context(portfolio=portfolio)

    context.update_bars(datetime(2024, 1, 2), [
        Bar(datetime(2024, 1, 2), "600000.SH", 10.0, 10.2, 9.9, 10.0, 100000, prev_close=9.8)
    ])
    context.update_extra_data(datetime(2024, 1, 2), {
        "600000.SH": {"market_cap": 1000, "factor_score": 0.8}
    })

    d = context.data.symbol("600000.SH")

    assert d.close[0] == 10.0
    assert d.market_cap[0] == 1000
    assert d.factor_score[0] == 0.8


def test_data_portal_should_return_extra_history_window():
    portfolio = Portfolio(initial_cash=100000)
    context = Context(portfolio=portfolio)

    context.update_extra_data(datetime(2024, 1, 2), {
        "600000.SH": {"factor_score": 0.8}
    })
    context.update_extra_data(datetime(2024, 1, 3), {
        "600000.SH": {"factor_score": 0.9}
    })

    d = context.data.symbol("600000.SH")
    assert d.factor_score.get(2) == [0.8, 0.9]