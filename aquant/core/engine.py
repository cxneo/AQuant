from aquant.data.feed import DataFeed
from aquant.strategy.base import Strategy
from aquant.broker.broker import Broker
from aquant.portfolio.portfolio import Portfolio
from aquant.core.result import BacktestResult


class BacktestEngine:
    """
    回测引擎。

    职责：
    - 推进数据
    - 更新 context（bars + extra_data）
    - 驱动策略
    - 提交订单
    - 撮合成交
    - 更新账户
    - 记录快照
    - 触发日终结转
    - 运行 analyzers
    - 返回 BacktestResult
    """

    def __init__(
        self,
        feed: DataFeed,
        strategy: Strategy,
        broker: Broker,
        portfolio: Portfolio,
        analyzers: list | None = None
    ):
        self.feed = feed
        self.strategy = strategy
        self.broker = broker
        self.portfolio = portfolio
        self.analyzers = analyzers or []
        self.analysis_results: dict = {}

    def run(self) -> BacktestResult:
        self.strategy.on_start()

        while not self.feed.eof():
            bars = self.feed.next_bars()
            dt = self.feed.current_dt()
            extra_data = self.feed.current_extra_data()

            # 1. 更新 context：bars + extra_data
            self.strategy.context.update_bars(dt, bars)
            self.strategy.context.update_extra_data(dt, extra_data)

            # 2. 更新账户中的最新价格
            for bar in bars:
                self.portfolio.update_last_price(bar.symbol, bar.close)

            # 3. 策略生成订单
            self.strategy.on_bars(dt, bars, self.portfolio)
            orders = self.strategy.drain_orders()

            # 4. 提交订单
            for order in orders:
                self.broker.submit_order(order, self.portfolio)

            # 5. 撮合成交
            fills = self.broker.match_orders(dt, bars)

            # 6. 更新账户
            for fill in fills:
                self.portfolio.on_fill(fill)

            # 7. 记录快照
            self.portfolio.snapshot(dt)

            # 8. 日终结转
            self.broker.end_of_day(self.portfolio)

        self.strategy.on_finish()

        for analyzer in self.analyzers:
            self.analysis_results[analyzer.name] = analyzer.analyze(self.portfolio)

        return BacktestResult(
            portfolio=self.portfolio,
            analysis=self.analysis_results,
            context=self.strategy.context,
        )