from aquant.broker.order import Order
from aquant.data.bar import Bar
from aquant.rules.base import MarketRule


class SimpleMatcher:
    """
    最简单但结构更合理的撮合器。

    当前行为：
    1. 停牌不成交
    2. 支持从 MarketRule 获取价格边界（例如涨跌停）
    3. 市价单默认按 close 成交
    4. 限价单若价格落在 [low, high] 区间内，则成交
    5. 若限价超出涨跌停边界，则不成交
    6. 若当前 close 已在涨停/跌停位置，对市价单做保守处理：
       - 涨停时，买单不成交
       - 跌停时，卖单不成交

    这是一个“结构先行”的版本，
    后续可以继续扩展：
    - 一字板
    - 部分成交
    - 成交率模型
    - 更真实的盘口规则
    """

    def __init__(self, market_rule: MarketRule):
        self.market_rule = market_rule

    def match(self, order: Order, bar: Bar) -> tuple[bool, float]:
        """
        尝试撮合订单。

        返回：
        - matched: 是否成交
        - price: 成交价，未成交时返回 0.0
        """
        # 1. 停牌时不成交
        if bar.paused:
            return False, 0.0

        down_limit, up_limit = self.market_rule.get_price_limits(bar)

        # 2. 如果当前 close 已触及涨停，保守处理：买单不成交
        if up_limit is not None and bar.close >= up_limit and order.side == "BUY":
            return False, 0.0

        # 3. 如果当前 close 已触及跌停，保守处理：卖单不成交
        if down_limit is not None and bar.close <= down_limit and order.side == "SELL":
            return False, 0.0

        # 4. 市价单：按当前 close 成交
        if order.order_type == "MARKET":
            return True, bar.close

        # 5. 限价单
        if order.order_type == "LIMIT":
            if order.limit_price is None:
                return False, 0.0

            # 若超出涨跌停边界，直接不成交
            if down_limit is not None and order.limit_price < down_limit:
                return False, 0.0
            if up_limit is not None and order.limit_price > up_limit:
                return False, 0.0

            # 如果限价落在当根bar的价格区间内，则成交
            if bar.low <= order.limit_price <= bar.high:
                return True, order.limit_price

        return False, 0.0

if __name__ == "__main__":
    from datetime import datetime
    from aquant.broker.order import Order
    from aquant.data.bar import Bar
    from aquant.rules.cn_stock import CNStockRule
    from aquant.broker.matcher import SimpleMatcher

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

    limit_order = Order(
        symbol="600000.SH",
        side="BUY",
        qty=100,
        order_type="LIMIT",
        dt=datetime(2024, 1, 2),
        limit_price=10.2
    )

    print(matcher.match(limit_order, bar))