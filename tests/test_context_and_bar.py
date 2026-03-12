from datetime import datetime

from aquant.core.context import Context
from aquant.portfolio.portfolio import Portfolio
from aquant.data.bar import Bar
from aquant.rules.cn_stock import CNStockRule


def test_context_should_store_bar_history():
    portfolio = Portfolio(initial_cash=100000)
    context = Context(portfolio=portfolio)

    bar1 = Bar(datetime(2024, 1, 2), "600000.SH", 10.0, 10.2, 9.9, 10.0, 100000, prev_close=9.9)
    bar2 = Bar(datetime(2024, 1, 3), "600000.SH", 10.1, 10.3, 10.0, 10.2, 100000, prev_close=10.0)

    context.update_bars(datetime(2024, 1, 2), [bar1])
    context.update_bars(datetime(2024, 1, 3), [bar2])

    history = context.history("600000.SH", 2)

    assert len(history) == 2
    assert history[0].close == 10.0
    assert history[1].close == 10.2
    assert context.latest_bar("600000.SH").close == 10.2


def test_cn_stock_rule_should_use_prev_close_for_price_limits():
    rule = CNStockRule()

    bar = Bar(
        dt=datetime(2024, 1, 2),
        symbol="600000.SH",
        open=10.0,
        high=10.5,
        low=9.8,
        close=10.2,
        volume=100000,
        prev_close=10.0
    )

    down_limit, up_limit = rule.get_price_limits(bar)

    assert down_limit == 9.0
    assert up_limit == 11.0