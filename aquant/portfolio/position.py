from dataclasses import dataclass


@dataclass
class Position:
    """
    某个标的的持仓对象。

    字段说明：
    - symbol: 标的代码
    - qty: 当前总持仓数量
    - sellable_qty: 当前可卖数量
    - today_buy_qty: 今日买入数量（用于 T+1 规则）
    - avg_cost: 持仓均价
    - last_price: 最新价格（用于盯市）
    - realized_pnl: 已实现盈亏
    """
    symbol: str
    qty: int = 0
    sellable_qty: int = 0
    today_buy_qty: int = 0
    avg_cost: float = 0.0
    last_price: float = 0.0
    realized_pnl: float = 0.0

    def market_value(self) -> float:
        """
        当前持仓市值。
        """
        return self.qty * self.last_price

    def unrealized_pnl(self) -> float:
        """
        当前浮动盈亏。
        """
        return self.qty * (self.last_price - self.avg_cost)

if __name__ == "__main__":
    pos = Position(symbol="600000.SH")
    print(pos)

    pos.today_buy_qty += 100
    print("今日买入数量:", pos.today_buy_qty)