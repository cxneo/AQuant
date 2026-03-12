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

    def _round_down_to_lot(self, qty: int, lot_size: int = 100) -> int:
        """
        将数量按最小交易单位向下取整。

        对 A 股普通买入来说，通常按 100 股整数倍。
        例如：
        - 356 -> 300
        - 100 -> 100
        - 99  -> 0
        """
        if qty <= 0:
            return 0
        return (qty // lot_size) * lot_size

    def order_target_value(self, symbol: str, target_value: float, price: float, dt) -> None:
        """
        将某个标的调整到目标市值。

        参数：
        - symbol: 标的代码
        - target_value: 目标市值（元）
        - price: 当前参考价格
        - dt: 当前时间

        逻辑：
        1. 计算当前持仓市值
        2. 计算目标与当前之间的差额
        3. 差额 > 0 则买入
        4. 差额 < 0 则卖出
        5. 买入按100股向下取整
        6. 卖出不超过当前可卖数量
        """
        if price <= 0:
            return

        portfolio = self.context.portfolio
        pos = portfolio.get_position(symbol)

        current_value = pos.qty * price
        diff_value = target_value - current_value

        # 需要买入
        if diff_value > 0:
            raw_qty = int(diff_value / price)
            buy_qty = self._round_down_to_lot(raw_qty, lot_size=100)

            if buy_qty > 0:
                self.buy(symbol=symbol, qty=buy_qty, dt=dt)

        # 需要卖出
        elif diff_value < 0:
            raw_qty = int(abs(diff_value) / price)

            # 卖出数量不能超过当前可卖数量
            sell_qty = min(raw_qty, pos.sellable_qty)

            # 当前版本先不对卖出做100股强取整
            # 后面如要细化零股卖出/整手规则，再单独升级
            if sell_qty > 0:
                self.sell(symbol=symbol, qty=sell_qty, dt=dt)

    def order_target_percent(self, symbol: str, target_percent: float, price: float, dt) -> None:
        """
        将某个标的调整到目标仓位比例。

        参数：
        - symbol: 标的代码
        - target_percent: 目标仓位，例如 0.2 表示 20%
        - price: 当前参考价格
        - dt: 当前时间
        """
        portfolio = self.context.portfolio
        total_equity = portfolio.total_equity()
        target_value = total_equity * target_percent
        self.order_target_value(symbol=symbol, target_value=target_value, price=price, dt=dt)

    def rebalance(self, targets: dict[str, float], price_map: dict[str, float], dt) -> None:
        """
        按目标仓位比例对多个标的进行调仓。

        参数：
        - targets: 目标仓位字典，例如 {"600000.SH": 0.5, "000001.SZ": 0.5}
        - price_map: 当前价格字典，例如 {"600000.SH": 10.0, "000001.SZ": 12.0}
        - dt: 当前时间

        当前版本简化逻辑：
        1. 当前持有但不在 targets 中的标的，尝试调到 0
        2. targets 中的标的，按目标权重调仓
        """
        portfolio = self.context.portfolio

        # 先处理当前持仓中不在目标列表里的标的
        current_symbols = list(portfolio.positions.keys())
        for symbol in current_symbols:
            if symbol not in targets and symbol in price_map:
                self.order_target_percent(symbol, 0.0, price_map[symbol], dt)

        # 再处理目标组合中的标的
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

if __name__ == '__main__':
    from datetime import datetime
    from aquant.strategy.base import Strategy
    from aquant.core.context import Context
    from aquant.portfolio.portfolio import Portfolio


    class DemoStrategy(Strategy):
        pass


    portfolio = Portfolio(initial_cash=100000)
    context = Context(portfolio=portfolio)
    strategy = DemoStrategy(context=context)

    print("356 ->", strategy._round_down_to_lot(356))
    print("99 ->", strategy._round_down_to_lot(99))

    strategy.order_target_value(
        symbol="600000.SH",
        target_value=10500,
        price=10.0,
        dt=datetime(2024, 1, 2)
    )

    orders = strategy.drain_orders()
    print(orders)