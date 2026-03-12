from aquant.broker.order import Order
from aquant.core.context import Context


class Strategy:
    """
    策略基类。

    所有策略都应继承它，并重写：
    - on_start()
    - on_bars()
    - on_finish()

    设计原则：
    - 策略只负责生成订单
    - 策略不直接修改账户
    - 策略通过 context 获取历史数据和运行环境
    """

    def __init__(self, context: Context):
        self.context = context
        self._pending_orders: list[Order] = []

    def on_start(self):
        pass

    def on_bars(self, dt, bars, portfolio):
        pass

    def on_finish(self):
        pass

    def buy(self, symbol: str, qty: int, dt, limit_price=None):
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