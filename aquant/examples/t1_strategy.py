from aquant.strategy.base import Strategy


class BuyThenSellNextDayStrategy(Strategy):
    """
    验证 T+1 的策略：
    - 第一天买入 100 股
    - 第二天卖出 100 股
    """

    def __init__(self, context, target_symbol: str):
        super().__init__(context=context)
        self.target_symbol = target_symbol
        self.step = 0

    def on_bars(self, dt, bars, portfolio):
        for bar in bars:
            if bar.symbol != self.target_symbol:
                continue

            if self.step == 0:
                self.buy(symbol=bar.symbol, qty=100, dt=dt)
                self.step = 1
                return

            if self.step == 1:
                self.sell(symbol=bar.symbol, qty=100, dt=dt)
                self.step = 2
                return