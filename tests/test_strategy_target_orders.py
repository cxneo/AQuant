from datetime import datetime

from aquant.strategy.base import Strategy
from aquant.core.context import Context
from aquant.portfolio.portfolio import Portfolio
from aquant.broker.fill import Fill
from aquant.rules.cn_stock import CNStockRule


class DemoStrategy(Strategy):
    pass


def test_round_down_to_lot():
    portfolio = Portfolio(initial_cash=100000)
    context = Context(portfolio=portfolio)
    strategy = DemoStrategy(context=context)

    assert strategy._round_down_to_lot(356) == 300
    assert strategy._round_down_to_lot(100) == 100
    assert strategy._round_down_to_lot(99) == 0


def test_order_target_value_should_generate_buy_order():
    portfolio = Portfolio(initial_cash=100000)
    context = Context(portfolio=portfolio)
    strategy = DemoStrategy(context=context)

    strategy.order_target_value(
        symbol="600000.SH",
        target_value=10500,
        price=10.0,
        dt=datetime(2024, 1, 2)
    )

    orders = strategy.drain_orders()
    assert len(orders) == 1
    assert orders[0].side == "BUY"
    assert orders[0].qty == 1000


def test_order_target_percent_should_generate_buy_order():
    portfolio = Portfolio(initial_cash=100000)
    context = Context(portfolio=portfolio)
    strategy = DemoStrategy(context=context)

    strategy.order_target_percent(
        symbol="600000.SH",
        target_percent=0.2,
        price=10.0,
        dt=datetime(2024, 1, 2)
    )

    orders = strategy.drain_orders()
    assert len(orders) == 1
    assert orders[0].side == "BUY"
    assert orders[0].qty == 2000


def test_order_target_value_should_generate_sell_order_based_on_sellable_qty():
    rule = CNStockRule()
    portfolio = Portfolio(initial_cash=100000, market_rule=rule)
    context = Context(portfolio=portfolio)
    strategy = DemoStrategy(context=context)

    # 模拟一笔买入，并做日终结转，让仓位变成可卖
    buy_fill = Fill(
        order_id="o1",
        symbol="600000.SH",
        side="BUY",
        qty=1000,
        price=10.0,
        dt=datetime(2024, 1, 2),
        commission=0.0,
        tax=0.0
    )
    portfolio.on_fill(buy_fill)
    rule.on_end_of_day(portfolio)

    # 当前持仓1000股，价格10元，市值10000
    # 目标市值5000 => 应卖出500股
    strategy.order_target_value(
        symbol="600000.SH",
        target_value=5000,
        price=10.0,
        dt=datetime(2024, 1, 3)
    )

    orders = strategy.drain_orders()
    assert len(orders) == 1
    assert orders[0].side == "SELL"
    assert orders[0].qty == 500