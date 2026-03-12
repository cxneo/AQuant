from aquant.broker.order import Order
from aquant.broker.fill import Fill
from aquant.broker.commission import CommissionModel
from aquant.broker.matcher import SimpleMatcher
from aquant.portfolio.portfolio import Portfolio
from aquant.data.bar import Bar


class Broker:
    """
    Broker 是“模拟券商”。

    它负责：
    - 接收订单
    - 做基础校验
    - 调用撮合器撮合
    - 生成 Fill

    它不负责：
    - 策略逻辑
    - 账户记账
    """

    def __init__(self, commission_model: CommissionModel, matcher: SimpleMatcher):
        self.commission_model = commission_model
        self.matcher = matcher
        self.active_orders: list[Order] = []

    def submit_order(self, order: Order, portfolio: Portfolio) -> None:
        """
        提交订单。

        第一阶段先做最基础校验：
        - 数量必须大于0
        - 卖出数量不能超过可卖数量
        """
        if order.qty <= 0:
            order.status = "REJECTED"
            return

        if order.side == "SELL":
            pos = portfolio.get_position(order.symbol)
            if order.qty > pos.sellable_qty:
                order.status = "REJECTED"
                return

        order.status = "SUBMITTED"
        self.active_orders.append(order)

    def match_orders(self, dt, bars: list[Bar]) -> list[Fill]:
        """
        用当前时点的行情去撮合所有待成交订单。
        """
        fills = []

        # 为了快速查找 symbol 对应的 bar，先构造映射
        bar_map = {bar.symbol: bar for bar in bars}

        remaining_orders = []

        for order in self.active_orders:
            bar = bar_map.get(order.symbol)

            # 如果当前时点没有这个标的的行情，则暂时保留订单
            if bar is None:
                remaining_orders.append(order)
                continue

            matched, price = self.matcher.match(order, bar)

            if matched:
                commission, tax = self.commission_model.calc(order.side, price, order.qty)

                fill = Fill(
                    order_id=order.order_id,
                    symbol=order.symbol,
                    side=order.side,
                    qty=order.qty,
                    price=price,
                    dt=dt,
                    commission=commission,
                    tax=tax
                )
                order.status = "FILLED"
                fills.append(fill)
            else:
                remaining_orders.append(order)

        self.active_orders = remaining_orders
        return fills

if __name__ == '__main__':
    from datetime import datetime
    from aquant.broker.broker import Broker
    from aquant.broker.order import Order
    from aquant.broker.commission import CommissionModel
    from aquant.broker.matcher import SimpleMatcher
    from aquant.portfolio.portfolio import Portfolio
    from aquant.data.bar import Bar

    portfolio = Portfolio(initial_cash=100000)
    broker = Broker(
        commission_model=CommissionModel(),
        matcher=SimpleMatcher()
    )

    order = Order(
        symbol="600000.SH",
        side="BUY",
        qty=100,
        order_type="MARKET",
        dt=datetime(2024, 1, 2)
    )

    broker.submit_order(order, portfolio)

    bars = [
        Bar(
            dt=datetime(2024, 1, 2),
            symbol="600000.SH",
            open=10.0,
            high=10.5,
            low=9.8,
            close=10.2,
            volume=100000
        )
    ]

    fills = broker.match_orders(datetime(2024, 1, 2), bars)
    print(fills)