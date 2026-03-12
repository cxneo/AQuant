from datetime import datetime

from aquant.core.context import Context
from aquant.portfolio.portfolio import Portfolio
from aquant.data.bar import Bar
from aquant.indicators.sma import SMA


def test_sma_should_return_none_when_not_enough_history():
    portfolio = Portfolio(initial_cash=100000)
    context = Context(portfolio=portfolio)

    context.update_bars(datetime(2024, 1, 2), [
        Bar(datetime(2024, 1, 2), "600000.SH", 10, 10, 10, 10, 100000, prev_close=10)
    ])
    context.update_bars(datetime(2024, 1, 3), [
        Bar(datetime(2024, 1, 3), "600000.SH", 11, 11, 11, 11, 100000, prev_close=11)
    ])

    d = context.data.symbol("600000.SH")
    sma3 = SMA(d.close, period=3)

    assert sma3[0] is None


def test_sma_current_and_previous_values():
    portfolio = Portfolio(initial_cash=100000)
    context = Context(portfolio=portfolio)

    prices = [10, 11, 12, 13, 14]
    dates = [
        datetime(2024, 1, 2),
        datetime(2024, 1, 3),
        datetime(2024, 1, 4),
        datetime(2024, 1, 5),
        datetime(2024, 1, 8),
    ]

    for dt, price in zip(dates, prices):
        context.update_bars(dt, [
            Bar(dt, "600000.SH", price, price, price, price, 100000, prev_close=price)
        ])

    d = context.data.symbol("600000.SH")
    sma3 = SMA(d.close, period=3)

    assert sma3[0] == 13.0
    assert sma3[-1] == 12.0
    assert sma3.get(3) == [11.0, 12.0, 13.0]