from aquant.rules.base import MarketRule
from aquant.broker.order import Order
from aquant.portfolio.portfolio import Portfolio
from aquant.portfolio.position import Position
from aquant.data.bar import Bar


class CNStockRule(MarketRule):
    """
    A股现货规则（当前版本）。

    当前实现：
    1. 数量必须大于0
    2. 买入数量必须是100股整数倍
    3. 卖出不能超过可卖数量
    4. 买入后当天不可卖（T+1）
    5. 日终后将 today_buy_qty 转为 sellable_qty
    6. 涨跌停边界基于 prev_close 计算（当前简化为 10%）
    """

    def validate_order(self, order: Order, portfolio: Portfolio) -> tuple[bool, str]:
        if order.qty <= 0:
            return False, "委托数量必须大于0"

        if order.side == "BUY":
            if order.qty % 100 != 0:
                return False, "A股买入数量必须是100股整数倍"

        if order.side == "SELL":
            pos = portfolio.get_position(order.symbol)
            if order.qty > pos.sellable_qty:
                return False, "卖出数量超过当前可卖数量"

        if order.order_type == "LIMIT":
            if order.limit_price is None:
                return False, "限价单必须提供 limit_price"
            if order.limit_price <= 0:
                return False, "限价单价格必须大于0"

        return True, ""

    def on_buy_fill(self, position: Position, fill_qty: int) -> None:
        position.today_buy_qty += fill_qty

    def on_end_of_day(self, portfolio: Portfolio) -> None:
        for pos in portfolio.positions.values():
            if pos.today_buy_qty > 0:
                pos.sellable_qty += pos.today_buy_qty
                pos.today_buy_qty = 0

    def get_price_limits(self, bar: Bar) -> tuple[float | None, float | None]:
        """
        基于昨收价计算涨跌停边界。

        当前简化为：
        - 跌停 = prev_close * 0.9
        - 涨停 = prev_close * 1.1

        如果 prev_close 缺失，则返回 (None, None)，表示暂不做涨跌停限制。
        """
        if bar.prev_close is None or bar.prev_close <= 0:
            return None, None

        down_limit = round(bar.prev_close * 0.9, 2)
        up_limit = round(bar.prev_close * 1.1, 2)
        return down_limit, up_limit

if __name__ == "__main__":
    from datetime import datetime
    from aquant.rules.cn_stock import CNStockRule
    from aquant.data.bar import Bar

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

    print(rule.get_price_limits(bar))