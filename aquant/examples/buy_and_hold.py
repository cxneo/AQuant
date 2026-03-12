from aquant.strategy.base import Strategy


class BuyAndHoldStrategy(Strategy):
    """
    最简单的买入持有策略：
    第一次看到目标标的时买入，后续不再重复买。
    """

    def __init__(self, context, target_symbol: str, qty: int, lot_size: int = 100):
        super().__init__(context=context, lot_size=lot_size)
        self.target_symbol = target_symbol
        self.qty = qty
        self.has_bought = False

    def on_bars(self, dt, bars, portfolio):
        if self.has_bought:
            return

        for bar in bars:
            if bar.symbol == self.target_symbol:
                self.buy(symbol=bar.symbol, qty=self.qty, dt=dt)
                self.has_bought = True
                break