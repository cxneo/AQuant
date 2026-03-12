from aquant.analyzers.base import Analyzer


class TradeStatsAnalyzer(Analyzer):
    """
    交易统计分析器。

    当前分析内容：
    - fill_count: 总成交笔数
    - buy_count: 买入成交笔数
    - sell_count: 卖出成交笔数
    - total_buy_qty: 总买入数量
    - total_sell_qty: 总卖出数量
    """

    name = "trade_stats"

    def analyze(self, portfolio) -> dict:
        fills = portfolio.fill_history

        buy_count = 0
        sell_count = 0
        total_buy_qty = 0
        total_sell_qty = 0

        for fill in fills:
            if fill.side == "BUY":
                buy_count += 1
                total_buy_qty += fill.qty
            elif fill.side == "SELL":
                sell_count += 1
                total_sell_qty += fill.qty

        return {
            "fill_count": len(fills),
            "buy_count": buy_count,
            "sell_count": sell_count,
            "total_buy_qty": total_buy_qty,
            "total_sell_qty": total_sell_qty,
        }
if __name__ == "__main__":
    from datetime import datetime
    from aquant.analyzers.trades import TradeStatsAnalyzer
    from aquant.portfolio.portfolio import Portfolio
    from aquant.broker.fill import Fill

    portfolio = Portfolio(initial_cash=100000)

    portfolio.fill_history = [
        Fill("o1", "600000.SH", "BUY", 100, 10.0, datetime(2024, 1, 2)),
        Fill("o2", "600000.SH", "SELL", 100, 10.5, datetime(2024, 1, 3)),
        Fill("o3", "000001.SZ", "BUY", 200, 8.0, datetime(2024, 1, 4)),
    ]

    analyzer = TradeStatsAnalyzer()
    result = analyzer.analyze(portfolio)

    print(result)