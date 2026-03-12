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
from aquant.examples.ema_cross import EmaCrossStrategy
from aquant.rules.cn_stock import CNStockRule
from aquant.analyzers.returns import ReturnsAnalyzer
from aquant.analyzers.drawdown import DrawdownAnalyzer
from aquant.analyzers.trades import TradeStatsAnalyzer
from aquant.config.backtest import BacktestConfig
from aquant.config.broker import BrokerConfig


def main():
    backtest_cfg = BacktestConfig(
        name="ema_demo",
        initial_cash=100000,
        notes="EMA 示例"
    )

    broker_cfg = BrokerConfig(
        commission_rate=0.0003,
        tax_rate=0.001,
        lot_size=100
    )

    data = {
        datetime(2024, 1, 2): [Bar(datetime(2024, 1, 2), "600000.SH", 10.0, 10.2, 9.9, 10.0, 100000, prev_close=9.9)],
        datetime(2024, 1, 3): [Bar(datetime(2024, 1, 3), "600000.SH", 10.1, 10.3, 10.0, 10.1, 100000, prev_close=10.0)],
        datetime(2024, 1, 4): [Bar(datetime(2024, 1, 4), "600000.SH", 10.2, 10.4, 10.1, 10.2, 100000, prev_close=10.1)],
        datetime(2024, 1, 5): [Bar(datetime(2024, 1, 5), "600000.SH", 10.4, 10.6, 10.3, 10.5, 100000, prev_close=10.2)],
        datetime(2024, 1, 8): [Bar(datetime(2024, 1, 8), "600000.SH", 10.6, 10.8, 10.5, 10.7, 100000, prev_close=10.5)],
        datetime(2024, 1, 9): [Bar(datetime(2024, 1, 9), "600000.SH", 10.5, 10.6, 10.2, 10.3, 100000, prev_close=10.7)],
        datetime(2024, 1, 10): [Bar(datetime(2024, 1, 10), "600000.SH", 10.2, 10.3, 9.9, 10.0, 100000, prev_close=10.3)],
    }

    rule = CNStockRule()
    portfolio = Portfolio(initial_cash=backtest_cfg.initial_cash, market_rule=rule)
    context = Context(portfolio=portfolio)

    feed = DataFeed(data_by_dt=data)
    strategy = EmaCrossStrategy(
        context=context,
        target_symbol="600000.SH",
        short_window=3,
        long_window=5,
        lot_size=broker_cfg.lot_size,
    )

    broker = Broker(
        commission_model=CommissionModel(config=broker_cfg),
        matcher=SimpleMatcher(market_rule=rule),
        validator=OrderValidator(market_rule=rule)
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

    print("========== EMA Demo ==========")
    print(result.summary())

    print("\n========== Analyzer 结果 ==========")
    for name, value in result.analysis.items():
        print(name, "=>", value)


if __name__ == "__main__":
    main()