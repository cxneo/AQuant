这一阶段我们把“回测跑完后的零散输出”整理成正式结果对象。做完后，AQuant 会更像一个可交付、可复用的框架：回测返回的不再只是 portfolio，而是带 summary、analysis、导出能力的 BacktestResult。

已思考几秒

好，继续 AQuant Step 7：BacktestResult 结果对象与统一输出层。

这一步的目标是把现在零散的回测输出：

portfolio

engine.analysis_results

history_nav

最终打印逻辑

整理成一个正式的结果对象，让 AQuant 更像一个真正可维护的框架。

一、为什么这一步现在值得做

到 Step 6 为止，AQuant 已经能：

跑回测

做调仓

输出 analyzers

记录净值和成交

但现在回测结束后的结果是分散的：

账户状态在 portfolio

分析结果在 engine.analysis_results

打印逻辑散在 demo 脚本里

这有几个问题：

1. 输出不统一

每个 demo 都要自己写一遍：

print("最终现金:", result.cash)
print("最终总权益:", result.total_equity())
print(engine.analysis_results)
2. 不利于后续扩展

后面你一定会想加：

summary()

to_dict()

to_dataframe()

save_json()

图表输出

如果没有统一结果对象，这些会散得到处都是。

3. 不利于长期维护

框架的核心体验之一，就是“跑完之后拿到一个标准结果对象”。

所以这一步的核心目标是：

让回测运行的输出成为一个正式的、一致的、可扩展的对象

二、这一步做完后会有什么变化

完成后，AQuant 的回测输出会变成这样：

result = engine.run()

print(result.summary())
print(result.analysis)
print(result.portfolio.total_equity())
print(result.to_dict())

也就是说：

engine.run() 不再只返回 Portfolio

而是返回 BacktestResult

这会明显提升框架质感。

三、这一阶段我们要做什么

这一轮做 4 件事：

新建 BacktestResult

修改 BacktestEngine.run() 的返回值

给 BacktestResult 增加：

summary()

to_dict()

更新 demo 脚本和测试

四、目录结构调整

我们在 aquant/core/ 下新增一个文件：

aquant/
├── core/
│   ├── engine.py
│   ├── context.py
│   └── result.py
Step 7.0：创建文件
touch AQuant/aquant/core/result.py
五、先设计 BacktestResult 应该长什么样

我建议第一版 BacktestResult 至少包含这些内容：

portfolio

analysis

history_nav

fill_history

并提供这些方法：

summary()

to_dict()

这样就能满足：

屏幕打印

程序化读取

后续导出/可视化扩展

六、Step 7.1：编写 aquant/core/result.py

代码如下：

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
为什么这里先用 dataclass

因为 BacktestResult 在第一版里本质上是一个“结果容器”。

它目前没有复杂内部状态机，所以用 dataclass 很合适：

清晰

简洁

易维护

易扩展

为什么 summary() 和 to_dict() 要分开

这两个用途不同：

summary()

给人看，快速概览。

to_dict()

给程序用，结构更完整。

这两个最好分开，不要混成一个“万能输出”。

七、Step 7.2：修改 BacktestEngine，让它返回 BacktestResult

文件路径：

aquant/core/engine.py

请把文件替换成下面版本：

from aquant.data.feed import DataFeed
from aquant.strategy.base import Strategy
from aquant.broker.broker import Broker
from aquant.portfolio.portfolio import Portfolio
from aquant.core.result import BacktestResult


class BacktestEngine:
    """
    回测引擎。

    职责：
    - 推进数据
    - 更新 context
    - 驱动策略
    - 提交订单
    - 撮合成交
    - 更新账户
    - 记录快照
    - 触发日终结转
    - 运行 analyzers
    - 返回统一的 BacktestResult
    """

    def __init__(
        self,
        feed: DataFeed,
        strategy: Strategy,
        broker: Broker,
        portfolio: Portfolio,
        analyzers: list | None = None
    ):
        self.feed = feed
        self.strategy = strategy
        self.broker = broker
        self.portfolio = portfolio
        self.analyzers = analyzers or []
        self.analysis_results: dict = {}

    def run(self) -> BacktestResult:
        self.strategy.on_start()

        while not self.feed.eof():
            bars = self.feed.next_bars()
            dt = self.feed.current_dt()

            # 1. 更新 context 历史缓存
            self.strategy.context.update_bars(dt, bars)

            # 2. 更新账户中的最新价格
            for bar in bars:
                self.portfolio.update_last_price(bar.symbol, bar.close)

            # 3. 策略生成订单
            self.strategy.on_bars(dt, bars, self.portfolio)
            orders = self.strategy.drain_orders()

            # 4. 提交订单
            for order in orders:
                self.broker.submit_order(order, self.portfolio)

            # 5. 撮合成交
            fills = self.broker.match_orders(dt, bars)

            # 6. 更新账户
            for fill in fills:
                self.portfolio.on_fill(fill)

            # 7. 记录快照
            self.portfolio.snapshot(dt)

            # 8. 日终结转
            self.broker.end_of_day(self.portfolio)

        self.strategy.on_finish()

        # 9. 统一运行 analyzers
        for analyzer in self.analyzers:
            self.analysis_results[analyzer.name] = analyzer.analyze(self.portfolio)

        # 10. 返回正式结果对象
        return BacktestResult(
            portfolio=self.portfolio,
            analysis=self.analysis_results
        )
这里最重要的变化

以前：

result = engine.run()
# result 是 Portfolio

现在：

result = engine.run()
# result 是 BacktestResult

这意味着你的框架开始真正拥有“结果层”。

八、Step 7.3：更新 demo 使用方式

我们先更新最重要的 run_rebalance_demo.py，让它使用 BacktestResult。

文件路径：

run_rebalance_demo.py

替换成下面版本：

from datetime import datetime

from aquant.data.bar import Bar
from aquant.data.feed import DataFeed
from aquant.broker.commission import CommissionModel
from aquant.broker.matcher import SimpleMatcher
from aquant.broker.validator import OrderValidator
from aquant.broker.broker import Broker
from aquant.portfolio.portfolio import Portfolio
from aquant.core.engine import BacktestEngine
from aquant.core.context import Context
from aquant.examples.rebalance_strategy import StepRebalanceStrategy
from aquant.rules.cn_stock import CNStockRule
from aquant.analyzers.returns import ReturnsAnalyzer
from aquant.analyzers.drawdown import DrawdownAnalyzer
from aquant.analyzers.trades import TradeStatsAnalyzer


def main():
    data = {
        datetime(2024, 1, 2): [
            Bar(datetime(2024, 1, 2), "600000.SH", 10.0, 10.2, 9.9, 10.0, 100000, prev_close=9.9)
        ],
        datetime(2024, 1, 3): [
            Bar(datetime(2024, 1, 3), "600000.SH", 10.1, 10.3, 10.0, 10.2, 100000, prev_close=10.0)
        ],
        datetime(2024, 1, 4): [
            Bar(datetime(2024, 1, 4), "600000.SH", 10.2, 10.5, 10.1, 10.4, 100000, prev_close=10.2)
        ],
        datetime(2024, 1, 5): [
            Bar(datetime(2024, 1, 5), "600000.SH", 10.3, 10.6, 10.2, 10.5, 100000, prev_close=10.4)
        ],
    }

    rule = CNStockRule()
    portfolio = Portfolio(initial_cash=100000, market_rule=rule)
    context = Context(portfolio=portfolio)

    feed = DataFeed(data)
    strategy = StepRebalanceStrategy(context=context, target_symbol="600000.SH")

    matcher = SimpleMatcher(market_rule=rule)
    validator = OrderValidator(market_rule=rule)

    broker = Broker(
        commission_model=CommissionModel(),
        matcher=matcher,
        validator=validator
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

    print("========== Rebalance 回测摘要 ==========")
    print(result.summary())

    print("\n========== Analyzer 结果 ==========")
    for name, value in result.analysis.items():
        print(name, "=>", value)

    print("\n========== 持仓详情 ==========")
    print(result.portfolio.positions)

    print("\n========== 净值快照 ==========")
    for row in result.history_nav:
        print(row)


if __name__ == "__main__":
    main()
运行验证
python run_rebalance_demo.py
预期输出重点

你会看到比之前更整洁的输出结构：

result.summary()

result.analysis

result.portfolio.positions

result.history_nav

这说明结果对象已经接管了统一输出职责。

九、Step 7.4：更新旧测试中对 engine.run() 返回值的预期

因为 engine.run() 现在返回的是 BacktestResult，所以一些旧测试和 demo 需要改。

例如最早的 smoke test 需要改成访问 result.portfolio。

修改 tests/test_smoke.py

请把它替换成下面版本：

from datetime import datetime

from aquant.data.bar import Bar
from aquant.data.feed import DataFeed
from aquant.broker.commission import CommissionModel
from aquant.broker.matcher import SimpleMatcher
from aquant.broker.validator import OrderValidator
from aquant.broker.broker import Broker
from aquant.portfolio.portfolio import Portfolio
from aquant.core.engine import BacktestEngine
from aquant.core.context import Context
from aquant.examples.buy_and_hold import BuyAndHoldStrategy
from aquant.rules.cn_stock import CNStockRule


def test_smoke_backtest_runs():
    data = {
        datetime(2024, 1, 2): [
            Bar(
                dt=datetime(2024, 1, 2),
                symbol="600000.SH",
                open=10.0,
                high=10.5,
                low=9.8,
                close=10.2,
                volume=100000,
                prev_close=10.0
            )
        ],
        datetime(2024, 1, 3): [
            Bar(
                dt=datetime(2024, 1, 3),
                symbol="600000.SH",
                open=10.3,
                high=10.8,
                low=10.1,
                close=10.7,
                volume=120000,
                prev_close=10.2
            )
        ],
    }

    rule = CNStockRule()
    portfolio = Portfolio(initial_cash=100000, market_rule=rule)
    context = Context(portfolio=portfolio)

    feed = DataFeed(data)
    strategy = BuyAndHoldStrategy(context=context, target_symbol="600000.SH", qty=100)

    broker = Broker(
        commission_model=CommissionModel(),
        matcher=SimpleMatcher(market_rule=rule),
        validator=OrderValidator(market_rule=rule)
    )

    engine = BacktestEngine(feed, strategy, broker, portfolio)
    result = engine.run()

    assert result.portfolio.get_position("600000.SH").qty == 100
    assert result.portfolio.total_equity() > 0
    assert len(result.history_nav) == 2
十、Step 7.5：给 BacktestResult 补测试

文件路径：

tests/test_result_object.py

代码如下：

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
运行测试
pytest -q
预期输出

你应该看到全部测试通过，例如：

19 passed

具体数量取决于你前面累计了多少测试，但新增这两个测试必须通过。

十一、为什么这一步非常值

很多人会低估“结果对象”这层，但其实它很重要。

1. 它让回测输出标准化

以后任何策略运行后，拿到的都是 BacktestResult，而不是各模块的零散状态。

2. 它让后续报告能力有落点

后面你想做：

to_json()

to_dataframe()

plot_nav()

generate_report()

都可以往 BacktestResult 上挂。

3. 它让 demo 更像“使用框架”，而不是“调内部对象”

这很关键。

框架使用者最理想的体验是：

result = engine.run()
print(result.summary())

而不是：

result = engine.run()
print(result.cash)
print(engine.analysis_results)
print(result.history_nav)

前者明显更框架化。

十二、当前版本的局限，也要明确知道

当前 BacktestResult 还是第一版，只做了最关键的基础能力。

还没有：

to_json()

to_dataframe()

plot()

prettier pretty print

回测运行 metadata

参数记录

benchmark 对比

但这些后面都能自然加上。

十三、这一阶段完成后，你的 AQuant 已经更像什么了

到 Step 7 为止，AQuant 已经不只是“一个回测引擎骨架”，而更像一个真正的量化框架雏形了，因为它已经具备：

统一回测入口

统一结果对象

统一分析输出

可扩展的模块边界

这个阶段之后，后面再补功能就会更顺。

十四、你现在应该做的检查

你可以快速确认这几件事：

aquant/core/result.py 是否已经存在

BacktestEngine.run() 是否返回 BacktestResult

run_rebalance_demo.py 是否已经改成使用 result.summary()

tests/test_smoke.py 是否已经适配新的返回对象

tests/test_result_object.py 是否通过

所有测试是否全部通过

只要这些都对，Step 7 就完成了。

十五、下一步最自然的方向

接下来最值得做的，是 AQuant Step 8：配置系统与参数管理。

因为现在框架已经有：

引擎

回测

规则

调仓

分析

结果对象

下一步就该解决“如何优雅管理参数和运行配置”这个问题，比如：

初始资金

费率

滑点

回测区间

标的池

策略参数

规则开关

这会让 AQuant 从“开发者框架”更接近“可复用工具”。

下一条我继续直接带你做 Step 8。