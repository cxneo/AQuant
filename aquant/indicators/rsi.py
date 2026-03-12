from aquant.indicators.base import LineIndicator


class RSI(LineIndicator):
    """
    Relative Strength Index，相对强弱指标。

    当前实现：
    - 采用最常见的简化版本
    - 若历史不足 period + 1，则返回 None
    """

    def _calculate_at_offset(self, offset: int):
        need = self.period + 1 + abs(offset)
        series = self.line.get(need)

        if len(series) < need:
            return None

        end = len(series) + offset if offset < 0 else len(series)
        start = 0
        prices = series[start:end]

        if len(prices) < self.period + 1:
            return None

        gains = []
        losses = []

        for i in range(1, len(prices)):
            diff = prices[i] - prices[i - 1]
            if diff > 0:
                gains.append(diff)
                losses.append(0.0)
            else:
                gains.append(0.0)
                losses.append(abs(diff))

        avg_gain = sum(gains[-self.period:]) / self.period
        avg_loss = sum(losses[-self.period:]) / self.period

        if avg_loss == 0:
            return 100.0

        rs = avg_gain / avg_loss
        rsi = 100 - (100 / (1 + rs))
        return rsi

if __name__ == "__main__":
    from datetime import datetime
    from aquant.core.context import Context
    from aquant.portfolio.portfolio import Portfolio
    from aquant.data.bar import Bar
    from aquant.indicators.rsi import RSI

    portfolio = Portfolio(initial_cash=100000)
    context = Context(portfolio=portfolio)

    prices = [10, 11, 12, 11, 13, 14]
    dates = [
        datetime(2024, 1, 2),
        datetime(2024, 1, 3),
        datetime(2024, 1, 4),
        datetime(2024, 1, 5),
        datetime(2024, 1, 8),
        datetime(2024, 1, 9),
    ]

    for dt, price in zip(dates, prices):
        context.update_bars(dt, [
            Bar(dt, "600000.SH", price, price, price, price, 100000, prev_close=price)
        ])

    d = context.data.symbol("600000.SH")
    rsi3 = RSI(d.close, period=3)

    print("RSI[0]:", rsi3[0])