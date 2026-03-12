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
from aquant.examples.sma_cross import SmaCrossStrategy
from aquant.rules.cn_stock import CNStockRule


def main():
    data = {
        datetime(2024, 1, 2): [
            Bar(datetime(2024, 1, 2), "600000.SH", 10.0, 10.2, 9.9, 10.0, 100000, prev_close=9.9)
        ],
        datetime(2024, 1, 3): [
            Bar(datetime(2024, 1, 3), "600000.SH", 10.1, 10.3, 10.0, 10.1, 100000, prev_close=10.0)
        ],
        datetime(2024, 1, 4): [
            Bar(datetime(2024, 1, 4), "600000.SH", 10.2, 10.4, 10.1, 10.2, 100000, prev_close=10.1)
        ],
        datetime(2024, 1, 5): [
            Bar(datetime(2024, 1, 5), "600000.SH", 10.4, 10.6, 10.3, 10.5, 100000, prev_close=10.2)
        ],
        datetime(2024, 1, 8): [
            Bar(datetime(2024, 1, 8), "600000.SH", 10.6, 10.8, 10.5, 10.7, 100000, prev_close=10.5)
        ],
        datetime(2024, 1, 9): [
            Bar(datetime(2024, 1, 9), "600000.SH", 10.5, 10.6, 10.2, 10.3, 100000, prev_close=10.7)
        ],
        datetime(2024, 1, 10): [
            Bar(datetime(2024, 1, 10), "600000.SH", 10.2, 10.3, 9.9, 10.0, 100000, prev_close=10.3)
        ],
    }

    rule = CNStockRule()

    portfolio = Portfolio(initial_cash=100000, market_rule=rule)
    context = Context(portfolio=portfolio)

    feed = DataFeed(data)
    strategy = SmaCrossStrategy(
        context=context,
        target_symbol="600000.SH",
        short_window=3,
        long_window=5
    )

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

    print("========== SMA 回测结果 ==========")
    print("最终现金:", result.cash)
    print("最终总市值:", result.total_market_value())
    print("最终总权益:", result.total_equity())
    print("持仓详情:", result.positions)
    print("净值快照:")
    for row in result.history_nav:
        print(row)


if __name__ == "__main__":
    main()