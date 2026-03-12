from dataclasses import dataclass


@dataclass
class Position:
    """
    某个标的的持仓对象。

    这里记录的是“某一只股票/ETF 当前在账户中的持仓状态”。

    字段说明：
    - symbol: 标的代码
    - qty: 当前总持仓数量
    - sellable_qty: 当前可卖数量
    - avg_cost: 持仓均价
    - last_price: 最新价格（用于盯市）
    - realized_pnl: 已实现盈亏
    """
    symbol: str
    qty: int = 0
    sellable_qty: int = 0
    avg_cost: float = 0.0
    last_price: float = 0.0
    realized_pnl: float = 0.0

    def market_value(self) -> float:
        """
        当前持仓市值 = 持仓数量 * 最新价格
        """
        return self.qty * self.last_price

    def unrealized_pnl(self) -> float:
        """
        当前浮动盈亏 = 持仓数量 * (最新价 - 持仓成本)
        """
        return self.qty * (self.last_price - self.avg_cost)

if __name__ == "__main__":
    from aquant.portfolio.position import Position

    pos = Position(symbol="600000.SH", qty=100, sellable_qty=100, avg_cost=10.0, last_price=10.5)

    print("市值:", pos.market_value())
    print("浮盈:", pos.unrealized_pnl())