from aquant.broker.order import Order
from aquant.portfolio.portfolio import Portfolio
from aquant.portfolio.position import Position


class MarketRule:
    """
    市场规则基类。

    设计目标：
    - 把“市场特有规则”从 Broker 中剥离出来
    - 让 Broker 只处理订单生命周期，不处理市场差异
    - 让不同市场/品种通过继承这个类来扩展

    例如后面可以有：
    - CNStockRule
    - CNETFRule
    - CNFutureRule
    """

    def validate_order(self, order: Order, portfolio: Portfolio) -> tuple[bool, str]:
        """
        校验订单是否合法。

        返回：
        - valid: True / False
        - reason: 不合法时的原因

        基类默认只做最宽松校验：
        - 数量必须大于0
        """
        if order.qty <= 0:
            return False, "委托数量必须大于0"

        return True, ""

    def on_buy_fill(self, position: Position, fill_qty: int) -> None:
        """
        买入成交后，如何更新持仓中的“可卖数量”和“今日买入数量”。

        不同市场规则不同：
        - T+0 市场：买入后立即可卖
        - T+1 市场：买入后当天不可卖，记到 today_buy_qty

        基类默认按 T+0 处理。
        """
        position.sellable_qty += fill_qty

    def on_end_of_day(self, portfolio: Portfolio) -> None:
        """
        日终结转逻辑。

        有些市场在日终需要把 today_buy_qty 转成 sellable_qty。
        基类默认什么都不做。
        """
        pass