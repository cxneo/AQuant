from datetime import datetime

from aquant.broker.order import Order
from aquant.broker.matcher import SimpleMatcher
from aquant.broker.validator import OrderValidator
from aquant.data.bar import Bar
from aquant.rules.cn_stock import CNStockRule
from aquant.portfolio.portfolio import Portfolio


def test_limit_order_should_match_when_price_in_bar_range():
    rule = CNStockRule()
    matcher = SimpleMatcher(market_rule=rule)

    bar = Bar(
        dt=datetime(2024, 1, 2),
        symbol="600000.SH",
        open=10.0,
        high=10.5,
        low=9.8,
        close=10.0,
        volume=100000
    )

    order = Order(
        symbol="600000.SH",
        side="BUY",
        qty=100,
        order_type="LIMIT",
        dt=datetime(2024, 1, 2),
        limit_price=10.2
    )

    matched, price = matcher.match(order, bar)
    assert matched is True
    assert price == 10.2


def test_limit_order_should_not_match_when_price_outside_bar_range():
    rule = CNStockRule()
    matcher = SimpleMatcher(market_rule=rule)

    bar = Bar(
        dt=datetime(2024, 1, 2),
        symbol="600000.SH",
        open=10.0,
        high=10.5,
        low=9.8,
        close=10.0,
        volume=100000
    )

    order = Order(
        symbol="600000.SH",
        side="BUY",
        qty=100,
        order_type="LIMIT",
        dt=datetime(2024, 1, 2),
        limit_price=10.8
    )

    matched, price = matcher.match(order, bar)
    assert matched is False
    assert price == 0.0


def test_paused_bar_should_not_match_any_order():
    rule = CNStockRule()
    matcher = SimpleMatcher(market_rule=rule)

    bar = Bar(
        dt=datetime(2024, 1, 2),
        symbol="600000.SH",
        open=10.0,
        high=10.5,
        low=9.8,
        close=10.0,
        volume=100000,
        paused=True
    )

    order = Order(
        symbol="600000.SH",
        side="BUY",
        qty=100,
        order_type="MARKET",
        dt=datetime(2024, 1, 2)
    )

    matched, price = matcher.match(order, bar)
    assert matched is False
    assert price == 0.0


def test_validator_should_reject_invalid_lot_size():
    rule = CNStockRule()
    validator = OrderValidator(market_rule=rule)
    portfolio = Portfolio(initial_cash=100000, market_rule=rule)

    order = Order(
        symbol="600000.SH",
        side="BUY",
        qty=150,
        order_type="MARKET",
        dt=datetime(2024, 1, 2)
    )

    valid, reason = validator.validate(order, portfolio)
    assert valid is False
    assert "100股整数倍" in reason


def test_validator_should_reject_limit_order_without_price():
    rule = CNStockRule()
    validator = OrderValidator(market_rule=rule)
    portfolio = Portfolio(initial_cash=100000, market_rule=rule)

    order = Order(
        symbol="600000.SH",
        side="BUY",
        qty=100,
        order_type="LIMIT",
        dt=datetime(2024, 1, 2),
        limit_price=None
    )

    valid, reason = validator.validate(order, portfolio)
    assert valid is False
    assert "limit_price" in reason