这一步开始，AQuant 会从“会跑”升级到“会总结结果”。我会先把 Analyzer 的边界定清楚，再做最值得优先落地的三类指标：收益、回撤、交易统计。

已思考 4s

好，继续 AQuant Step 6：Analyzer 与回测结果分析模块。

这一阶段的目标是把 AQuant 从：

能回测、能调仓

升级到：

能系统地告诉你，这个策略到底表现怎么样

这一步非常重要，因为一个框架如果只能跑、不能系统总结结果，后面做策略迭代会非常痛苦。

一、这一步要解决什么问题

到现在为止，AQuant 回测结束后你能看到的主要是：

最终现金

最终总权益

持仓详情

净值快照

这些当然有用，但不够。

真正做策略研究时，你还会马上关心：

总收益是多少

最大回撤是多少

净值曲线高点到低点跌了多少

做了多少笔交易

买卖次数分别多少

当前是否还有持仓

策略整体是否大概靠谱

所以我们现在要给 AQuant 增加一层：

Analyzer：专门负责在回测结束后分析结果

二、为什么 Analyzer 要单独做成模块

很多人第一次写回测，会把分析逻辑直接塞到 Portfolio 里，比如：

portfolio.max_drawdown()
portfolio.total_return()
portfolio.trade_count()

短期看很方便，但长期会有几个问题：

Portfolio 的职责会越来越重

账户对象和分析逻辑耦合

后面想扩展分析项会越来越乱

同一份回测结果没法灵活挂多种分析器

所以更好的设计是：

Portfolio 只负责账本和状态

Analyzer 只负责分析结果

Engine 在回测结束后统一调用 analyzers

这就是一个更稳的分层。

三、这一阶段会做哪些 Analyzer

第一版我建议先做 3 个最值当的：

ReturnsAnalyzer

DrawdownAnalyzer

TradeStatsAnalyzer

分别对应：

收益分析

回撤分析

交易统计分析

这三个几乎是任何回测框架最值得最先做的。

四、这一阶段的目录结构调整

我们新增一个 analyzers/ 目录：

AQuant/
├── aquant/
│   ├── analyzers/
│   │   ├── __init__.py
│   │   ├── base.py
│   │   ├── returns.py
│   │   ├── drawdown.py
│   │   └── trades.py
Step 6.0：创建目录和文件
mkdir -p AQuant/aquant/analyzers
touch AQuant/aquant/analyzers/__init__.py
touch AQuant/aquant/analyzers/base.py
touch AQuant/aquant/analyzers/returns.py
touch AQuant/aquant/analyzers/drawdown.py
touch AQuant/aquant/analyzers/trades.py
五、先解决一个前置问题：目前还没有交易历史

要做 TradeStatsAnalyzer，你至少得知道回测中发生过哪些成交。

但当前 Portfolio 里只有：

positions

cash

history_nav

还没有：

fill_history

所以这一阶段第一步要先补这个。

六、Step 6.1：给 Portfolio 增加 fill_history

文件路径：

aquant/portfolio/portfolio.py

把文件替换成下面这个版本：

from typing import Dict, Optional
from aquant.portfolio.position import Position
from aquant.broker.fill import Fill


class Portfolio:
    """
    账户对象。

    负责管理：
    - 现金
    - 各标的持仓
    - 成交后的记账
    - 总权益计算
    - 净值快照记录
    - 成交历史记录

    注意：
    - Portfolio 只负责记账
    - 不决定市场规则
    - 市场规则通过 market_rule 注入
    """

    def __init__(self, initial_cash: float, market_rule: Optional[object] = None):
        self.initial_cash = initial_cash
        self.cash = initial_cash
        self.positions: Dict[str, Position] = {}
        self.history_nav = []
        self.fill_history: list[Fill] = []
        self.market_rule = market_rule

    def get_position(self, symbol: str) -> Position:
        if symbol not in self.positions:
            self.positions[symbol] = Position(symbol=symbol)
        return self.positions[symbol]

    def update_last_price(self, symbol: str, price: float) -> None:
        pos = self.get_position(symbol)
        pos.last_price = price

    def on_fill(self, fill: Fill) -> None:
        """
        根据成交结果更新账户。
        """
        # 记录成交历史
        self.fill_history.append(fill)

        pos = self.get_position(fill.symbol)

        if fill.side == "BUY":
            total_cost = fill.qty * fill.price + fill.commission + fill.tax
            self.cash -= total_cost

            old_total_cost = pos.avg_cost * pos.qty
            new_total_cost = fill.qty * fill.price
            new_qty = pos.qty + fill.qty

            if new_qty > 0:
                pos.avg_cost = (old_total_cost + new_total_cost) / new_qty

            pos.qty = new_qty

            # 买入后可卖数量如何变化，由市场规则决定
            if self.market_rule is not None:
                self.market_rule.on_buy_fill(pos, fill.qty)
            else:
                pos.sellable_qty += fill.qty

        elif fill.side == "SELL":
            revenue = fill.qty * fill.price - fill.commission - fill.tax
            self.cash += revenue

            pos.realized_pnl += fill.qty * (fill.price - pos.avg_cost) - fill.commission - fill.tax

            pos.qty -= fill.qty
            pos.sellable_qty -= fill.qty

            if pos.qty == 0:
                pos.avg_cost = 0.0

    def total_market_value(self) -> float:
        return sum(pos.market_value() for pos in self.positions.values())

    def total_equity(self) -> float:
        return self.cash + self.total_market_value()

    def snapshot(self, dt) -> None:
        self.history_nav.append({
            "dt": dt,
            "cash": self.cash,
            "market_value": self.total_market_value(),
            "equity": self.total_equity(),
        })
为什么 fill_history 应该放在 Portfolio

因为成交结果本质上和账户账本是强相关的。

账户是被 Fill 驱动变化的

所有成交都经过 Portfolio.on_fill()

所以由 Portfolio 统一记录成交历史是最自然的。

Step 6.1：验证 fill_history

运行这段代码：

from datetime import datetime
from aquant.portfolio.portfolio import Portfolio
from aquant.broker.fill import Fill

portfolio = Portfolio(initial_cash=100000)

fill = Fill(
    order_id="o1",
    symbol="600000.SH",
    side="BUY",
    qty=100,
    price=10.0,
    dt=datetime(2024, 1, 2),
    commission=0.3,
    tax=0.0
)

portfolio.on_fill(fill)

print("成交历史长度:", len(portfolio.fill_history))
print("第一笔成交:", portfolio.fill_history[0])
预期输出
成交历史长度: 1
第一笔成交: Fill(...)
七、写 Analyzer 基类

文件路径：

aquant/analyzers/base.py

代码如下：

class Analyzer:
    """
    Analyzer 基类。

    所有分析器都应继承它，并实现 analyze(portfolio) 方法。
    analyze() 应返回一个 dict，里面放分析结果。

    设计目标：
    - 把结果分析和账户记账分离
    - 允许一个回测挂多个分析器
    """

    name = "base"

    def analyze(self, portfolio) -> dict:
        raise NotImplementedError("Analyzer subclasses must implement analyze()")
为什么 Analyzer 返回 dict

因为这样最通用。

你后面无论分析什么：

收益

回撤

胜率

月收益

换手率

风险暴露

都可以统一返回一个字典结构。

然后 Engine 可以把所有 Analyzer 的结果统一汇总成：

{
    "returns": {...},
    "drawdown": {...},
    "trade_stats": {...}
}

这非常适合长期扩展。

八、写 ReturnsAnalyzer

文件路径：

aquant/analyzers/returns.py

代码如下：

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
为什么第一版只先做总收益

因为第一版先求稳，不要一口气把：

年化收益

年化波动

Sharpe

Sortino

Calmar

全堆进去。

先把最基础的总收益跑通，后面再扩展更合适。

Step 6.2：验证 ReturnsAnalyzer
from aquant.analyzers.returns import ReturnsAnalyzer
from aquant.portfolio.portfolio import Portfolio

portfolio = Portfolio(initial_cash=100000)
portfolio.cash = 105000

analyzer = ReturnsAnalyzer()
result = analyzer.analyze(portfolio)

print(result)
预期输出
{
    'initial_equity': 100000,
    'final_equity': 105000,
    'total_return': 0.05,
    'nav_count': 0
}
九、写 DrawdownAnalyzer

回撤是回测里最核心的风险指标之一。

它回答的问题是：

从净值历史高点往下跌，最深跌了多少？

Step 6.3：编写 aquant/analyzers/drawdown.py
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
为什么回撤基于 history_nav

因为回撤是看净值/权益曲线的，不是看成交历史。

而 history_nav 正是账户在各个时点的权益快照，这就是它存在的核心价值之一。

Step 6.3：验证 DrawdownAnalyzer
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
预期输出

从 110000 跌到 99000：

回撤 = (110000 - 99000) / 110000 = 0.1

所以应看到：

{
    'max_drawdown': 0.1,
    'peak_equity': 110000,
    'trough_equity': 99000
}
十、写 TradeStatsAnalyzer

这一步我们先做一个非常基础但很有用的版本：

fill_count

buy_count

sell_count

total_buy_qty

total_sell_qty

后面再逐步扩展成：

胜率

平均持仓周期

平均盈亏比

每笔交易收益

第一版先别做太猛。

Step 6.4：编写 aquant/analyzers/trades.py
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
Step 6.4：验证 TradeStatsAnalyzer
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
预期输出
{
    'fill_count': 3,
    'buy_count': 2,
    'sell_count': 1,
    'total_buy_qty': 300,
    'total_sell_qty': 100
}
十一、让 Engine 支持 analyzers

现在我们有分析器了，但还没接入回测主流程。

最好的方式是：

BacktestEngine 接受一个 analyzers 列表

回测结束后统一运行所有 analyzer

汇总结果保存到 engine.analysis_results

这样设计最灵活。

Step 6.5：修改 aquant/core/engine.py

请把文件替换成下面版本：

from aquant.data.feed import DataFeed
from aquant.strategy.base import Strategy
from aquant.broker.broker import Broker
from aquant.portfolio.portfolio import Portfolio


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

    def run(self) -> Portfolio:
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

        return self.portfolio
为什么分析结果放到 engine.analysis_results

因为 Analyzer 的结果更像是“某次回测运行的附加产物”，而不是账户对象本身的状态。

所以：

Portfolio 负责状态

Engine 负责“这次回测的整体输出”

这更合理。

十二、更新 demo，让它展示分析结果

我们先更新最有代表性的 run_rebalance_demo.py。
其他 demo 你后面也可以一样套进去。

Step 6.6：修改 run_rebalance_demo.py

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

    print("========== Rebalance 回测结果 ==========")
    print("最终现金:", result.cash)
    print("最终总市值:", result.total_market_value())
    print("最终总权益:", result.total_equity())
    print("持仓详情:", result.positions)

    print("\n========== Analyzer 结果 ==========")
    for name, value in engine.analysis_results.items():
        print(name, "=>", value)

    print("\n========== 净值快照 ==========")
    for row in result.history_nav:
        print(row)


if __name__ == "__main__":
    main()
运行验证
python run_rebalance_demo.py
预期输出重点

你应该看到类似：

========== Analyzer 结果 ==========
returns => {...}
drawdown => {...}
trade_stats => {...}

其中：

returns.total_return 会是一个小数

drawdown.max_drawdown 会是一个小数

trade_stats.fill_count 应该大于 0

十三、补测试：Analyzer 模块
Step 6.7：新建 tests/test_analyzers.py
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
Step 6.7：运行测试
pytest -q
预期输出

你应该看到全部通过，例如：

17 passed

具体数量取决于你前面累计了多少测试，但这 3 个新增测试必须通过。

十四、这一阶段的设计意义

Step 6 的价值，不只是“多了几个统计数”。

它真正让 AQuant 多了一层完整能力：

回测结果分析层

这意味着以后你继续扩展时，可以非常自然地往 analyzers 里加：

年化收益

年化波动

Sharpe

Sortino

Calmar

胜率

月收益分布

Turnover

行业暴露

而不用污染 Portfolio 和 Engine 的核心逻辑。

十五、这一步里最重要的边界

这里也顺便回应你前面提的“不要把不该写死的东西写死”。

Analyzer 也是一样的边界思路：

回测共性分析 放在 analyzers 模块

策略特定分析 可以后面按策略自己扩 analyzer

研究数据本身 不硬塞进 analyzer 核心

所以 Analyzer 模块本身是通用的，不会和策略输入耦合死。

十六、当前 Analyzer 版本的局限

你要明确知道，当前版本还是第一版，只够“把结构立住”：

ReturnsAnalyzer 只有总收益，没有年化

DrawdownAnalyzer 只算最大回撤，没有回撤区间日期

TradeStatsAnalyzer 只看 fill，不算完整 round-trip 交易对

还没有月度/年度统计

还没有换手率

还没有收益归因

这些都不是问题，因为第一版先求稳。

十七、这一步完成后，你现在的 AQuant 已经具备了什么

截至 Step 6，AQuant 已经拥有：

数据模型

交易规则

验证器

撮合器

Broker

Portfolio

Context

历史窗口

目标市值/目标仓位/组合调仓

Analyzer 分析模块

自动化测试体系雏形

这已经是一个很像样的回测框架骨架了。

十八、你现在最好做的检查

你自己可以快速核对这些点：

Portfolio 是否已经有 fill_history

analyzers/ 目录是否已经存在

BacktestEngine 是否支持 analyzers

engine.analysis_results 是否能拿到分析结果

run_rebalance_demo.py 是否能打印 analyzer 输出

所有测试是否通过

只要这些都对，Step 6 就完成了。

十九、下一步最值得做什么

接下来最自然的下一阶段是：

AQuant Step 7：更像框架的结果对象与报告输出

也就是把现在零散的：

portfolio

engine.analysis_results

history_nav

整理成一个更正式的回测结果对象，例如：

BacktestResult

summary()

to_dict()

to_dataframe()（后面可做）

更统一的打印/展示输出

因为现在 AQuant 已经“能分析”，下一步就该“更整洁地输出和交付结果”。

下一条我可以继续直接带你做 Step 7。