from aquant.strategy.base import Strategy


class StepRebalanceStrategy(Strategy):
    """
    一个用于验证 order_target_percent / rebalance 的示例策略。

    行为：
    - 第1次运行：调到 50% 仓位
    - 第2次运行：调到 80% 仓位
    - 第3次运行：调到 0% 仓位（尝试清仓）
    """

    def __init__(self, context, target_symbol: str):
        super().__init__(context=context)
        self.target_symbol = target_symbol
        self.step = 0

    def on_bars(self, dt, bars, portfolio):
        price_map = {bar.symbol: bar.close for bar in bars}

        if self.target_symbol not in price_map:
            return

        if self.step == 0:
            self.rebalance(
                targets={self.target_symbol: 0.5},
                price_map=price_map,
                dt=dt
            )
            self.step = 1
            return

        if self.step == 1:
            self.rebalance(
                targets={self.target_symbol: 0.8},
                price_map=price_map,
                dt=dt
            )
            self.step = 2
            return

        if self.step == 2:
            self.rebalance(
                targets={},
                price_map=price_map,
                dt=dt
            )
            self.step = 3
            return

if __name__ == '__main__':
    from datetime import datetime

    from aquant.data.bar import Bar
    from aquant.data.feed import DataFeed
    from aquant.broker.commission import CommissionModel
    from aquant.broker.matcher import SimpleMatcher
    from aquant.broker.validator import OrderValidator
    from aquant.broker.broker import Broker
    from aquant.portfolio.portfolio import Portfolio
    from aquant.core.engine import BacktestEngine
    from aquant.core.context import Context
    from aquant.examples.rebalance_strategy import StepRebalanceStrategy
    from aquant.rules.cn_stock import CNStockRule


    def main():
        data = {
            datetime(2024, 1, 2): [
                Bar(datetime(2024, 1, 2), "600000.SH", 10.0, 10.2, 9.9, 10.0, 100000, prev_close=9.9)
            ],
            datetime(2024, 1, 3): [
                Bar(datetime(2024, 1, 3), "600000.SH", 10.1, 10.3, 10.0, 10.2, 100000, prev_close=10.0)
            ],
            datetime(2024, 1, 4): [
                Bar(datetime(2024, 1, 4), "600000.SH", 10.2, 10.5, 10.1, 10.4, 100000, prev_close=10.2)
            ],
            datetime(2024, 1, 5): [
                Bar(datetime(2024, 1, 5), "600000.SH", 10.3, 10.6, 10.2, 10.5, 100000, prev_close=10.4)
            ],
        }

        rule = CNStockRule()
        portfolio = Portfolio(initial_cash=100000, market_rule=rule)
        context = Context(portfolio=portfolio)

        feed = DataFeed(data)
        strategy = StepRebalanceStrategy(context=context, target_symbol="600000.SH")

        matcher = SimpleMatcher(market_rule=rule)
        validator = OrderValidator(market_rule=rule)

        broker = Broker(
            commission_model=CommissionModel(),
            matcher=matcher,
            validator=validator
        )

        engine = BacktestEngine(
            feed=feed,
            strategy=strategy,
            broker=broker,
            portfolio=portfolio
        )

        result = engine.run()

        print("========== Rebalance 回测结果 ==========")
        print("最终现金:", result.cash)
        print("最终总市值:", result.total_market_value())
        print("最终总权益:", result.total_equity())
        print("持仓详情:", result.positions)
        print("净值快照:")
        for row in result.history_nav:
            print(row)


    if __name__ == "__main__":
        main()