from aquant.broker.order import Order
from aquant.portfolio.portfolio import Portfolio
from aquant.portfolio.position import Position
from aquant.data.bar import Bar


class MarketRule:
    """
    市场规则基类。

    职责：
    - 定义订单合法性规则
    - 定义买入成交后的账户状态变化
    - 定义日终结转逻辑
    - 定义价格限制规则（例如涨跌停）

    这样未来不同市场/品种都可以通过继承来扩展。
    """

    def validate_order(self, order: Order, portfolio: Portfolio) -> tuple[bool, str]:
        """
        校验订单是否合法。
        基类默认只检查数量 > 0。
        """
        if order.qty <= 0:
            return False, "委托数量必须大于0"
        return True, ""

    def on_buy_fill(self, position: Position, fill_qty: int) -> None:
        """
        买入成交后，如何处理 sellable_qty / today_buy_qty。
        基类默认 T+0。
        """
        position.sellable_qty += fill_qty

    def on_end_of_day(self, portfolio: Portfolio) -> None:
        """
        日终结转逻辑。
        基类默认不做任何处理。
        """
        pass

    def get_price_limits(self, bar: Bar) -> tuple[float | None, float | None]:
        """
        返回当前 bar 对应的跌停价、涨停价。

        返回格式：
        - (down_limit, up_limit)

        如果某市场/品种/日期没有涨跌停限制，可以返回 (None, None)。

        基类默认：无涨跌停限制。
        """
        return None, None