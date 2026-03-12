from aquant.analyzers.base import Analyzer


class ReturnsAnalyzer(Analyzer):
    """
    收益分析器。

    分析内容：
    - initial_equity: 初始资金
    - final_equity: 最终总权益
    - total_return: 总收益率
    - nav_count: 净值快照数量
    """

    name = "returns"

    def analyze(self, portfolio) -> dict:
        initial_equity = portfolio.initial_cash
        final_equity = portfolio.total_equity()

        if initial_equity > 0:
            total_return = (final_equity - initial_equity) / initial_equity
        else:
            total_return = 0.0

        return {
            "initial_equity": initial_equity,
            "final_equity": final_equity,
            "total_return": total_return,
            "nav_count": len(portfolio.history_nav),
        }

if __name__ == "__main__":
    from aquant.analyzers.returns import ReturnsAnalyzer
    from aquant.portfolio.portfolio import Portfolio

    portfolio = Portfolio(initial_cash=100000)
    portfolio.cash = 105000

    analyzer = ReturnsAnalyzer()
    result = analyzer.analyze(portfolio)

    print(result)