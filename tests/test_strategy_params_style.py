from aquant.core.context import Context
from aquant.portfolio.portfolio import Portfolio
from aquant.examples.sma_cross import SmaCrossStrategy


def test_strategy_should_define_its_own_params():
    portfolio = Portfolio(initial_cash=100000)
    context = Context(portfolio=portfolio)

    strategy = SmaCrossStrategy(
        context=context,
        target_symbol="600000.SH",
        short_window=5,
        long_window=20,
        lot_size=100,
    )

    assert strategy.target_symbol == "600000.SH"
    assert strategy.short_window == 5
    assert strategy.long_window == 20
    assert strategy.lot_size == 100