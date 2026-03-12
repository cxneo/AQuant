from aquant.core.result import BacktestResult
from aquant.portfolio.portfolio import Portfolio


def test_backtest_result_summary():
    portfolio = Portfolio(initial_cash=100000)
    portfolio.cash = 105000

    result = BacktestResult(
        portfolio=portfolio,
        analysis={"returns": {"total_return": 0.05}}
    )

    summary = result.summary()

    assert summary["initial_cash"] == 100000
    assert summary["final_cash"] == 105000
    assert summary["final_equity"] == 105000
    assert summary["fill_count"] == 0
    assert summary["analysis"]["returns"]["total_return"] == 0.05


def test_backtest_result_to_dict():
    portfolio = Portfolio(initial_cash=100000)
    result = BacktestResult(
        portfolio=portfolio,
        analysis={}
    )

    data = result.to_dict()

    assert "summary" in data
    assert "positions" in data
    assert "history_nav" in data
    assert "fill_history" in data
    assert "analysis" in data