from datetime import datetime

from aquant.data.bar import Bar
from aquant.data.feed import DataFeed
from aquant.broker.commission import CommissionModel
from aquant.broker.matcher import SimpleMatcher
from aquant.broker.broker import Broker
from aquant.portfolio.portfolio import Portfolio
from aquant.core.engine import BacktestEngine
from aquant.examples.buy_and_hold import BuyAndHoldStrategy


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
                volume=100000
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
                volume=120000
            )
        ],
    }

    feed = DataFeed(data)
    strategy = BuyAndHoldStrategy(target_symbol="600000.SH", qty=100)
    broker = Broker(
        commission_model=CommissionModel(),
        matcher=SimpleMatcher()
    )
    portfolio = Portfolio(initial_cash=100000)

    engine = BacktestEngine(feed, strategy, broker, portfolio)
    result = engine.run()

    # 基本断言：回测成功运行并持有仓位
    assert result.get_position("600000.SH").qty == 100
    assert result.total_equity() > 0
    assert len(result.history_nav) == 2