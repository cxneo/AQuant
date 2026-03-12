from dataclasses import dataclass
from typing import Any


@dataclass
class BacktestResult:
    """
    回测结果对象。

    它是一次完整回测运行的统一输出载体。

    包含：
    - portfolio: 回测结束时的账户对象
    - analysis: analyzers 产出的结果字典

    设计目标：
    - 统一结果输出
    - 避免 demo 中到处散落打印逻辑
    - 为后续 to_dataframe / save_json / plot 等功能留扩展口
    """
    portfolio: Any
    analysis: dict

    @property
    def history_nav(self):
        """
        直接暴露净值快照，便于调用方访问。
        """
        return self.portfolio.history_nav

    @property
    def fill_history(self):
        """
        直接暴露成交历史，便于调用方访问。
        """
        return self.portfolio.fill_history

    def summary(self) -> dict:
        """
        返回一个简洁的结果摘要。
        适合快速查看回测核心结果。
        """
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
        """
        将回测结果转成基础字典结构。
        便于后续 JSON 序列化、接口返回、报告生成等场景。
        """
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