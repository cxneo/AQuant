from aquant.data.feed import DataFeed
from aquant.strategy.base import Strategy
from aquant.broker.broker import Broker
from aquant.portfolio.portfolio import Portfolio


class BacktestEngine:
    """
    回测引擎。

    职责：
    - 推进数据
    - 驱动策略
    - 提交订单
    - 撮合成交
    - 更新账户
    - 记录快照
    - 触发日终结转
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
        self.strategy.on_start()

        while not self.feed.eof():
            bars = self.feed.next_bars()
            dt = self.feed.current_dt()

            # 1. 更新最新价格
            for bar in bars:
                self.portfolio.update_last_price(bar.symbol, bar.close)

            # 2. 策略生成订单
            self.strategy.on_bars(dt, bars, self.portfolio)
            orders = self.strategy.drain_orders()

            # 3. 提交订单
            for order in orders:
                self.broker.submit_order(order, self.portfolio)

            # 4. 撮合成交
            fills = self.broker.match_orders(dt, bars)

            # 5. 更新账户
            for fill in fills:
                self.portfolio.on_fill(fill)

            # 6. 记录快照
            self.portfolio.snapshot(dt)

            # 7. 日终结转（例如 T+1 把 today_buy_qty -> sellable_qty）
            self.broker.end_of_day(self.portfolio)

        self.strategy.on_finish()
        return self.portfolio