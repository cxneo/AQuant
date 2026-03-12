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
from aquant.analyzers.returns import ReturnsAnalyzer
from aquant.analyzers.drawdown import DrawdownAnalyzer
from aquant.analyzers.trades import TradeStatsAnalyzer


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

    analyzers = [
        ReturnsAnalyzer(),
        DrawdownAnalyzer(),
        TradeStatsAnalyzer(),
    ]

    engine = BacktestEngine(
        feed=feed,
        strategy=strategy,
        broker=broker,
        portfolio=portfolio,
        analyzers=analyzers
    )

    result = engine.run()

    print("========== Rebalance 回测结果 ==========")
    print("最终现金:", result.cash)
    print("最终总市值:", result.total_market_value())
    print("最终总权益:", result.total_equity())
    print("持仓详情:", result.positions)

    print("\n========== Analyzer 结果 ==========")
    for name, value in engine.analysis_results.items():
        print(name, "=>", value)

    print("\n========== 净值快照 ==========")
    for row in result.history_nav:
        print(row)


if __name__ == "__main__":
    main()