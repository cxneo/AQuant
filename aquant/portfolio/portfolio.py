from typing import Dict, Optional
from aquant.portfolio.position import Position
from aquant.broker.fill import Fill


class Portfolio:
    """
    账户对象。

    负责管理：
    - 现金
    - 各标的持仓
    - 成交后的记账
    - 总权益计算
    - 净值快照记录
    - 成交历史记录

    注意：
    - Portfolio 只负责记账
    - 不决定市场规则
    - 市场规则通过 market_rule 注入
    """

    def __init__(self, initial_cash: float, market_rule: Optional[object] = None):
        self.initial_cash = initial_cash
        self.cash = initial_cash
        self.positions: Dict[str, Position] = {}
        self.history_nav = []
        self.fill_history: list[Fill] = []
        self.market_rule = market_rule

    def get_position(self, symbol: str) -> Position:
        if symbol not in self.positions:
            self.positions[symbol] = Position(symbol=symbol)
        return self.positions[symbol]

    def update_last_price(self, symbol: str, price: float) -> None:
        pos = self.get_position(symbol)
        pos.last_price = price

    def on_fill(self, fill: Fill) -> None:
        """
        根据成交结果更新账户。
        """
        # 记录成交历史
        self.fill_history.append(fill)

        pos = self.get_position(fill.symbol)

        if fill.side == "BUY":
            total_cost = fill.qty * fill.price + fill.commission + fill.tax
            self.cash -= total_cost

            old_total_cost = pos.avg_cost * pos.qty
            new_total_cost = fill.qty * fill.price
            new_qty = pos.qty + fill.qty

            if new_qty > 0:
                pos.avg_cost = (old_total_cost + new_total_cost) / new_qty

            pos.qty = new_qty

            # 买入后可卖数量如何变化，由市场规则决定
            if self.market_rule is not None:
                self.market_rule.on_buy_fill(pos, fill.qty)
            else:
                pos.sellable_qty += fill.qty

        elif fill.side == "SELL":
            revenue = fill.qty * fill.price - fill.commission - fill.tax
            self.cash += revenue

            pos.realized_pnl += fill.qty * (fill.price - pos.avg_cost) - fill.commission - fill.tax

            pos.qty -= fill.qty
            pos.sellable_qty -= fill.qty

            if pos.qty == 0:
                pos.avg_cost = 0.0

    def total_market_value(self) -> float:
        return sum(pos.market_value() for pos in self.positions.values())

    def total_equity(self) -> float:
        return self.cash + self.total_market_value()

    def snapshot(self, dt) -> None:
        self.history_nav.append({
            "dt": dt,
            "cash": self.cash,
            "market_value": self.total_market_value(),
            "equity": self.total_equity(),
        })

if __name__ == "__main__":
    from datetime import datetime
    from aquant.portfolio.portfolio import Portfolio
    from aquant.broker.fill import Fill

    portfolio = Portfolio(initial_cash=100000)

    fill = Fill(
        order_id="o1",
        symbol="600000.SH",
        side="BUY",
        qty=100,
        price=10.0,
        dt=datetime(2024, 1, 2),
        commission=0.3,
        tax=0.0
    )

    portfolio.on_fill(fill)

    print("成交历史长度:", len(portfolio.fill_history))
    print("第一笔成交:", portfolio.fill_history[0])