from aquant.rules.base import MarketRule
from aquant.broker.order import Order
from aquant.portfolio.portfolio import Portfolio
from aquant.portfolio.position import Position


class CNStockRule(MarketRule):
    """
    A股现货规则（第一版，先实现最核心约束）。

    当前实现：
    1. 数量必须大于0
    2. 买入数量必须是100股整数倍
    3. 卖出不能超过可卖数量
    4. 买入后当天不可卖（T+1）
    5. 日终后，将 today_buy_qty 转为 sellable_qty

    后续可继续扩展：
    - 零股卖出
    - 涨跌停
    - 停牌
    - ST / 创业板 / 科创板差异
    """

    def validate_order(self, order: Order, portfolio: Portfolio) -> tuple[bool, str]:
        """
        校验 A 股订单是否合法。
        """
        # 1. 数量必须 > 0
        if order.qty <= 0:
            return False, "委托数量必须大于0"

        # 2. 买入数量必须为100股整数倍
        if order.side == "BUY":
            if order.qty % 100 != 0:
                return False, "A股买入数量必须是100股整数倍"

        # 3. 卖出数量不能超过可卖数量
        if order.side == "SELL":
            pos = portfolio.get_position(order.symbol)
            if order.qty > pos.sellable_qty:
                return False, "卖出数量超过当前可卖数量"

        return True, ""

    def on_buy_fill(self, position: Position, fill_qty: int) -> None:
        """
        A股 T+1：
        买入后当天不可卖，因此不增加 sellable_qty，
        而是记入 today_buy_qty，等日终结转。
        """
        position.today_buy_qty += fill_qty

    def on_end_of_day(self, portfolio: Portfolio) -> None:
        """
        日终结转：
        把 today_buy_qty 转成 sellable_qty。
        """
        for pos in portfolio.positions.values():
            if pos.today_buy_qty > 0:
                pos.sellable_qty += pos.today_buy_qty
                pos.today_buy_qty = 0

if __name__ == "__main__":
    from datetime import datetime
    from aquant.rules.cn_stock import CNStockRule
    from aquant.broker.order import Order
    from aquant.portfolio.portfolio import Portfolio

    rule = CNStockRule()
    portfolio = Portfolio(initial_cash=100000)

    # 非100股整数倍买入
    order1 = Order(
        symbol="600000.SH",
        side="BUY",
        qty=150,
        order_type="MARKET",
        dt=datetime(2024, 1, 2)
    )

    print(rule.validate_order(order1, portfolio))

    # 合法买入
    order2 = Order(
        symbol="600000.SH",
        side="BUY",
        qty=100,
        order_type="MARKET",
        dt=datetime(2024, 1, 2)
    )

    print(rule.validate_order(order2, portfolio))