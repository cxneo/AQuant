from collections import defaultdict
from aquant.data.bar import Bar
from aquant.portfolio.portfolio import Portfolio


class Context:
    """
    策略运行上下文。

    作用：
    - 给策略提供统一访问入口
    - 维护历史 bar 缓存
    - 记录当前时间
    - 提供账户引用

    未来可以继续扩展：
    - universe
    - factor 数据
    - 参数配置
    - 交易日历
    - 日志器
    """

    def __init__(self, portfolio: Portfolio):
        self.portfolio = portfolio
        self.current_dt = None

        # 使用 defaultdict(list) 存储每个 symbol 的历史 bars
        self.bar_history: dict[str, list[Bar]] = defaultdict(list)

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

        如果历史不足 n 根，则返回当前已有的全部。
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

    bars = [
        Bar(datetime(2024, 1, 2), "600000.SH", 10, 10.5, 9.8, 10.2, 100000, prev_close=10.0),
        Bar(datetime(2024, 1, 3), "600000.SH", 10.3, 10.8, 10.1, 10.7, 120000, prev_close=10.2),
    ]

    context.update_bars(datetime(2024, 1, 2), [bars[0]])
    context.update_bars(datetime(2024, 1, 3), [bars[1]])

    print("当前时间:", context.current_dt)
    print("最近1根:", context.history("600000.SH", 1))
    print("最近2根:", context.history("600000.SH", 2))
    print("最新bar:", context.latest_bar("600000.SH"))