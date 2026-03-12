from collections import defaultdict
from aquant.data.bar import Bar
from aquant.data.portal import DataPortal
from aquant.portfolio.portfolio import Portfolio


class Context:
    """
    策略运行上下文。

    作用：
    - 给策略提供统一访问入口
    - 维护历史 bar 缓存
    - 记录当前时间
    - 提供账户引用
    - 提供统一数据访问层 context.data
    """

    def __init__(self, portfolio: Portfolio):
        self.portfolio = portfolio
        self.current_dt = None

        # 每个 symbol 对应的历史 bars
        self.bar_history: dict[str, list[Bar]] = defaultdict(list)

        # 数据访问层
        self.data = DataPortal(context=self)

    def update_bars(self, dt, bars: list[Bar]) -> None:
        """
        更新当前时点和历史 bar 缓存。
        """
        self.current_dt = dt
        for bar in bars:
            self.bar_history[bar.symbol].append(bar)

    def history(self, symbol: str, n: int) -> list[Bar]:
        """
        获取某个标的最近 n 根 bar。
        """
        return self.bar_history.get(symbol, [])[-n:]

    def latest_bar(self, symbol: str) -> Bar | None:
        """
        获取某个标的最新一根 bar。
        """
        bars = self.bar_history.get(symbol, [])
        if not bars:
            return None
        return bars[-1]

if __name__ == "__main__":
    from datetime import datetime
    from aquant.core.context import Context
    from aquant.portfolio.portfolio import Portfolio
    from aquant.data.bar import Bar

    portfolio = Portfolio(initial_cash=100000)
    context = Context(portfolio=portfolio)

    context.update_bars(datetime(2024, 1, 2), [
        Bar(datetime(2024, 1, 2), "600000.SH", 10.0, 10.2, 9.9, 10.0, 100000, prev_close=9.8)
    ])
    context.update_bars(datetime(2024, 1, 3), [
        Bar(datetime(2024, 1, 3), "600000.SH", 10.1, 10.3, 10.0, 10.2, 120000, prev_close=10.0)
    ])

    # 查询式
    print("current close:", context.data.current("600000.SH", "close"))
    print("history close:", context.data.history("600000.SH", "close", 2))

    # line 风格
    close_line = context.data.line("600000.SH", "close")
    print("close[0]:", close_line[0])
    print("close[-1]:", close_line[-1])
    print("close.get(2):", close_line.get(2))

    # symbol 视图风格
    d = context.data.symbol("600000.SH")
    print("d.close[0]:", d.close[0])
    print("d.prev_close[0]:", d.prev_close[0])
    print("d.volume.get(2):", d.volume.get(2))