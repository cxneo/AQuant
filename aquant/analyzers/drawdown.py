from aquant.analyzers.base import Analyzer


class DrawdownAnalyzer(Analyzer):
    """
    回撤分析器。

    分析内容：
    - max_drawdown: 最大回撤
    - peak_equity: 产生最大回撤时的峰值权益
    - trough_equity: 产生最大回撤时的谷值权益
    """

    name = "drawdown"

    def analyze(self, portfolio) -> dict:
        navs = portfolio.history_nav

        if not navs:
            return {
                "max_drawdown": 0.0,
                "peak_equity": None,
                "trough_equity": None,
            }

        peak = navs[0]["equity"]
        peak_equity = peak
        trough_equity = peak
        max_drawdown = 0.0

        for row in navs:
            equity = row["equity"]

            if equity > peak:
                peak = equity

            drawdown = (peak - equity) / peak if peak > 0 else 0.0

            if drawdown > max_drawdown:
                max_drawdown = drawdown
                peak_equity = peak
                trough_equity = equity

        return {
            "max_drawdown": max_drawdown,
            "peak_equity": peak_equity,
            "trough_equity": trough_equity,
        }

if __name__ == "__main__":
    from aquant.analyzers.drawdown import DrawdownAnalyzer
    from aquant.portfolio.portfolio import Portfolio

    portfolio = Portfolio(initial_cash=100000)
    portfolio.history_nav = [
        {"dt": "t1", "equity": 100000, "cash": 0, "market_value": 0},
        {"dt": "t2", "equity": 110000, "cash": 0, "market_value": 0},
        {"dt": "t3", "equity": 105000, "cash": 0, "market_value": 0},
        {"dt": "t4", "equity": 99000, "cash": 0, "market_value": 0},
    ]

    analyzer = DrawdownAnalyzer()
    result = analyzer.analyze(portfolio)

    print(result)