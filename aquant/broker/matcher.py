from aquant.broker.order import Order
from aquant.data.bar import Bar


class SimpleMatcher:
    """
    最简单的撮合器。

    第一阶段先做“bar 级别撮合”：
    - 市价单：按当前 bar.close 成交
    - 限价单：如果限价落在 [low, high] 区间内，则认为成交
    - 停牌：不成交

    这是一个最小可运行版本，
    后面再逐步扩展到更贴近 A 股实际的撮合逻辑。
    """

    def match(self, order: Order, bar: Bar) -> tuple[bool, float]:
        """
        尝试撮合一个订单。

        返回：
        - matched: 是否成交
        - price: 成交价（如果未成交则返回 0.0）
        """
        # 停牌无法成交
        if bar.paused:
            return False, 0.0

        # 市价单：直接按收盘价成交
        if order.order_type == "MARKET":
            return True, bar.close

        # 限价单：若限价落在当根K线价格区间内，则认为成交
        if order.order_type == "LIMIT":
            if order.limit_price is not None and bar.low <= order.limit_price <= bar.high:
                return True, order.limit_price

        return False, 0.0

if __name__ == "__main__":
    from datetime import datetime
    from aquant.broker.order import Order
    from aquant.data.bar import Bar
    from aquant.broker.matcher import SimpleMatcher

    matcher = SimpleMatcher()

    bar = Bar(
        dt=datetime(2024, 1, 2),
        symbol="600000.SH",
        open=10.0,
        high=10.5,
        low=9.8,
        close=10.2,
        volume=100000
    )

    market_order = Order(
        symbol="600000.SH",
        side="BUY",
        qty=100,
        order_type="MARKET",
        dt=datetime(2024, 1, 2)
    )

    limit_order = Order(
        symbol="600000.SH",
        side="BUY",
        qty=100,
        order_type="LIMIT",
        dt=datetime(2024, 1, 2),
        limit_price=10.1
    )

    print(matcher.match(market_order, bar))
    print(matcher.match(limit_order, bar))