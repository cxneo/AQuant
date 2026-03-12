from datetime import datetime

from aquant.core.context import Context
from aquant.portfolio.portfolio import Portfolio
from aquant.data.bar import Bar


def test_data_line_index_and_get():
    portfolio = Portfolio(initial_cash=100000)
    context = Context(portfolio=portfolio)

    context.update_bars(datetime(2024, 1, 2), [
        Bar(datetime(2024, 1, 2), "600000.SH", 10.0, 10.2, 9.9, 10.0, 100000, prev_close=9.8)
    ])
    context.update_bars(datetime(2024, 1, 3), [
        Bar(datetime(2024, 1, 3), "600000.SH", 10.1, 10.3, 10.0, 10.2, 120000, prev_close=10.0)
    ])

    close = context.data.line("600000.SH", "close")

    assert close[0] == 10.2
    assert close[-1] == 10.0
    assert close.get(2) == [10.0, 10.2]


def test_data_symbol_view():
    portfolio = Portfolio(initial_cash=100000)
    context = Context(portfolio=portfolio)

    context.update_bars(datetime(2024, 1, 2), [
        Bar(datetime(2024, 1, 2), "600000.SH", 10.0, 10.2, 9.9, 10.0, 100000, prev_close=9.8, paused=False)
    ])

    d = context.data.symbol("600000.SH")

    assert d.close[0] == 10.0
    assert d.prev_close[0] == 9.8
    assert d.paused[0] is False


def test_data_line_should_return_none_when_not_enough_history():
    portfolio = Portfolio(initial_cash=100000)
    context = Context(portfolio=portfolio)

    context.update_bars(datetime(2024, 1, 2), [
        Bar(datetime(2024, 1, 2), "600000.SH", 10.0, 10.2, 9.9, 10.0, 100000, prev_close=9.8)
    ])

    close = context.data.line("600000.SH", "close")

    assert close[0] == 10.0
    assert close[-1] is None