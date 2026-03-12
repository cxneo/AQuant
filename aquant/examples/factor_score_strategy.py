from aquant.strategy.base import Strategy


class FactorScoreStrategy(Strategy):
    """
    使用扩展字段 factor_score 的示例策略。

    规则：
    - factor_score > buy_threshold 且当前无仓 -> 买入
    - factor_score < sell_threshold 且有可卖仓位 -> 卖出
    """

    def __init__(
        self,
        context,
        target_symbol: str,
        buy_threshold: float = 0.8,
        sell_threshold: float = 0.5,
        lot_size: int = 100,
    ):
        super().__init__(context=context, lot_size=lot_size)
        self.target_symbol = target_symbol
        self.buy_threshold = buy_threshold
        self.sell_threshold = sell_threshold

    def on_bars(self, dt, bars, portfolio):
        d = self.context.data.symbol(self.target_symbol)
        score = d.factor_score[0]

        if score is None:
            return

        pos = portfolio.get_position(self.target_symbol)

        if score > self.buy_threshold and pos.qty == 0:
            self.buy(symbol=self.target_symbol, qty=100, dt=dt)

        elif score < self.sell_threshold and pos.sellable_qty > 0:
            self.sell(symbol=self.target_symbol, qty=pos.sellable_qty, dt=dt)