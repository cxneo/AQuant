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
from aquant.examples.buy_and_hold import BuyAndHoldStrategy
from aquant.rules.cn_stock import CNStockRule


def test_smoke_backtest_runs():
    data = {
        datetime(2024, 1, 2): [
            Bar(
                dt=datetime(2024, 1, 2),
                symbol="600000.SH",
                open=10.0,
                high=10.5,
                low=9.8,
                close=10.2,
                volume=100000,
                prev_close=10.0
            )
        ],
        datetime(2024, 1, 3): [
            Bar(
                dt=datetime(2024, 1, 3),
                symbol="600000.SH",
                open=10.3,
                high=10.8,
                low=10.1,
                close=10.7,
                volume=120000,
                prev_close=10.2
            )
        ],
    }

    rule = CNStockRule()
    portfolio = Portfolio(initial_cash=100000, market_rule=rule)
    context = Context(portfolio=portfolio)

    feed = DataFeed(data)
    strategy = BuyAndHoldStrategy(context=context, target_symbol="600000.SH", qty=100)

    broker = Broker(
        commission_model=CommissionModel(),
        matcher=SimpleMatcher(market_rule=rule),
        validator=OrderValidator(market_rule=rule)
    )

    engine = BacktestEngine(feed, strategy, broker, portfolio)
    result = engine.run()

    assert result.portfolio.get_position("600000.SH").qty == 100
    assert result.portfolio.total_equity() > 0
    assert len(result.history_nav) == 2