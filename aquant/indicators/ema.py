from aquant.indicators.base import LineIndicator


class EMA(LineIndicator):
    """
    Exponential Moving Average，指数移动平均。

    特点：
    - 对最新数据更敏感
    - 常用于趋势跟踪和金叉死叉

    当前实现：
    - 若历史不足 period，则返回 None
    - 用窗口内数据递推计算 EMA
    """

    def _calculate_ema(self, values: list[float]) -> float | None:
        """
        对一段完整序列计算 EMA。
        第一项用该序列前 period 个值的简单均值初始化。
        """
        if len(values) < self.period:
            return None

        multiplier = 2 / (self.period + 1)

        # 初始 EMA 用前 period 个值的 SMA
        ema = sum(values[:self.period]) / self.period

        # 从第 period 个值开始递推
        for price in values[self.period:]:
            ema = (price - ema) * multiplier + ema

        return ema

    def _calculate_at_offset(self, offset: int):
        """
        计算某个 offset 下的 EMA 值。
        """
        need = self.period + abs(offset)
        series = self.line.get(need)

        if len(series) < need:
            return None

        end = len(series) + offset if offset < 0 else len(series)
        if end <= 0:
            return None

        window = series[:end]
        return self._calculate_ema(window)

if __name__ == "__main__":
    from datetime import datetime
    from aquant.core.context import Context
    from aquant.portfolio.portfolio import Portfolio
    from aquant.data.bar import Bar
    from aquant.indicators.ema import EMA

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
    ema3 = EMA(d.close, period=3)

    print("EMA[0]:", ema3[0])
    print("EMA[-1]:", ema3[-1])