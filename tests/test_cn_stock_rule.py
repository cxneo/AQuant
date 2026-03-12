from datetime import datetime

from aquant.rules.cn_stock import CNStockRule
from aquant.portfolio.portfolio import Portfolio
from aquant.broker.fill import Fill
from aquant.broker.order import Order


def test_cn_stock_buy_should_not_be_sellable_same_day():
    rule = CNStockRule()
    portfolio = Portfolio(initial_cash=100000, market_rule=rule)

    # 模拟当天买入成交
    buy_fill = Fill(
        order_id="o1",
        symbol="600000.SH",
        side="BUY",
        qty=100,
        price=10.0,
        dt=datetime(2024, 1, 2),
        commission=0.3,
        tax=0.0
    )

    portfolio.on_fill(buy_fill)
    pos = portfolio.get_position("600000.SH")

    # 当天买入后，不可卖
    assert pos.qty == 100
    assert pos.sellable_qty == 0
    assert pos.today_buy_qty == 100

    # 当天直接卖出，应被规则拒绝
    sell_order = Order(
        symbol="600000.SH",
        side="SELL",
        qty=100,
        order_type="MARKET",
        dt=datetime(2024, 1, 2)
    )

    valid, reason = rule.validate_order(sell_order, portfolio)
    assert valid is False
    assert "可卖数量" in reason


def test_cn_stock_position_should_be_sellable_next_day_after_eod():
    rule = CNStockRule()
    portfolio = Portfolio(initial_cash=100000, market_rule=rule)

    buy_fill = Fill(
        order_id="o1",
        symbol="600000.SH",
        side="BUY",
        qty=100,
        price=10.0,
        dt=datetime(2024, 1, 2),
        commission=0.3,
        tax=0.0
    )

    portfolio.on_fill(buy_fill)

    # 日终结转
    rule.on_end_of_day(portfolio)

    pos = portfolio.get_position("600000.SH")

    # 次日可卖
    assert pos.qty == 100
    assert pos.sellable_qty == 100
    assert pos.today_buy_qty == 0