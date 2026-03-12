from aquant.broker.order import Order
from aquant.broker.fill import Fill
from aquant.broker.commission import CommissionModel
from aquant.broker.matcher import SimpleMatcher
from aquant.portfolio.portfolio import Portfolio
from aquant.data.bar import Bar
from aquant.rules.base import MarketRule


class Broker:
    """
    Broker 是模拟券商。

    它负责：
    - 接收订单
    - 调用 MarketRule 校验订单
    - 调用 Matcher 撮合
    - 生成 Fill

    注意：
    - Broker 不自己定义市场规则
    - 市场规则由注入的 MarketRule 决定
    """

    def __init__(
        self,
        commission_model: CommissionModel,
        matcher: SimpleMatcher,
        market_rule: MarketRule
    ):
        self.commission_model = commission_model
        self.matcher = matcher
        self.market_rule = market_rule
        self.active_orders: list[Order] = []

    def submit_order(self, order: Order, portfolio: Portfolio) -> None:
        """
        提交订单，先由市场规则统一校验。
        """
        valid, reason = self.market_rule.validate_order(order, portfolio)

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
                remaining_orders.append(order)

        self.active_orders = remaining_orders
        return fills

    def end_of_day(self, portfolio: Portfolio) -> None:
        """
        日终时由规则系统执行结转。
        """
        self.market_rule.on_end_of_day(portfolio)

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