from datetime import datetime

from aquant.portfolio.portfolio import Portfolio
from aquant.broker.fill import Fill
from aquant.analyzers.returns import ReturnsAnalyzer
from aquant.analyzers.drawdown import DrawdownAnalyzer
from aquant.analyzers.trades import TradeStatsAnalyzer


def test_returns_analyzer():
    portfolio = Portfolio(initial_cash=100000)
    portfolio.cash = 105000

    analyzer = ReturnsAnalyzer()
    result = analyzer.analyze(portfolio)

    assert result["initial_equity"] == 100000
    assert result["final_equity"] == 105000
    assert result["total_return"] == 0.05


def test_drawdown_analyzer():
    portfolio = Portfolio(initial_cash=100000)
    portfolio.history_nav = [
        {"dt": "t1", "equity": 100000, "cash": 0, "market_value": 0},
        {"dt": "t2", "equity": 110000, "cash": 0, "market_value": 0},
        {"dt": "t3", "equity": 105000, "cash": 0, "market_value": 0},
        {"dt": "t4", "equity": 99000, "cash": 0, "market_value": 0},
    ]

    analyzer = DrawdownAnalyzer()
    result = analyzer.analyze(portfolio)

    assert result["max_drawdown"] == 0.1
    assert result["peak_equity"] == 110000
    assert result["trough_equity"] == 99000


def test_trade_stats_analyzer():
    portfolio = Portfolio(initial_cash=100000)
    portfolio.fill_history = [
        Fill("o1", "600000.SH", "BUY", 100, 10.0, datetime(2024, 1, 2)),
        Fill("o2", "600000.SH", "SELL", 100, 10.5, datetime(2024, 1, 3)),
        Fill("o3", "000001.SZ", "BUY", 200, 8.0, datetime(2024, 1, 4)),
    ]

    analyzer = TradeStatsAnalyzer()
    result = analyzer.analyze(portfolio)

    assert result["fill_count"] == 3
    assert result["buy_count"] == 2
    assert result["sell_count"] == 1
    assert result["total_buy_qty"] == 300
    assert result["total_sell_qty"] == 100