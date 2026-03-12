from aquant.strategy.base import Strategy


class DataLineDemoStrategy(Strategy):
    """
    用于验证 DataLine / DataSymbolView 的策略。

    行为：
    - 如果 close[0] > prev_close[0] 且当前无仓，则买入
    - 如果 close[0] < prev_close[0] 且有可卖仓位，则卖出
    - 如果 paused[0] 为 True，则跳过
    """

    def __init__(self, context, target_symbol: str, lot_size: int = 100):
        super().__init__(context=context, lot_size=lot_size)
        self.target_symbol = target_symbol

    def on_bars(self, dt, bars, portfolio):
        d = self.context.data.symbol(self.target_symbol)

        paused = d.paused[0]
        close = d.close[0]
        prev_close = d.prev_close[0]

        if paused is None or close is None or prev_close is None:
            return

        if paused:
            return

        pos = portfolio.get_position(self.target_symbol)

        if close > prev_close and pos.qty == 0:
            self.buy(symbol=self.target_symbol, qty=100, dt=dt)

        elif close < prev_close and pos.sellable_qty > 0:
            self.sell(symbol=self.target_symbol, qty=pos.sellable_qty, dt=dt)