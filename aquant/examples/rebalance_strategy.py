from aquant.strategy.base import Strategy


class StepRebalanceStrategy(Strategy):
    """
    一个用于验证 order_target_percent / rebalance 的示例策略。

    行为：
    - 第1次运行：调到 50% 仓位
    - 第2次运行：调到 80% 仓位
    - 第3次运行：调到 0% 仓位（尝试清仓）
    """

    def __init__(self, context, target_symbol: str, lot_size: int = 100):
        super().__init__(context=context, lot_size=lot_size)
        self.target_symbol = target_symbol
        self.step = 0

    def on_bars(self, dt, bars, portfolio):
        price_map = {bar.symbol: bar.close for bar in bars}

        if self.target_symbol not in price_map:
            return

        if self.step == 0:
            self.rebalance(
                targets={self.target_symbol: 0.5},
                price_map=price_map,
                dt=dt
            )
            self.step = 1
            return

        if self.step == 1:
            self.rebalance(
                targets={self.target_symbol: 0.8},
                price_map=price_map,
                dt=dt
            )
            self.step = 2
            return

        if self.step == 2:
            self.rebalance(
                targets={},
                price_map=price_map,
                dt=dt
            )
            self.step = 3
            return