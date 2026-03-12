from aquant.data.feed import DataFeed
from aquant.strategy.base import Strategy
from aquant.broker.broker import Broker
from aquant.portfolio.portfolio import Portfolio


class BacktestEngine:
    """
    回测引擎。

    它是整个系统的“调度器”，负责串联：
    - DataFeed
    - Strategy
    - Broker
    - Portfolio

    但它本身不做策略逻辑、不做撮合细节、不做账户记账。
    """

    def __init__(
        self,
        feed: DataFeed,
        strategy: Strategy,
        broker: Broker,
        portfolio: Portfolio
    ):
        self.feed = feed
        self.strategy = strategy
        self.broker = broker
        self.portfolio = portfolio

    def run(self) -> Portfolio:
        """
        回测主循环。
        """
        self.strategy.on_start()

        while not self.feed.eof():
            # 1. 取当前时点所有 bar
            bars = self.feed.next_bars()
            dt = self.feed.current_dt()

            # 2. 更新账户中各持仓的最新价格（盯市）
            for bar in bars:
                self.portfolio.update_last_price(bar.symbol, bar.close)

            # 3. 让策略看到当前时点行情
            self.strategy.on_bars(dt, bars, self.portfolio)

            # 4. 取出策略这一轮生成的订单
            orders = self.strategy.drain_orders()

            # 5. 订单提交给 Broker
            for order in orders:
                self.broker.submit_order(order, self.portfolio)

            # 6. Broker 用当前行情撮合
            fills = self.broker.match_orders(dt, bars)

            # 7. 成交结果更新到 Portfolio
            for fill in fills:
                self.portfolio.on_fill(fill)

            # 8. 记录账户快照
            self.portfolio.snapshot(dt)

        self.strategy.on_finish()
        return self.portfolio