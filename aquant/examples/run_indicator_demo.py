from datetime import datetime

from aquant.core.context import Context
from aquant.indicators.sma import SMA
from aquant.portfolio.portfolio import Portfolio
from aquant.data.bar import Bar


def main():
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

    print("close.get(5):", d.close.get(5))
    print("sma3[0]:", sma3[0])
    print("sma3[-1]:", sma3[-1])
    print("sma3.get(3):", sma3.get(3))


if __name__ == "__main__":
    main()