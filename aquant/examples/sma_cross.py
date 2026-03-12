from aquant.strategy.base import Strategy


class SmaCrossStrategy(Strategy):
    """
    最简单的均线策略：

    - 短均线上穿长均线：买入
    - 短均线下穿长均线：卖出

    这里为了保持逻辑简单：
    - 只处理单标的
    - 有仓位时不重复买
    - 无仓位时不卖
    """

    def __init__(self, context, target_symbol: str, short_window: int = 3, long_window: int = 5):
        super().__init__(context=context)
        self.target_symbol = target_symbol
        self.short_window = short_window
        self.long_window = long_window

    def on_bars(self, dt, bars, portfolio):
        history = self.context.history(self.target_symbol, self.long_window)

        # 历史数据不足时，直接返回
        if len(history) < self.long_window:
            return

        closes = [bar.close for bar in history]

        short_ma = sum(closes[-self.short_window:]) / self.short_window
        long_ma = sum(closes[-self.long_window:]) / self.long_window

        pos = portfolio.get_position(self.target_symbol)

        # 金叉逻辑（简化版：短均线 > 长均线且当前无仓）
        if short_ma > long_ma and pos.qty == 0:
            self.buy(symbol=self.target_symbol, qty=100, dt=dt)

        # 死叉逻辑（简化版：短均线 < 长均线且当前有可卖仓）
        elif short_ma < long_ma and pos.sellable_qty > 0:
            self.sell(symbol=self.target_symbol, qty=pos.sellable_qty, dt=dt)