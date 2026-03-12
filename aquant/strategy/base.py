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
    - lot_size 作为执行层相关参数，由外部传入
    """

    def __init__(self, context: Context, lot_size: int = 100):
        self.context = context
        self.lot_size = lot_size
        self._pending_orders: list[Order] = []

    def on_start(self):
        pass

    def on_bars(self, dt, bars, portfolio):
        pass

    def on_finish(self):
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

    def _round_down_to_lot(self, qty: int, lot_size: int | None = None) -> int:
        """
        将数量按最小交易单位向下取整。
        """
        actual_lot_size = lot_size if lot_size is not None else self.lot_size

        if qty <= 0:
            return 0
        return (qty // actual_lot_size) * actual_lot_size

    def order_target_value(self, symbol: str, target_value: float, price: float, dt) -> None:
        """
        将某个标的调整到目标市值。
        """
        if price <= 0:
            return

        portfolio = self.context.portfolio
        pos = portfolio.get_position(symbol)

        current_value = pos.qty * price
        diff_value = target_value - current_value

        if diff_value > 0:
            raw_qty = int(diff_value / price)
            buy_qty = self._round_down_to_lot(raw_qty)

            if buy_qty > 0:
                self.buy(symbol=symbol, qty=buy_qty, dt=dt)

        elif diff_value < 0:
            raw_qty = int(abs(diff_value) / price)
            sell_qty = min(raw_qty, pos.sellable_qty)

            if sell_qty > 0:
                self.sell(symbol=symbol, qty=sell_qty, dt=dt)

    def order_target_percent(self, symbol: str, target_percent: float, price: float, dt) -> None:
        """
        将某个标的调整到目标仓位比例。
        """
        portfolio = self.context.portfolio
        total_equity = portfolio.total_equity()
        target_value = total_equity * target_percent
        self.order_target_value(symbol=symbol, target_value=target_value, price=price, dt=dt)

    def rebalance(self, targets: dict[str, float], price_map: dict[str, float], dt) -> None:
        """
        按目标仓位比例对多个标的进行调仓。
        """
        portfolio = self.context.portfolio

        current_symbols = list(portfolio.positions.keys())
        for symbol in current_symbols:
            if symbol not in targets and symbol in price_map:
                self.order_target_percent(symbol, 0.0, price_map[symbol], dt)

        for symbol, target_percent in targets.items():
            price = price_map.get(symbol)
            if price is None or price <= 0:
                continue
            self.order_target_percent(symbol, target_percent, price, dt)

    def drain_orders(self):
        """
        取出当前轮生成的所有订单，并清空缓存。
        """
        orders = self._pending_orders[:]
        self._pending_orders.clear()
        return orders