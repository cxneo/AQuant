from aquant.broker.order import Order


class Strategy:
    """
    策略基类。

    子类应该重写：
    - on_start()
    - on_bars()
    - on_finish()

    Strategy 只负责产生订单，不负责记账。
    """

    def __init__(self):
        self._pending_orders: list[Order] = []

    def on_start(self):
        """
        回测开始时调用一次。
        """
        pass

    def on_bars(self, dt, bars, portfolio):
        """
        每个时点调用一次。
        子类应重写该方法来实现策略逻辑。
        """
        pass

    def on_finish(self):
        """
        回测结束时调用一次。
        """
        pass

    def buy(self, symbol: str, qty: int, dt, limit_price=None):
        """
        生成买单。
        """
        order = Order(
            symbol=symbol,
            side="BUY",
            qty=qty,
            order_type="LIMIT" if limit_price is not None else "MARKET",
            dt=dt,
            limit_price=limit_price
        )
        self._pending_orders.append(order)

    def sell(self, symbol: str, qty: int, dt, limit_price=None):
        """
        生成卖单。
        """
        order = Order(
            symbol=symbol,
            side="SELL",
            qty=qty,
            order_type="LIMIT" if limit_price is not None else "MARKET",
            dt=dt,
            limit_price=limit_price
        )
        self._pending_orders.append(order)

    def drain_orders(self):
        """
        取出当前轮生成的所有订单，并清空缓存。
        """
        orders = self._pending_orders[:]
        self._pending_orders.clear()
        return orders

if __name__ == "__main__":
    from datetime import datetime
    from aquant.strategy.base import Strategy


    class DemoStrategy(Strategy):
        def on_bars(self, dt, bars, portfolio):
            self.buy("600000.SH", 100, dt)


    s = DemoStrategy()
    s.on_bars(datetime(2024, 1, 2), [], None)
    orders = s.drain_orders()

    print(orders)
    print(s.drain_orders())