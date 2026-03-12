from aquant.strategy.base import Strategy


class SmaCrossStrategy(Strategy):
    """
    最简单的均线策略：

    - 短均线上穿长均线：买入
    - 短均线下穿长均线：卖出

    当前版本使用 DataLine / DataSymbolView 风格访问数据。
    """

    def __init__(
        self,
        context,
        target_symbol: str,
        short_window: int = 3,
        long_window: int = 5,
        lot_size: int = 100,
    ):
        super().__init__(context=context, lot_size=lot_size)
        self.target_symbol = target_symbol
        self.short_window = short_window
        self.long_window = long_window

    def on_bars(self, dt, bars, portfolio):
        d = self.context.data.symbol(self.target_symbol)
        closes = d.close.get(self.long_window)

        if len(closes) < self.long_window:
            return

        short_ma = sum(closes[-self.short_window:]) / self.short_window
        long_ma = sum(closes[-self.long_window:]) / self.long_window

        pos = portfolio.get_position(self.target_symbol)

        if short_ma > long_ma and pos.qty == 0:
            self.buy(symbol=self.target_symbol, qty=100, dt=dt)

        elif short_ma < long_ma and pos.sellable_qty > 0:
            self.sell(symbol=self.target_symbol, qty=pos.sellable_qty, dt=dt)