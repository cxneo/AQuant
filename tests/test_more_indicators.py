from datetime import datetime

from aquant.core.context import Context
from aquant.portfolio.portfolio import Portfolio
from aquant.data.bar import Bar
from aquant.indicators.ema import EMA
from aquant.indicators.rsi import RSI
from aquant.indicators.atr import ATR


def build_context_with_prices(prices):
    portfolio = Portfolio(initial_cash=100000)
    context = Context(portfolio=portfolio)

    base_dates = [
        datetime(2024, 1, 2),
        datetime(2024, 1, 3),
        datetime(2024, 1, 4),
        datetime(2024, 1, 5),
        datetime(2024, 1, 8),
        datetime(2024, 1, 9),
        datetime(2024, 1, 10),
    ]

    for dt, price in zip(base_dates, prices):
        context.update_bars(dt, [
            Bar(dt, "600000.SH", price, price, price, price, 100000, prev_close=price)
        ])
    return context


def test_ema_should_return_values():
    context = build_context_with_prices([10, 11, 12, 13, 14])
    d = context.data.symbol("600000.SH")
    ema3 = EMA(d.close, period=3)

    assert ema3[0] is not None
    assert ema3[-1] is not None
    assert ema3[0] > ema3[-1]


def test_rsi_should_be_between_0_and_100():
    context = build_context_with_prices([10, 11, 12, 11, 13, 14])
    d = context.data.symbol("600000.SH")
    rsi3 = RSI(d.close, period=3)

    value = rsi3[0]
    assert value is not None
    assert 0 <= value <= 100


def test_atr_should_return_positive_value():
    portfolio = Portfolio(initial_cash=100000)
    context = Context(portfolio=portfolio)

    bars = [
        Bar(datetime(2024, 1, 2), "600000.SH", 10, 11, 9, 10, 100000, prev_close=9.5),
        Bar(datetime(2024, 1, 3), "600000.SH", 10, 12, 10, 11, 100000, prev_close=10),
        Bar(datetime(2024, 1, 4), "600000.SH", 11, 13, 11, 12, 100000, prev_close=11),
        Bar(datetime(2024, 1, 5), "600000.SH", 12, 14, 12, 13, 100000, prev_close=12),
    ]

    for bar in bars:
        context.update_bars(bar.dt, [bar])

    d = context.data.symbol("600000.SH")
    atr3 = ATR(d.high, d.low, d.prev_close, period=3)

    value = atr3[0]
    assert value is not None
    assert value > 0