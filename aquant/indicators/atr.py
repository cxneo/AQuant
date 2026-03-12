from aquant.indicators.base import Indicator


class ATR(Indicator):
    """
    Average True Range，平均真实波幅。

    说明：
    - ATR 依赖 high / low / prev_close 三条 line
    - 不再直接继承 LineIndicator，因为它不是单输入 line
    """

    def __init__(self, high_line, low_line, prev_close_line, period: int):
        self.high_line = high_line
        self.low_line = low_line
        self.prev_close_line = prev_close_line
        self.period = period

    def _true_range_at_offset(self, offset: int):
        high = self.high_line[offset]
        low = self.low_line[offset]
        prev_close = self.prev_close_line[offset]

        if high is None or low is None or prev_close is None:
            return None

        tr = max(
            high - low,
            abs(high - prev_close),
            abs(low - prev_close),
        )
        return tr

    def __getitem__(self, idx: int):
        if idx > 0:
            raise IndexError("Positive index is not supported for ATR. Use 0 or negative indices.")

        trs = self.get(self.period + abs(idx))
        if len(trs) < self.period + abs(idx):
            return None

        end = len(trs) + idx if idx < 0 else len(trs)
        start = end - self.period
        if start < 0 or end <= 0:
            return None

        window = trs[start:end]
        if len(window) < self.period or any(v is None for v in window):
            return None

        return sum(window) / self.period

    def get(self, size: int) -> list:
        if size <= 0:
            return []

        values = []
        for offset in range(-(size - 1), 1):
            values.append(self._true_range_at_offset(offset))
        return values

if __name__ == "__main__":
    from datetime import datetime
    from aquant.core.context import Context
    from aquant.portfolio.portfolio import Portfolio
    from aquant.data.bar import Bar
    from aquant.indicators.atr import ATR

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

    print("ATR[0]:", atr3[0])