from aquant.analyzers.drawdown import DrawdownAnalyzer
from aquant.analyzers.returns import ReturnsAnalyzer
from aquant.analyzers.trades import TradeStatsAnalyzer
from aquant.broker.broker import Broker
from aquant.broker.commission import CommissionModel
from aquant.broker.matcher import SimpleMatcher
from aquant.broker.validator import OrderValidator
from aquant.config.backtest import BacktestConfig
from aquant.config.broker import BrokerConfig
from aquant.core.context import Context
from aquant.core.engine import BacktestEngine
from aquant.data.feed import DataFeed
from aquant.portfolio.portfolio import Portfolio
from aquant.reporting.report import ReportBuilder
from aquant.rules.cn_stock import CNStockRule
from demo1.aquant.data.loaders import CSVDataLoader
from demo1.aquant.examples.small_cap_topn_strategy import SmallCapTopNStrategy


def main():
    # 1. 配置
    backtest_cfg = BacktestConfig(
        name="small_cap_csv_demo",
        initial_cash=1_000_000,
        notes="真实 CSV 数据接入示例（一个股票一个 CSV）"
    )

    broker_cfg = BrokerConfig(
        commission_rate=0.0003,
        tax_rate=0.001,
        lot_size=100
    )

    # 2. 从“每个股票一个CSV”的目录加载
    loader = CSVDataLoader()
    bundle = loader.from_folder("data/stocks_daily")

    # 3. DataFeed
    feed = DataFeed(
        data_by_dt=bundle.data_by_dt,
        extra_data_by_dt=bundle.extra_data_by_dt,
    )

    # 4. universe 从数据自动提取
    all_symbols = sorted({
        bar.symbol
        for bars in bundle.data_by_dt.values()
        for bar in bars
    })

    # 5. 核心对象
    rule = CNStockRule()
    portfolio = Portfolio(initial_cash=backtest_cfg.initial_cash, market_rule=rule)
    context = Context(portfolio=portfolio)

    strategy = SmallCapTopNStrategy(
        context=context,
        universe=all_symbols,
        top_n=5,
        rebalance_every_n_bars=5,
        lot_size=broker_cfg.lot_size,
    )

    broker = Broker(
        commission_model=CommissionModel(config=broker_cfg),
        matcher=SimpleMatcher(market_rule=rule),
        validator=OrderValidator(market_rule=rule)
    )

    analyzers = [
        ReturnsAnalyzer(),
        DrawdownAnalyzer(),
        TradeStatsAnalyzer(),
    ]

    engine = BacktestEngine(
        feed=feed,
        strategy=strategy,
        broker=broker,
        portfolio=portfolio,
        analyzers=analyzers
    )

    result = engine.run()

    print("========== Small Cap CSV Demo ==========")
    print(result.summary())

    print("\n========== Analyzer ==========")
    for name, value in result.analysis.items():
        print(name, "=>", value)

    print("\n========== 最终持仓 ==========")
    for symbol, pos in result.portfolio.positions.items():
        if pos.qty != 0:
            print(symbol, pos)

    print("\n========== 最近5个净值点 ==========")
    for row in result.history_nav[-5:]:
        print(row)

    result = engine.run()

    report_builder = ReportBuilder()

    # 每个标的图上叠加的指标配置
    default_overlay_indicators = [
        {"type": "SMA", "period": 3},
        {"type": "SMA", "period": 5},
        {"type": "EMA", "period": 3},
    ]

    output = report_builder.build_html(
        result=result,
        output_path="reports/factor_score_report.html",
        symbols=None,
        overlay_indicator_map=None,
        default_overlay_indicators=default_overlay_indicators,
    )

    print("Report generated:", output)


if __name__ == "__main__":
    main()