from aquant.broker.order import Order
from aquant.portfolio.portfolio import Portfolio
from aquant.rules.base import MarketRule


class OrderValidator:
    """
    订单校验器。

    它的职责是：
    - 在订单进入 Broker 待成交队列之前，先做合法性检查
    - 把“能不能报单”与“能不能成交”分离

    它不负责：
    - 撮合
    - 记账
    - 生成 Fill

    设计上，它主要是对 MarketRule.validate_order() 的进一步封装。
    后续你也可以把更通用的校验逻辑放进这里。
    """

    def __init__(self, market_rule: MarketRule):
        self.market_rule = market_rule

    def validate(self, order: Order, portfolio: Portfolio) -> tuple[bool, str]:
        """
        校验订单是否合法。
        """
        return self.market_rule.validate_order(order, portfolio)