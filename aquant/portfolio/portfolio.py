from typing import Dict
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

    注意：
    Portfolio 不负责下单，也不负责撮合，
    它只负责“账户账本”。
    """

    def __init__(self, initial_cash: float):
        """
        初始化账户。

        参数：
        - initial_cash: 初始资金
        """
        self.initial_cash = initial_cash
        self.cash = initial_cash
        self.positions: Dict[str, Position] = {}
        self.history_nav = []

    def get_position(self, symbol: str) -> Position:
        """
        获取某个标的的持仓对象。
        如果当前没有该标的持仓，则创建一个空持仓。

        这样可以避免外部到处判断 if symbol not in positions。
        """
        if symbol not in self.positions:
            self.positions[symbol] = Position(symbol=symbol)
        return self.positions[symbol]

    def update_last_price(self, symbol: str, price: float) -> None:
        """
        更新某个标的的最新价格。
        用于计算持仓市值和浮动盈亏。
        """
        pos = self.get_position(symbol)
        pos.last_price = price

    def on_fill(self, fill: Fill) -> None:
        """
        根据一笔成交回报更新账户。

        这里是整个账户记账的核心逻辑之一。

        BUY:
            - 扣现金
            - 增持仓
            - 更新持仓均价
            - 增加可卖数量（第一阶段先这么做，后续接 T+1 规则再改）

        SELL:
            - 加现金
            - 减持仓
            - 更新已实现盈亏
        """
        pos = self.get_position(fill.symbol)

        if fill.side == "BUY":
            total_cost = fill.qty * fill.price + fill.commission + fill.tax

            # 扣减现金
            self.cash -= total_cost

            # 原持仓总成本
            old_total_cost = pos.avg_cost * pos.qty

            # 新买入成本（这里只算成交价，不含手续费到持仓成本里）
            new_total_cost = fill.qty * fill.price

            new_qty = pos.qty + fill.qty

            if new_qty > 0:
                pos.avg_cost = (old_total_cost + new_total_cost) / new_qty

            pos.qty = new_qty

            # 第一阶段简化处理：买入后立即可卖
            pos.sellable_qty += fill.qty

        elif fill.side == "SELL":
            revenue = fill.qty * fill.price - fill.commission - fill.tax

            # 增加现金
            self.cash += revenue

            # 更新已实现盈亏
            pos.realized_pnl += fill.qty * (fill.price - pos.avg_cost) - fill.commission - fill.tax

            pos.qty -= fill.qty
            pos.sellable_qty -= fill.qty

            # 如果仓位归零，则把成本清零
            if pos.qty == 0:
                pos.avg_cost = 0.0

    def total_market_value(self) -> float:
        """
        返回所有持仓总市值。
        """
        return sum(pos.market_value() for pos in self.positions.values())

    def total_equity(self) -> float:
        """
        账户总权益 = 现金 + 持仓总市值
        """
        return self.cash + self.total_market_value()

    def snapshot(self, dt) -> None:
        """
        记录一个时点的账户快照。
        后面可用于画净值曲线、算回撤等。
        """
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

    # 模拟买入成交
    buy_fill = Fill(
        order_id="o1",
        symbol="600000.SH",
        side="BUY",
        qty=100,
        price=10.0,
        dt=datetime(2024, 1, 2),
        commission=1.0,
        tax=0.0
    )

    portfolio.on_fill(buy_fill)
    portfolio.update_last_price("600000.SH", 10.5)

    print("现金:", portfolio.cash)
    print("持仓:", portfolio.get_position("600000.SH"))
    print("总权益:", portfolio.total_equity())