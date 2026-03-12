from aquant.broker.order import Order
from aquant.broker.fill import Fill
from aquant.broker.commission import CommissionModel
from aquant.broker.matcher import SimpleMatcher
from aquant.broker.validator import OrderValidator
from aquant.portfolio.portfolio import Portfolio
from aquant.data.bar import Bar


class Broker:
    """
    Broker 是模拟券商。

    它负责：
    - 接收订单
    - 通过 OrderValidator 校验订单
    - 通过 Matcher 撮合
    - 生成 Fill
    - 调用日终结转

    Broker 本身不定义市场规则细节。
    """

    def __init__(
        self,
        commission_model: CommissionModel,
        matcher: SimpleMatcher,
        validator: OrderValidator
    ):
        self.commission_model = commission_model
        self.matcher = matcher
        self.validator = validator
        self.active_orders: list[Order] = []

    def submit_order(self, order: Order, portfolio: Portfolio) -> None:
        """
        提交订单，先交给 Validator 校验。
        """
        valid, reason = self.validator.validate(order, portfolio)

        if not valid:
            order.status = "REJECTED"
            print(f"[Broker] 订单被拒绝: {reason} | order={order}")
            return

        order.status = "SUBMITTED"
        self.active_orders.append(order)

    def match_orders(self, dt, bars: list[Bar]) -> list[Fill]:
        fills = []
        bar_map = {bar.symbol: bar for bar in bars}
        remaining_orders = []

        for order in self.active_orders:
            bar = bar_map.get(order.symbol)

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
                # 合法但当前未成交的订单继续保留
                remaining_orders.append(order)

        self.active_orders = remaining_orders
        return fills

    def end_of_day(self, portfolio: Portfolio) -> None:
        """
        日终结转交给市场规则处理。
        """
        self.validator.market_rule.on_end_of_day(portfolio)

if __name__ == "__main__":
    from datetime import datetime
    from aquant.broker.broker import Broker
    from aquant.broker.order import Order
    from aquant.broker.commission import CommissionModel
    from aquant.broker.matcher import SimpleMatcher
    from aquant.rules.cn_stock import CNStockRule
    from aquant.portfolio.portfolio import Portfolio
    rule = CNStockRule()
    portfolio = Portfolio(initial_cash=100000, market_rule=rule)

    broker = Broker(
        commission_model=CommissionModel(),
        matcher=SimpleMatcher(),
        market_rule=rule
    )

    # 非100股整数倍买入，应被拒绝
    order = Order(
        symbol="600000.SH",
        side="BUY",
        qty=150,
        order_type="MARKET",
        dt=datetime(2024, 1, 2)
    )

    broker.submit_order(order, portfolio)
    print("订单状态:", order.status)
    print("待成交订单数:", len(broker.active_orders))