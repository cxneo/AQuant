这一步会把“DataLine 只能读 Bar 内建字段”继续升级成“可读扩展字段、多源字段”。做完后，AQuant 的策略输入层就真正能承接你说的那种：策略需要什么字段，就把什么字段喂进来，然后统一从 context.data 里取。

已思考 7s

好，继续 AQuant Step 10：扩展字段与多源数据输入。

这一步是第 9 步的自然延伸，也是你最早提出的那个目标真正落地的一步：

策略需要什么输入，就配置什么数据，然后策略里面去拿。

到第 9 步为止，我们已经有了：

DataPortal

DataLine

DataSymbolView

但它们现在还只能读取 Bar 自带字段：

open

high

low

close

volume

prev_close

paused

amount

这还不够，因为真实策略经常要读：

market_cap

float_market_cap

industry

turnover_rate

factor_score

你自己预先算好的自定义字段

所以 Step 10 的目标就是：

让 AQuant 的数据访问层，既能读基础行情字段，也能读扩展字段。

一、这一步解决什么问题

当前如果你想让策略读一个自定义字段，比如 market_cap，你没有统一入口。

一种粗暴做法是：

往 Bar 里硬加字段

但这很快会变糟：

Bar 会越来越肥

不同策略要的字段都往里面堆

基础行情对象和研究数据耦合得很死

所以更合理的做法是：

Bar 继续只表示基础行情对象

额外字段放到一个扩展字段容器里

DataPortal 统一读取：

先找 Bar 原生字段

找不到再找扩展字段

这就是我们这一轮要做的设计。

二、这一步完成后的效果

完成后你应该能写出这种策略代码：

d = self.context.data.symbol("600000.SH")

close = d.close[0]
market_cap = d.market_cap[0]
industry = d.industry[0]
score_window = d.factor_score.get(5)

也就是说，扩展字段和原生字段的访问方式统一了。

这点非常重要，因为这就是 backtrader 扩展 feed lines 的那个体验方向，只不过我们是用更轻的方式实现。

三、这一步的设计原则
原则 1：不要把研究字段继续写死进 Bar

Bar 保持轻量和稳定。

原则 2：扩展字段作为“外挂数据”进入 Context

这会更适合：

基本面

因子

替代数据

自定义标签

原则 3：访问方式要和原生字段统一

策略不应该区分：

这是 bar 自带字段

还是 extra 字段

策略只应该写：

d.market_cap[0]
原则 4：先做单一内存实现

第一版先让你能把扩展字段按时间推进进 Context。
不要一开始就接数据库或 parquet。

四、这一轮要做什么

我们做 6 件事：

给 Context 增加 extra_history

改造 DataPortal / DataLine，支持读扩展字段

给 Context 增加 update_extra_data()

写一个 demo 策略，读取扩展字段

写 demo 跑通

补测试

五、先设计扩展字段应该怎么存

我建议当前版本用最简单清晰的结构：

context.extra_history[symbol][field] = [v1, v2, v3, ...]

也就是：

第一层：symbol

第二层：field

值：按时间顺序推进的列表

比如：

context.extra_history["600000.SH"]["market_cap"] = [1000, 1010, 1030]
context.extra_history["600000.SH"]["industry"] = ["bank", "bank", "bank"]

这样实现简单，而且非常适合当前阶段。

六、Step 10.1：升级 Context

文件路径：

aquant/core/context.py

请把文件替换成下面版本：

from collections import defaultdict
from aquant.data.bar import Bar
from aquant.data.portal import DataPortal
from aquant.portfolio.portfolio import Portfolio


class Context:
    """
    策略运行上下文。

    作用：
    - 给策略提供统一访问入口
    - 维护历史 bar 缓存
    - 记录当前时间
    - 提供账户引用
    - 提供统一数据访问层 context.data
    - 维护扩展字段历史 extra_history

    extra_history 结构：
        extra_history[symbol][field] = [v1, v2, v3, ...]
    """

    def __init__(self, portfolio: Portfolio):
        self.portfolio = portfolio
        self.current_dt = None

        # 每个 symbol 对应的历史 bars
        self.bar_history: dict[str, list[Bar]] = defaultdict(list)

        # 每个 symbol 对应的扩展字段历史
        self.extra_history: dict[str, dict[str, list]] = defaultdict(lambda: defaultdict(list))

        # 数据访问层
        self.data = DataPortal(context=self)

    def update_bars(self, dt, bars: list[Bar]) -> None:
        """
        更新当前时点和历史 bar 缓存。
        """
        self.current_dt = dt
        for bar in bars:
            self.bar_history[bar.symbol].append(bar)

    def update_extra_data(self, dt, extra_data: dict[str, dict[str, object]]) -> None:
        """
        更新当前时点的扩展字段。

        参数示例：
        extra_data = {
            "600000.SH": {
                "market_cap": 123456789,
                "industry": "bank",
                "factor_score": 0.91,
            },
            "000001.SZ": {
                "market_cap": 223456789,
                "industry": "bank",
                "factor_score": 0.88,
            }
        }

        约定：
        - 调用方应保证 extra_data 的推进顺序与 bars 一致
        - 如果某个 symbol 某个字段当前时点缺失，就不会追加值
        """
        self.current_dt = dt

        for symbol, field_map in extra_data.items():
            for field, value in field_map.items():
                self.extra_history[symbol][field].append(value)

    def history(self, symbol: str, n: int) -> list[Bar]:
        """
        获取某个标的最近 n 根 bar。
        """
        return self.bar_history.get(symbol, [])[-n:]

    def latest_bar(self, symbol: str) -> Bar | None:
        """
        获取某个标的最新一根 bar。
        """
        bars = self.bar_history.get(symbol, [])
        if not bars:
            return None
        return bars[-1]
这里最重要的设计点

Context 现在正式分成了两类历史：

1. bar_history

基础行情历史

2. extra_history

扩展字段历史

这意味着 AQuant 的策略输入层第一次真正支持：

原生行情字段

扩展研究字段

并且二者已经开始分层，而不是硬混在 Bar 里。

Step 10.1：验证 Context.update_extra_data()
from datetime import datetime
from aquant.core.context import Context
from aquant.portfolio.portfolio import Portfolio

portfolio = Portfolio(initial_cash=100000)
context = Context(portfolio=portfolio)

context.update_extra_data(datetime(2024, 1, 2), {
    "600000.SH": {
        "market_cap": 1000,
        "industry": "bank",
        "factor_score": 0.8,
    }
})

context.update_extra_data(datetime(2024, 1, 3), {
    "600000.SH": {
        "market_cap": 1100,
        "industry": "bank",
        "factor_score": 0.9,
    }
})

print(context.extra_history["600000.SH"]["market_cap"])
print(context.extra_history["600000.SH"]["industry"])
print(context.extra_history["600000.SH"]["factor_score"])
预期输出
[1000, 1100]
['bank', 'bank']
[0.8, 0.9]
七、Step 10.2：升级 DataPortal / DataLine

现在 DataLine 只会从 Bar 里取字段。
我们要把它改成：

先尝试读 Bar 原生字段

如果没有，再去 extra_history 里读扩展字段

这样对策略来说就完全透明了。

文件路径：

aquant/data/portal.py

请把文件替换成下面版本：

from aquant.data.bar import Bar


class DataLine:
    """
    字段代理对象。

    表示某个 symbol 的某个 field 对应的一条“时间序列线”。

    支持两类字段来源：
    1. Bar 原生字段：close, open, volume, prev_close ...
    2. Context.extra_history 中的扩展字段：market_cap, industry, factor_score ...
    """

    def __init__(self, context, symbol: str, field: str):
        self.context = context
        self.symbol = symbol
        self.field = field

    def _is_bar_field(self) -> bool:
        """
        判断该字段是否属于 Bar 原生字段。
        """
        return self.field in getattr(Bar, "__annotations__", {})

    def _get_value_at_index(self, actual_index: int):
        """
        根据实际索引读取对应值。
        """
        if self._is_bar_field():
            bars = self.context.bar_history.get(self.symbol, [])
            if actual_index < 0 or actual_index >= len(bars):
                return None

            bar = bars[actual_index]
            return getattr(bar, self.field)

        # 否则认为是扩展字段
        values = self.context.extra_history.get(self.symbol, {}).get(self.field, [])
        if actual_index < 0 or actual_index >= len(values):
            return None

        return values[actual_index]

    def _get_series_length(self) -> int:
        """
        获取该字段序列长度。

        对原生字段，使用 bar_history 长度。
        对扩展字段，使用对应 extra_history[field] 长度。
        """
        if self._is_bar_field():
            return len(self.context.bar_history.get(self.symbol, []))

        return len(self.context.extra_history.get(self.symbol, {}).get(self.field, []))

    def __getitem__(self, idx: int):
        """
        支持 line[index] 形式访问。

        约定：
        - [0]  表示当前值
        - [-1] 表示前一根
        - [-2] 表示前两根
        """
        series_len = self._get_series_length()
        if series_len == 0:
            return None

        if idx > 0:
            raise IndexError("Positive index is not supported for DataLine. Use 0 or negative indices.")

        actual_index = series_len - 1 + idx
        return self._get_value_at_index(actual_index)

    def get(self, size: int) -> list:
        """
        获取最近 size 个值，按时间从旧到新返回。
        """
        if size <= 0:
            return []

        series_len = self._get_series_length()
        if series_len == 0:
            return []

        start = max(0, series_len - size)
        return [self._get_value_at_index(i) for i in range(start, series_len)]


class DataSymbolView:
    """
    单标的数据视图代理。

    示例：
        d = context.data.symbol("600000.SH")
        d.close[0]
        d.close.get(20)
        d.market_cap[0]
        d.factor_score.get(5)
    """

    def __init__(self, context, symbol: str):
        self.context = context
        self.symbol = symbol

    def __getattr__(self, field: str):
        return DataLine(self.context, self.symbol, field)


class DataPortal:
    """
    数据访问层。

    支持三种使用方式：

    1) 查询式：
        current(symbol, field)
        history(symbol, field, n)

    2) line 风格：
        line(symbol, field)[0]
        line(symbol, field).get(20)

    3) symbol 视图风格：
        symbol("600000.SH").close[0]
        symbol("600000.SH").market_cap[0]
    """

    def __init__(self, context):
        self.context = context

    def current(self, symbol: str, field: str):
        """
        获取当前最新一个字段值。
        """
        return self.line(symbol, field)[0]

    def history(self, symbol: str, field: str, n: int) -> list:
        """
        获取最近 n 个字段值。
        """
        return self.line(symbol, field).get(n)

    def line(self, symbol: str, field: str) -> DataLine:
        return DataLine(self.context, symbol, field)

    def symbol(self, symbol: str) -> DataSymbolView:
        return DataSymbolView(self.context, symbol)
为什么这个设计好

现在策略可以完全不用关心某个字段到底来自哪：

close 来自 Bar

market_cap 来自 extra_history

策略只管：

d = self.context.data.symbol("600000.SH")
d.close[0]
d.market_cap[0]

这就实现了“字段统一访问”。

Step 10.2：验证 DataPortal 可读扩展字段
from datetime import datetime
from aquant.core.context import Context
from aquant.portfolio.portfolio import Portfolio
from aquant.data.bar import Bar

portfolio = Portfolio(initial_cash=100000)
context = Context(portfolio=portfolio)

context.update_bars(datetime(2024, 1, 2), [
    Bar(datetime(2024, 1, 2), "600000.SH", 10.0, 10.2, 9.9, 10.0, 100000, prev_close=9.8)
])
context.update_extra_data(datetime(2024, 1, 2), {
    "600000.SH": {
        "market_cap": 1000,
        "industry": "bank",
        "factor_score": 0.8,
    }
})

context.update_bars(datetime(2024, 1, 3), [
    Bar(datetime(2024, 1, 3), "600000.SH", 10.1, 10.3, 10.0, 10.2, 120000, prev_close=10.0)
])
context.update_extra_data(datetime(2024, 1, 3), {
    "600000.SH": {
        "market_cap": 1100,
        "industry": "bank",
        "factor_score": 0.9,
    }
})

d = context.data.symbol("600000.SH")

print("close[0]:", d.close[0])
print("market_cap[0]:", d.market_cap[0])
print("industry[0]:", d.industry[0])
print("factor_score.get(2):", d.factor_score.get(2))
预期输出
close[0]: 10.2
market_cap[0]: 1100
industry[0]: bank
factor_score.get(2): [0.8, 0.9]
八、Step 10.3：写一个使用扩展字段的策略

现在写一个真正读取扩展字段的策略。

例如：

如果 factor_score > 0.8 且无仓，则买入

如果 factor_score < 0.5 且有可卖仓位，则卖出

文件路径：

aquant/examples/factor_score_strategy.py

代码如下：

from aquant.strategy.base import Strategy


class FactorScoreStrategy(Strategy):
    """
    使用扩展字段 factor_score 的示例策略。

    规则：
    - factor_score > buy_threshold 且当前无仓 -> 买入
    - factor_score < sell_threshold 且有可卖仓位 -> 卖出
    """

    def __init__(
        self,
        context,
        target_symbol: str,
        buy_threshold: float = 0.8,
        sell_threshold: float = 0.5,
        lot_size: int = 100,
    ):
        super().__init__(context=context, lot_size=lot_size)
        self.target_symbol = target_symbol
        self.buy_threshold = buy_threshold
        self.sell_threshold = sell_threshold

    def on_bars(self, dt, bars, portfolio):
        d = self.context.data.symbol(self.target_symbol)
        score = d.factor_score[0]

        if score is None:
            return

        pos = portfolio.get_position(self.target_symbol)

        if score > self.buy_threshold and pos.qty == 0:
            self.buy(symbol=self.target_symbol, qty=100, dt=dt)

        elif score < self.sell_threshold and pos.sellable_qty > 0:
            self.sell(symbol=self.target_symbol, qty=pos.sellable_qty, dt=dt)
九、Step 10.4：因为 Engine 现在只更新 bar，不更新 extra_data，所以先做一个“手动推进 extra_data”的 demo

为了不一下子重构 Engine 太猛，我们先做一个 demo，演示如何在数据推进的同时也推进 extra_data。

但为了框架更完整，这一步其实最好还是让 DataFeed 同时支持 extra data。
所以我们直接做更合理的版本：扩展 DataFeed。

十、Step 10.5：升级 DataFeed，支持 extra_data_by_dt

文件路径：

aquant/data/feed.py

请把它替换成下面版本：

from aquant.data.bar import Bar


class DataFeed:
    """
    最简单的数据推进器。

    输入格式：
    data_by_dt = {
        dt1: [Bar(...), Bar(...)],
        dt2: [Bar(...), Bar(...)],
    }

    可选扩展字段格式：
    extra_data_by_dt = {
        dt1: {
            "600000.SH": {"market_cap": 1000, "factor_score": 0.8},
            "000001.SZ": {"market_cap": 2000, "factor_score": 0.7},
        },
        dt2: {
            ...
        }
    }

    它的职责：
    - 按时间顺序推进 bar 数据
    - 按时间顺序提供扩展字段
    """

    def __init__(self, data_by_dt: dict, extra_data_by_dt: dict | None = None):
        self.data_by_dt = dict(sorted(data_by_dt.items(), key=lambda x: x[0]))
        self.extra_data_by_dt = extra_data_by_dt or {}

        self._dts = list(self.data_by_dt.keys())
        self._index = 0

    def eof(self) -> bool:
        return self._index >= len(self._dts)

    def next_bars(self) -> list[Bar]:
        if self.eof():
            return []

        dt = self._dts[self._index]
        bars = self.data_by_dt[dt]
        self._index += 1
        return bars

    def current_dt(self):
        if self._index == 0:
            return None
        return self._dts[self._index - 1]

    def current_extra_data(self) -> dict:
        """
        返回当前时点对应的扩展字段。
        """
        dt = self.current_dt()
        if dt is None:
            return {}
        return self.extra_data_by_dt.get(dt, {})
为什么这里要升级 DataFeed

因为“扩展字段”本质上也是时间推进的一部分。
如果 bar 在走、extra_data 不走，那你的策略输入层就不完整。

所以把它也纳入 Feed 是更自然的设计。

十一、Step 10.6：升级 Engine，让它同时推进 extra_data

文件路径：

aquant/core/engine.py

请把它替换成下面版本：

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
    - 更新 context（bars + extra_data）
    - 驱动策略
    - 提交订单
    - 撮合成交
    - 更新账户
    - 记录快照
    - 触发日终结转
    - 运行 analyzers
    - 返回 BacktestResult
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
            extra_data = self.feed.current_extra_data()

            # 1. 更新 context：bars + extra_data
            self.strategy.context.update_bars(dt, bars)
            self.strategy.context.update_extra_data(dt, extra_data)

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

        for analyzer in self.analyzers:
            self.analysis_results[analyzer.name] = analyzer.analyze(self.portfolio)

        return BacktestResult(
            portfolio=self.portfolio,
            analysis=self.analysis_results
        )
十二、Step 10.7：写 demo 跑 FactorScoreStrategy

新建文件：

run_factor_score_demo.py

代码如下：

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
from aquant.examples.factor_score_strategy import FactorScoreStrategy
from aquant.rules.cn_stock import CNStockRule
from aquant.analyzers.returns import ReturnsAnalyzer
from aquant.analyzers.drawdown import DrawdownAnalyzer
from aquant.analyzers.trades import TradeStatsAnalyzer
from aquant.config.backtest import BacktestConfig
from aquant.config.broker import BrokerConfig


def main():
    backtest_cfg = BacktestConfig(
        name="factor_score_demo",
        initial_cash=100000,
        notes="扩展字段 factor_score 示例"
    )

    broker_cfg = BrokerConfig(
        commission_rate=0.0003,
        tax_rate=0.001,
        lot_size=100
    )

    data = {
        datetime(2024, 1, 2): [
            Bar(datetime(2024, 1, 2), "600000.SH", 10.0, 10.2, 9.9, 10.0, 100000, prev_close=9.8)
        ],
        datetime(2024, 1, 3): [
            Bar(datetime(2024, 1, 3), "600000.SH", 10.2, 10.4, 10.1, 10.3, 100000, prev_close=10.0)
        ],
        datetime(2024, 1, 4): [
            Bar(datetime(2024, 1, 4), "600000.SH", 10.3, 10.5, 10.2, 10.4, 100000, prev_close=10.3)
        ],
        datetime(2024, 1, 5): [
            Bar(datetime(2024, 1, 5), "600000.SH", 10.0, 10.2, 9.9, 10.0, 100000, prev_close=10.4)
        ],
    }

    extra_data = {
        datetime(2024, 1, 2): {
            "600000.SH": {"factor_score": 0.85, "market_cap": 1000, "industry": "bank"}
        },
        datetime(2024, 1, 3): {
            "600000.SH": {"factor_score": 0.90, "market_cap": 1100, "industry": "bank"}
        },
        datetime(2024, 1, 4): {
            "600000.SH": {"factor_score": 0.78, "market_cap": 1150, "industry": "bank"}
        },
        datetime(2024, 1, 5): {
            "600000.SH": {"factor_score": 0.40, "market_cap": 900, "industry": "bank"}
        },
    }

    rule = CNStockRule()
    portfolio = Portfolio(initial_cash=backtest_cfg.initial_cash, market_rule=rule)
    context = Context(portfolio=portfolio)

    feed = DataFeed(data_by_dt=data, extra_data_by_dt=extra_data)
    strategy = FactorScoreStrategy(
        context=context,
        target_symbol="600000.SH",
        buy_threshold=0.8,
        sell_threshold=0.5,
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

    print("========== Factor Score Demo ==========")
    print(result.summary())

    print("\n========== Analyzer 结果 ==========")
    for name, value in result.analysis.items():
        print(name, "=>", value)


if __name__ == "__main__":
    main()
Step 10.7：运行验证
python run_factor_score_demo.py
你应该关注的行为

这组数据应表现为：

1 月 2 日：factor_score = 0.85，大于买入阈值，买入

1 月 3 日：仍高，但已经有仓，不重复买

1 月 4 日：0.78，介于阈值之间，不操作

1 月 5 日：0.40，小于卖出阈值，卖出

如果这个链路走通，说明：

extra_data 已随时间推进

DataPortal 能统一读取扩展字段

策略真正用上了扩展字段

十三、Step 10.8：补测试

新建文件：

tests/test_extra_fields.py

代码如下：

from datetime import datetime

from aquant.core.context import Context
from aquant.portfolio.portfolio import Portfolio
from aquant.data.bar import Bar


def test_context_should_store_extra_data_history():
    portfolio = Portfolio(initial_cash=100000)
    context = Context(portfolio=portfolio)

    context.update_extra_data(datetime(2024, 1, 2), {
        "600000.SH": {"market_cap": 1000, "factor_score": 0.8}
    })
    context.update_extra_data(datetime(2024, 1, 3), {
        "600000.SH": {"market_cap": 1100, "factor_score": 0.9}
    })

    assert context.extra_history["600000.SH"]["market_cap"] == [1000, 1100]
    assert context.extra_history["600000.SH"]["factor_score"] == [0.8, 0.9]


def test_data_portal_should_read_bar_and_extra_fields_together():
    portfolio = Portfolio(initial_cash=100000)
    context = Context(portfolio=portfolio)

    context.update_bars(datetime(2024, 1, 2), [
        Bar(datetime(2024, 1, 2), "600000.SH", 10.0, 10.2, 9.9, 10.0, 100000, prev_close=9.8)
    ])
    context.update_extra_data(datetime(2024, 1, 2), {
        "600000.SH": {"market_cap": 1000, "factor_score": 0.8}
    })

    d = context.data.symbol("600000.SH")

    assert d.close[0] == 10.0
    assert d.market_cap[0] == 1000
    assert d.factor_score[0] == 0.8


def test_data_portal_should_return_extra_history_window():
    portfolio = Portfolio(initial_cash=100000)
    context = Context(portfolio=portfolio)

    context.update_extra_data(datetime(2024, 1, 2), {
        "600000.SH": {"factor_score": 0.8}
    })
    context.update_extra_data(datetime(2024, 1, 3), {
        "600000.SH": {"factor_score": 0.9}
    })

    d = context.data.symbol("600000.SH")
    assert d.factor_score.get(2) == [0.8, 0.9]
Step 10.8：运行测试
pytest -q
预期输出

你应该看到所有测试继续通过。新增这 3 个测试必须通过。

十四、这一步完成后，AQuant 发生了什么本质变化

Step 10 的意义非常大。

变化 1：策略输入层终于真正可扩展了

现在不是只有 Bar 字段能读，
而是任何你推进进 extra_data 的字段都能统一访问。

这已经非常接近你最早要的目标。

变化 2：原生字段和扩展字段统一访问

策略里不需要区分：

这是 close

还是 factor_score

都能写成：

d.close[0]
d.factor_score[0]

这就是数据访问层设计成功的标志。

变化 3：AQuant 已经开始有“研究数据框架”的味道了

到这一步，AQuant 已不只是交易回测器了。
它已经开始具备：

交易执行

账户状态

统一数据访问

扩展研究字段

这对后面做因子策略、选股策略非常重要。

十五、当前版本的局限

这一版仍然有一些刻意没做满的地方：

extra_data 依赖调用方按时间正确推进

如果某天缺少某字段，不会自动补空值对齐

不支持多字段批量切片

不支持横截面查询

还没有 DataFrame / pandas 形式返回

还没有多源优先级/冲突合并规则

这些都可以后续做，但当前这一步已经把架构最关键的一层立起来了。

十六、你现在应该检查什么

请你确认：

Context 是否已经有 extra_history

DataPortal / DataLine 是否已经支持扩展字段

DataFeed 是否已经支持 extra_data_by_dt

Engine 是否已经会推进 extra_data

FactorScoreStrategy demo 是否能跑通

tests/test_extra_fields.py 是否通过

只要这些都 OK，Step 10 就完成了。

十七、下一步最自然的方向

接下来最值得做的是 AQuant Step 11：指标系统（Indicator Layer）。

因为现在我们已经有：

DataLine

扩展字段

统一数据访问

下一步就该把“基于 DataLine 做指标”这层补起来，让你开始能写更像 backtrader 的东西，例如：

SMA

EMA

ATR

RSI

并且策略里可以写成类似：

self.sma_short[0]
self.sma_long[0]

这会是 AQuant 从“数据访问像 backtrader”往“指标体验也开始像 backtrader”迈进的一步。

下一条我可以继续直接带你做 Step 11。