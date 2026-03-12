from aquant.strategy.base import Strategy
from aquant.indicators.sma import SMA


class SmaCrossStrategy(Strategy):
    """
    最简单的均线策略：

    - 短均线上穿长均线：买入
    - 短均线下穿长均线：卖出

    当前版本使用：
    - DataLine 访问数据
    - SMA 指标对象计算均线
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

        d = self.context.data.symbol(self.target_symbol)
        self.sma_short = SMA(d.close, period=self.short_window)
        self.sma_long = SMA(d.close, period=self.long_window)

    def on_bars(self, dt, bars, portfolio):
        short_value = self.sma_short[0]
        long_value = self.sma_long[0]

        # 历史不足时不交易
        if short_value is None or long_value is None:
            return

        pos = portfolio.get_position(self.target_symbol)

        if short_value > long_value and pos.qty == 0:
            self.buy(symbol=self.target_symbol, qty=100, dt=dt)

        elif short_value < long_value and pos.sellable_qty > 0:
            self.sell(symbol=self.target_symbol, qty=pos.sellable_qty, dt=dt)