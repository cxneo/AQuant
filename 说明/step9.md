这次我把第 9 步按“更接近 backtrader 的数据访问体验”重做：保留 DataPortal 作为底层，但在它上面加一层 DataLine/字段代理，让策略能用更像 self.data.close[0] 的方式拿数据。这样既不推翻 AQuant 当前结构，也能把可扩展性和易用性兼顾起来。

已思考 17s

可以，这次我们把 第 9 步重做，而且按更接近 backtrader 的思路来做。

先说结论：

我们不推翻 DataPortal，而是在它上面加一层 DataLine / 字段代理。

这样 AQuant 会变成两层：

底层：DataPortal

负责统一取数据

适合以后接多源数据、基本面、因子

上层：DataLine

负责提供更像 backtrader 的使用体验

让策略可以写出接近 self.data.close[0] 这样的风格

backtrader 本身的数据访问之所以灵活，核心就在于它把 Data Feeds、Indicators、Strategies 都抽象成了 Lines，策略里可以直接通过 self.data/self.datas 访问这些 feed，并对 line 做索引和组合运算；它也支持扩展 data feed 的 lines，让额外字段像 close 一样被访问。

所以这次第 9 步，我们要做的不是只保留：

self.context.data.current("600000.SH", "close")
self.context.data.history("600000.SH", "close", 20)

而是进一步支持这种更自然的写法：

close = self.context.data.line("600000.SH", "close")
curr = close[0]
prev = close[-1]
window = close.get(20)

这会比纯查询式 API 更接近 backtrader 的使用感。

一、这次重做第 9 步的目标

完成后你会拥有三种数据访问方式：

1. 查询式
self.context.data.current("600000.SH", "close")
self.context.data.history("600000.SH", "close", 20)
2. 字段代理式
close = self.context.data.line("600000.SH", "close")
close[0]
close[-1]
close.get(20)
3. 单标的快捷代理式
d = self.context.data.symbol("600000.SH")
d.close[0]
d.close.get(20)
d.prev_close[0]
d.paused[0]

其中第 3 种会最像 backtrader 的思路，只不过我们先不直接做 self.data.close[0] 那么激进，而是先做成：

self.context.data.symbol("600000.SH").close[0]

这一步是更稳的过渡。

二、为什么不一步直接做成 self.data.close[0]

因为 backtrader 的 self.data.close 背后是一整套 line system，不只是一个小语法糖。官方文档里明确把 “lines” 作为核心概念：Data Feeds、Indicators、Strategies 都有 lines，data feeds 也会自动作为 self.data/self.datas 提供给策略。

AQuant 现在还没有完整的：

多 data feed 管理

line 运算体系

indicator line 体系

minperiod / automatic iteration

所以如果你现在强行模仿成 self.data.close[0]，外表像了，底层却不稳。

更好的路线是：

先把 DataLine 做出来

再把 DataSymbolView 做出来

后面如果你愿意，再往 self.data.close[0] 演进

三、这一阶段要做什么

这次 Step 9 我们做 6 件事：

保留 DataPortal.current/history

新增 DataLine

新增 DataSymbolView

扩展 DataPortal 支持：

line(symbol, field)

symbol(symbol_code)

改一个策略，真正使用 DataLine

补 demo 和测试

四、目录结构调整

我们仍然只改 aquant/data/portal.py，不新增太多文件，先把结构压在一个地方，便于你理解。

如果你后面觉得稳定了，再把 DataLine / DataSymbolView 抽出去。

文件还是：

aquant/data/portal.py
五、Step 9.1：重写 aquant/data/portal.py

请把 aquant/data/portal.py 替换成下面这个版本。

from aquant.data.bar import Bar


class DataLine:
    """
    字段代理对象。

    用来表示某个 symbol 的某个 field 对应的一条“时间序列线”。

    示例：
        close = context.data.line("600000.SH", "close")
        close[0]    # 当前值
        close[-1]   # 前一根值
        close.get(5)  # 最近5个值

    设计说明：
    - 这是向 backtrader 的 lines 风格靠拢的一步
    - 但当前仍然基于 Context 的 bar_history 实现
    - 暂时不做复杂运算符重载，只先支持访问
    """

    def __init__(self, context, symbol: str, field: str):
        self.context = context
        self.symbol = symbol
        self.field = field

    def _get_bar_field(self, bar: Bar):
        """
        从单个 bar 上读取字段值。
        """
        if not hasattr(bar, self.field):
            raise AttributeError(f"Bar has no field '{self.field}'")
        return getattr(bar, self.field)

    def __getitem__(self, idx: int):
        """
        支持 line[index] 形式访问。

        约定：
        - [0]  表示当前 bar
        - [-1] 表示前一根 bar
        - [-2] 表示前两根 bar

        说明：
        当前我们不支持正数 [1] 表示未来，因为回测里未来数据不应被访问。
        """
        bars = self.context.bar_history.get(self.symbol, [])
        if not bars:
            return None

        if idx > 0:
            raise IndexError("Positive index is not supported for DataLine. Use 0 or negative indices.")

        actual_index = len(bars) - 1 + idx
        if actual_index < 0 or actual_index >= len(bars):
            return None

        return self._get_bar_field(bars[actual_index])

    def get(self, size: int) -> list:
        """
        获取最近 size 个值，按时间从旧到新返回。

        示例：
            close.get(3) -> [older, ..., latest]
        """
        if size <= 0:
            return []

        bars = self.context.bar_history.get(self.symbol, [])[-size:]
        return [self._get_bar_field(bar) for bar in bars]


class DataSymbolView:
    """
    单标的数据视图代理。

    目标：
    让策略可以写出更像 backtrader 的访问方式，例如：
        d = context.data.symbol("600000.SH")
        d.close[0]
        d.close.get(20)
        d.prev_close[0]

    它通过 __getattr__ 动态返回 DataLine。
    """

    def __init__(self, context, symbol: str):
        self.context = context
        self.symbol = symbol

    def __getattr__(self, field: str):
        """
        动态把字段访问转成 DataLine。
        """
        return DataLine(self.context, self.symbol, field)


class DataPortal:
    """
    数据访问层。

    当前支持三种使用方式：

    1) 查询式：
        current(symbol, field)
        history(symbol, field, n)

    2) line 风格：
        line(symbol, field)[0]
        line(symbol, field).get(20)

    3) symbol 视图风格：
        symbol("600000.SH").close[0]
        symbol("600000.SH").close.get(20)

    当前字段主要来自 Bar 对象，例如：
    - open
    - high
    - low
    - close
    - volume
    - prev_close
    - paused
    - amount

    未来可以扩展到：
    - market_cap
    - factor_xxx
    - fundamentals
    """

    def __init__(self, context):
        self.context = context

    def _get_bar_field(self, bar: Bar, field: str):
        """
        从单个 bar 上读取字段。
        """
        if not hasattr(bar, field):
            raise AttributeError(f"Bar has no field '{field}'")
        return getattr(bar, field)

    def current(self, symbol: str, field: str):
        """
        获取某个标的当前最新一个字段值。
        """
        latest_bar = self.context.latest_bar(symbol)
        if latest_bar is None:
            return None
        return self._get_bar_field(latest_bar, field)

    def history(self, symbol: str, field: str, n: int) -> list:
        """
        获取某个标的最近 n 根 bar 的某个字段值列表。
        """
        bars = self.context.history(symbol, n)
        return [self._get_bar_field(bar, field) for bar in bars]

    def line(self, symbol: str, field: str) -> DataLine:
        """
        返回某个 symbol + field 对应的 DataLine。
        """
        return DataLine(self.context, symbol, field)

    def symbol(self, symbol: str) -> DataSymbolView:
        """
        返回某个 symbol 的字段代理视图。
        """
        return DataSymbolView(self.context, symbol)
六、为什么这个设计更接近 backtrader

backtrader 的核心体验不是 current/history，而是：

数据 feed 自动进策略

每个字段是 line

line 可索引

line 可扩展

现在我们虽然还没做完整 line system，但已经有了关键的第一步：

1. DataLine

让字段变成“可索引时间序列代理”。

2. DataSymbolView

让单标的数据访问更自然。

所以你现在已经可以这样写：

d = self.context.data.symbol("600000.SH")
curr = d.close[0]
prev = d.close[-1]
window = d.close.get(20)

这就明显比：

self.context.data.current(...)
self.context.data.history(...)

更接近 backtrader 风格了。backtrader 官方文档里也强调 data feeds 会自动成为策略成员，而 lines 是核心概念；扩展 data feed 时也会把新字段作为新 lines 暴露出来。

七、Step 9.2：Context 基本不用大改，只确认 data 已挂好

请确认 aquant/core/context.py 是下面这个版本。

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
    """

    def __init__(self, portfolio: Portfolio):
        self.portfolio = portfolio
        self.current_dt = None

        # 每个 symbol 对应的历史 bars
        self.bar_history: dict[str, list[Bar]] = defaultdict(list)

        # 数据访问层
        self.data = DataPortal(context=self)

    def update_bars(self, dt, bars: list[Bar]) -> None:
        """
        更新当前时点和历史 bar 缓存。
        """
        self.current_dt = dt
        for bar in bars:
            self.bar_history[bar.symbol].append(bar)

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

这里的重点不是改 Context，而是确保：

self.data = DataPortal(context=self)

已经存在。

八、Step 9.3：先手动验证新的 DataLine / SymbolView

运行下面这段测试代码：

from datetime import datetime
from aquant.core.context import Context
from aquant.portfolio.portfolio import Portfolio
from aquant.data.bar import Bar

portfolio = Portfolio(initial_cash=100000)
context = Context(portfolio=portfolio)

context.update_bars(datetime(2024, 1, 2), [
    Bar(datetime(2024, 1, 2), "600000.SH", 10.0, 10.2, 9.9, 10.0, 100000, prev_close=9.8)
])
context.update_bars(datetime(2024, 1, 3), [
    Bar(datetime(2024, 1, 3), "600000.SH", 10.1, 10.3, 10.0, 10.2, 120000, prev_close=10.0)
])

# 查询式
print("current close:", context.data.current("600000.SH", "close"))
print("history close:", context.data.history("600000.SH", "close", 2))

# line 风格
close_line = context.data.line("600000.SH", "close")
print("close[0]:", close_line[0])
print("close[-1]:", close_line[-1])
print("close.get(2):", close_line.get(2))

# symbol 视图风格
d = context.data.symbol("600000.SH")
print("d.close[0]:", d.close[0])
print("d.prev_close[0]:", d.prev_close[0])
print("d.volume.get(2):", d.volume.get(2))
预期输出

你应该看到类似：

current close: 10.2
history close: [10.0, 10.2]
close[0]: 10.2
close[-1]: 10.0
close.get(2): [10.0, 10.2]
d.close[0]: 10.2
d.prev_close[0]: 10.0
d.volume.get(2): [100000, 120000]

如果这些都对，说明新的数据访问层结构已经成立了。

九、Step 9.4：把 SmaCrossStrategy 改成用 DataLine 风格

现在把 aquant/examples/sma_cross.py 改成下面版本。

from aquant.strategy.base import Strategy


class SmaCrossStrategy(Strategy):
    """
    最简单的均线策略：

    - 短均线上穿长均线：买入
    - 短均线下穿长均线：卖出

    当前版本使用 DataLine / DataSymbolView 风格访问数据。
    """

    def __init__(
        self,
        context,
        target_symbol: str,
        short_window: int = 3,
        long_window: int = 5,
        lot_size: int = 100,
    ):
        super().__init__(context=context, lot_size=lot_size)
        self.target_symbol = target_symbol
        self.short_window = short_window
        self.long_window = long_window

    def on_bars(self, dt, bars, portfolio):
        d = self.context.data.symbol(self.target_symbol)
        closes = d.close.get(self.long_window)

        if len(closes) < self.long_window:
            return

        short_ma = sum(closes[-self.short_window:]) / self.short_window
        long_ma = sum(closes[-self.long_window:]) / self.long_window

        pos = portfolio.get_position(self.target_symbol)

        if short_ma > long_ma and pos.qty == 0:
            self.buy(symbol=self.target_symbol, qty=100, dt=dt)

        elif short_ma < long_ma and pos.sellable_qty > 0:
            self.sell(symbol=self.target_symbol, qty=pos.sellable_qty, dt=dt)
为什么这版更好

之前是：

closes = self.context.data.history(self.target_symbol, "close", self.long_window)

现在是：

d = self.context.data.symbol(self.target_symbol)
closes = d.close.get(self.long_window)

这个写法已经开始有 backtrader 的味道了：

先拿 symbol 视图

再拿字段 line

再取窗口

比纯查询式更自然。

十、Step 9.5：写一个专门验证 DataLine 的策略 demo

新建文件：

aquant/examples/dataline_demo.py

代码如下：

from aquant.strategy.base import Strategy


class DataLineDemoStrategy(Strategy):
    """
    用于验证 DataLine / DataSymbolView 的策略。

    行为：
    - 如果 close[0] > prev_close[0] 且当前无仓，则买入
    - 如果 close[0] < prev_close[0] 且有可卖仓位，则卖出
    - 如果 paused[0] 为 True，则跳过
    """

    def __init__(self, context, target_symbol: str, lot_size: int = 100):
        super().__init__(context=context, lot_size=lot_size)
        self.target_symbol = target_symbol

    def on_bars(self, dt, bars, portfolio):
        d = self.context.data.symbol(self.target_symbol)

        paused = d.paused[0]
        close = d.close[0]
        prev_close = d.prev_close[0]

        if paused is None or close is None or prev_close is None:
            return

        if paused:
            return

        pos = portfolio.get_position(self.target_symbol)

        if close > prev_close and pos.qty == 0:
            self.buy(symbol=self.target_symbol, qty=100, dt=dt)

        elif close < prev_close and pos.sellable_qty > 0:
            self.sell(symbol=self.target_symbol, qty=pos.sellable_qty, dt=dt)
十一、Step 9.6：写 demo 运行它

新建文件：

run_dataline_demo.py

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
from aquant.examples.dataline_demo import DataLineDemoStrategy
from aquant.rules.cn_stock import CNStockRule
from aquant.analyzers.returns import ReturnsAnalyzer
from aquant.analyzers.drawdown import DrawdownAnalyzer
from aquant.analyzers.trades import TradeStatsAnalyzer
from aquant.config.backtest import BacktestConfig
from aquant.config.broker import BrokerConfig


def main():
    backtest_cfg = BacktestConfig(
        name="dataline_demo",
        initial_cash=100000,
        notes="DataLine 示例"
    )

    broker_cfg = BrokerConfig(
        commission_rate=0.0003,
        tax_rate=0.001,
        lot_size=100
    )

    data = {
        datetime(2024, 1, 2): [
            Bar(datetime(2024, 1, 2), "600000.SH", 10.0, 10.2, 9.9, 10.1, 100000, prev_close=10.0, paused=False)
        ],
        datetime(2024, 1, 3): [
            Bar(datetime(2024, 1, 3), "600000.SH", 10.0, 10.1, 9.8, 9.9, 100000, prev_close=10.1, paused=False)
        ],
        datetime(2024, 1, 4): [
            Bar(datetime(2024, 1, 4), "600000.SH", 10.0, 10.2, 9.9, 10.0, 100000, prev_close=9.9, paused=True)
        ],
        datetime(2024, 1, 5): [
            Bar(datetime(2024, 1, 5), "600000.SH", 10.1, 10.3, 10.0, 10.2, 100000, prev_close=10.0, paused=False)
        ],
    }

    rule = CNStockRule()
    portfolio = Portfolio(initial_cash=backtest_cfg.initial_cash, market_rule=rule)
    context = Context(portfolio=portfolio)

    feed = DataFeed(data)
    strategy = DataLineDemoStrategy(
        context=context,
        target_symbol="600000.SH",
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

    print("========== DataLine Demo ==========")
    print(result.summary())

    print("\n========== Analyzer 结果 ==========")
    for name, value in result.analysis.items():
        print(name, "=>", value)


if __name__ == "__main__":
    main()
Step 9.6：运行验证
python run_dataline_demo.py
你应该关注的行为

这里的数据应该触发：

第一天上涨，买入

第二天下跌，卖出

第三天停牌，跳过

第四天上涨，再次买入

如果逻辑走通，说明新的 DataLine 访问方式已经真正进入策略链路。

十二、Step 9.7：补测试

新建文件：

tests/test_data_line.py

代码如下：

from datetime import datetime

from aquant.core.context import Context
from aquant.portfolio.portfolio import Portfolio
from aquant.data.bar import Bar


def test_data_line_index_and_get():
    portfolio = Portfolio(initial_cash=100000)
    context = Context(portfolio=portfolio)

    context.update_bars(datetime(2024, 1, 2), [
        Bar(datetime(2024, 1, 2), "600000.SH", 10.0, 10.2, 9.9, 10.0, 100000, prev_close=9.8)
    ])
    context.update_bars(datetime(2024, 1, 3), [
        Bar(datetime(2024, 1, 3), "600000.SH", 10.1, 10.3, 10.0, 10.2, 120000, prev_close=10.0)
    ])

    close = context.data.line("600000.SH", "close")

    assert close[0] == 10.2
    assert close[-1] == 10.0
    assert close.get(2) == [10.0, 10.2]


def test_data_symbol_view():
    portfolio = Portfolio(initial_cash=100000)
    context = Context(portfolio=portfolio)

    context.update_bars(datetime(2024, 1, 2), [
        Bar(datetime(2024, 1, 2), "600000.SH", 10.0, 10.2, 9.9, 10.0, 100000, prev_close=9.8, paused=False)
    ])

    d = context.data.symbol("600000.SH")

    assert d.close[0] == 10.0
    assert d.prev_close[0] == 9.8
    assert d.paused[0] is False


def test_data_line_should_return_none_when_not_enough_history():
    portfolio = Portfolio(initial_cash=100000)
    context = Context(portfolio=portfolio)

    context.update_bars(datetime(2024, 1, 2), [
        Bar(datetime(2024, 1, 2), "600000.SH", 10.0, 10.2, 9.9, 10.0, 100000, prev_close=9.8)
    ])

    close = context.data.line("600000.SH", "close")

    assert close[0] == 10.0
    assert close[-1] is None
Step 9.7：运行测试
pytest -q
预期输出

你应该看到所有测试通过。具体通过数量取决于你现在累计了多少测试，但这 3 个新增测试必须通过。

十三、这次重做后的第 9 步，AQuant 比上一个版本好在哪里

这次的优势非常明确。

1. 仍然保留了 DataPortal 的工程可扩展性

后面你接多源数据仍然方便。

2. 又获得了更接近 backtrader 的使用体验

现在策略不只是 current/history 查询了，而是开始能写：

d = self.context.data.symbol("600000.SH")
d.close[0]
d.close.get(20)
3. 为后续指标系统打下了更好的基础

因为指标系统天然更适合挂在“line 风格对象”上，而不是纯查询 API 上。

十四、这一步还没有做到什么

这一步虽然已经更像 backtrader，但还没做到完整 line system：

还没有 self.data.close[0] 这种顶级快捷形式

还没有 line 运算符重载

还没有 indicator line chaining

还没有多 data feed 自动别名管理

还没有最小周期自动管理

这些都属于更重的抽象，后面可以继续做。

十五、我对你当前项目的建议

这一步做完以后，AQuant 的数据访问层已经进入一个很不错的中间状态：

比纯查询式更自然

比完整 backtrader lines system 更轻

更适合你现在从 0 到 1 的阶段

这是一个很好的平衡点。

十六、你现在最好检查的内容

请确认这些点：

aquant/data/portal.py 是否已经重写

DataLine / DataSymbolView 是否已经存在

Context.data.line() 和 Context.data.symbol() 是否可用

SmaCrossStrategy 是否已经改成 d.close.get(...)

run_dataline_demo.py 是否能跑通

新增测试是否通过

只要这些都 OK，这次重做后的第 9 步就完成了。

十七、下一步最自然的方向

接下来最值得做的是 AQuant Step 10：扩展字段与多源数据输入。

也就是在现在的 DataPortal + DataLine 基础上，继续支持：

extra_fields

market_cap

industry

factor_score

多源合并访问

这样你前面一直强调的那句话就能彻底落地：

策略需要什么输入，就配置什么数据，然后策略里面去拿。

下一条我可以继续直接带你做 Step 10。