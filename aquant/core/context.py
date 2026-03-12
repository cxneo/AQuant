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
    - 维护扩展字段历史 extra_history

    extra_history 结构：
        extra_history[symbol][field] = [v1, v2, v3, ...]
    """

    def __init__(self, portfolio: Portfolio):
        self.portfolio = portfolio
        self.current_dt = None

        # 每个 symbol 对应的历史 bars
        self.bar_history: dict[str, list[Bar]] = defaultdict(list)

        # 每个 symbol 对应的扩展字段历史
        self.extra_history: dict[str, dict[str, list]] = defaultdict(lambda: defaultdict(list))

        # 数据访问层
        self.data = DataPortal(context=self)

    def update_bars(self, dt, bars: list[Bar]) -> None:
        """
        更新当前时点和历史 bar 缓存。
        """
        self.current_dt = dt
        for bar in bars:
            self.bar_history[bar.symbol].append(bar)

    def update_extra_data(self, dt, extra_data: dict[str, dict[str, object]]) -> None:
        """
        更新当前时点的扩展字段。

        参数示例：
        extra_data = {
            "600000.SH": {
                "market_cap": 123456789,
                "industry": "bank",
                "factor_score": 0.91,
            },
            "000001.SZ": {
                "market_cap": 223456789,
                "industry": "bank",
                "factor_score": 0.88,
            }
        }

        约定：
        - 调用方应保证 extra_data 的推进顺序与 bars 一致
        - 如果某个 symbol 某个字段当前时点缺失，就不会追加值
        """
        self.current_dt = dt

        for symbol, field_map in extra_data.items():
            for field, value in field_map.items():
                self.extra_history[symbol][field].append(value)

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

    portfolio = Portfolio(initial_cash=100000)
    context = Context(portfolio=portfolio)

    context.update_extra_data(datetime(2024, 1, 2), {
        "600000.SH": {
            "market_cap": 1000,
            "industry": "bank",
            "factor_score": 0.8,
        }
    })

    context.update_extra_data(datetime(2024, 1, 3), {
        "600000.SH": {
            "market_cap": 1100,
            "industry": "bank",
            "factor_score": 0.9,
        }
    })

    print(context.extra_history["600000.SH"]["market_cap"])
    print(context.extra_history["600000.SH"]["industry"])
    print(context.extra_history["600000.SH"]["factor_score"])