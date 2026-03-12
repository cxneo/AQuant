from dataclasses import dataclass
from typing import Any


@dataclass
class BacktestResult:
    """
    回测结果对象。

    包含：
    - portfolio: 回测结束时的账户对象
    - analysis: analyzers 产出的结果字典
    - context: 回测时的上下文，用于报告层读取市场数据
    """
    portfolio: Any
    analysis: dict
    context: Any | None = None

    @property
    def history_nav(self):
        return self.portfolio.history_nav

    @property
    def fill_history(self):
        return self.portfolio.fill_history

    def summary(self) -> dict:
        return {
            "initial_cash": self.portfolio.initial_cash,
            "final_cash": self.portfolio.cash,
            "final_market_value": self.portfolio.total_market_value(),
            "final_equity": self.portfolio.total_equity(),
            "position_count": len([p for p in self.portfolio.positions.values() if p.qty != 0]),
            "fill_count": len(self.portfolio.fill_history),
            "analysis": self.analysis,
        }

    def to_dict(self) -> dict:
        positions_dict = {}
        for symbol, pos in self.portfolio.positions.items():
            positions_dict[symbol] = {
                "qty": pos.qty,
                "sellable_qty": pos.sellable_qty,
                "today_buy_qty": pos.today_buy_qty,
                "avg_cost": pos.avg_cost,
                "last_price": pos.last_price,
                "realized_pnl": pos.realized_pnl,
            }

        nav_list = []
        for row in self.portfolio.history_nav:
            nav_list.append({
                "dt": row["dt"],
                "cash": row["cash"],
                "market_value": row["market_value"],
                "equity": row["equity"],
            })

        fills_list = []
        for fill in self.portfolio.fill_history:
            fills_list.append({
                "order_id": fill.order_id,
                "symbol": fill.symbol,
                "side": fill.side,
                "qty": fill.qty,
                "price": fill.price,
                "dt": fill.dt,
                "commission": fill.commission,
                "tax": fill.tax,
            })

        return {
            "summary": self.summary(),
            "positions": positions_dict,
            "history_nav": nav_list,
            "fill_history": fills_list,
            "analysis": self.analysis,
        }