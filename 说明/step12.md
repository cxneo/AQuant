这一步我们继续往“更像 backtrader 的使用体验”推进，但仍然保持 AQuant 的结构清晰。先补最常用的 EMA / ATR / RSI，再把指标之间的组合用法铺平，避免一下子做成太重的 line 体系。

已思考 9s

好，继续 AQuant Step 12：指标扩展与更像 backtrader 的 line 体验。

这一步我们在 Step 11 的基础上继续往前推进，让 AQuant 的指标层更实用一些。

这次不做太重的完整 line algebra，而是先补最常用、最值当的几个指标：

EMA

RSI

ATR

并且继续保持现在这条结构主线：

DataLine

Indicator(LineIndicator)

Strategy 在 __init__ 里构造指标

在 on_bars() 里通过 [0] / [-1] 读取

这已经很接近 backtrader 的核心使用体验了。

一、这一步要解决什么问题

到 Step 11 为止，你已经能写：

self.sma_short[0]
self.sma_long[0]

但如果只支持 SMA，策略表达力还是太有限。

真实策略开发里最常见的第二批指标往往就是：

EMA：更灵敏的均线

RSI：最经典的动量/超买超卖指标

ATR：波动率和止损相关最常用指标

所以 Step 12 的目标是：

把 AQuant 的指标层从“只有一个例子”升级成“开始真正可用”。

二、这一步的设计原则
原则 1：指标继续基于 DataLine

不要绕开 Step 9/10/11 的结构。

原则 2：指标继续通过 [0] / get(n) 读取

保持统一体验。

原则 3：先做“按需计算版”

当前不做复杂缓存图谱，先保证逻辑正确、接口稳定。

原则 4：优先实现最常用指标

不要一口气塞十几个。

三、这一阶段的目录结构

我们新增 3 个文件：

AQuant/
├── aquant/
│   ├── indicators/
│   │   ├── base.py
│   │   ├── sma.py
│   │   ├── ema.py
│   │   ├── rsi.py
│   │   └── atr.py
Step 12.0：创建文件
touch AQuant/aquant/indicators/ema.py
touch AQuant/aquant/indicators/rsi.py
touch AQuant/aquant/indicators/atr.py
四、先补 EMA
为什么先做 EMA

因为它和 SMA 最接近，最容易在现有架构上接进去，而且策略里很常用。

Step 12.1：编写 aquant/indicators/ema.py
from aquant.indicators.base import LineIndicator


class EMA(LineIndicator):
    """
    Exponential Moving Average，指数移动平均。

    特点：
    - 对最新数据更敏感
    - 常用于趋势跟踪和金叉死叉

    当前实现：
    - 若历史不足 period，则返回 None
    - 用窗口内数据递推计算 EMA
    """

    def _calculate_ema(self, values: list[float]) -> float | None:
        """
        对一段完整序列计算 EMA。
        第一项用该序列前 period 个值的简单均值初始化。
        """
        if len(values) < self.period:
            return None

        multiplier = 2 / (self.period + 1)

        # 初始 EMA 用前 period 个值的 SMA
        ema = sum(values[:self.period]) / self.period

        # 从第 period 个值开始递推
        for price in values[self.period:]:
            ema = (price - ema) * multiplier + ema

        return ema

    def _calculate_at_offset(self, offset: int):
        """
        计算某个 offset 下的 EMA 值。
        """
        need = self.period + abs(offset)
        series = self.line.get(need)

        if len(series) < need:
            return None

        end = len(series) + offset if offset < 0 else len(series)
        if end <= 0:
            return None

        window = series[:end]
        return self._calculate_ema(window)
Step 12.1：验证 EMA
from datetime import datetime
from aquant.core.context import Context
from aquant.portfolio.portfolio import Portfolio
from aquant.data.bar import Bar
from aquant.indicators.ema import EMA

portfolio = Portfolio(initial_cash=100000)
context = Context(portfolio=portfolio)

prices = [10, 11, 12, 13, 14]
dates = [
    datetime(2024, 1, 2),
    datetime(2024, 1, 3),
    datetime(2024, 1, 4),
    datetime(2024, 1, 5),
    datetime(2024, 1, 8),
]

for dt, price in zip(dates, prices):
    context.update_bars(dt, [
        Bar(dt, "600000.SH", price, price, price, price, 100000, prev_close=price)
    ])

d = context.data.symbol("600000.SH")
ema3 = EMA(d.close, period=3)

print("EMA[0]:", ema3[0])
print("EMA[-1]:", ema3[-1])
预期输出说明

只要：

EMA[0] 返回一个浮点数

EMA[-1] 返回一个浮点数

且 EMA[0] > EMA[-1]

就说明逻辑基本正确。

这组递增价格下，EMA 应该递增。

五、补 RSI
为什么 RSI 值得先做

这是最经典的动量指标之一，几乎每个量化框架都会有。

Step 12.2：编写 aquant/indicators/rsi.py
from aquant.indicators.base import LineIndicator


class RSI(LineIndicator):
    """
    Relative Strength Index，相对强弱指标。

    当前实现：
    - 采用最常见的简化版本
    - 若历史不足 period + 1，则返回 None
    """

    def _calculate_at_offset(self, offset: int):
        need = self.period + 1 + abs(offset)
        series = self.line.get(need)

        if len(series) < need:
            return None

        end = len(series) + offset if offset < 0 else len(series)
        start = 0
        prices = series[start:end]

        if len(prices) < self.period + 1:
            return None

        gains = []
        losses = []

        for i in range(1, len(prices)):
            diff = prices[i] - prices[i - 1]
            if diff > 0:
                gains.append(diff)
                losses.append(0.0)
            else:
                gains.append(0.0)
                losses.append(abs(diff))

        avg_gain = sum(gains[-self.period:]) / self.period
        avg_loss = sum(losses[-self.period:]) / self.period

        if avg_loss == 0:
            return 100.0

        rs = avg_gain / avg_loss
        rsi = 100 - (100 / (1 + rs))
        return rsi
Step 12.2：验证 RSI
from datetime import datetime
from aquant.core.context import Context
from aquant.portfolio.portfolio import Portfolio
from aquant.data.bar import Bar
from aquant.indicators.rsi import RSI

portfolio = Portfolio(initial_cash=100000)
context = Context(portfolio=portfolio)

prices = [10, 11, 12, 11, 13, 14]
dates = [
    datetime(2024, 1, 2),
    datetime(2024, 1, 3),
    datetime(2024, 1, 4),
    datetime(2024, 1, 5),
    datetime(2024, 1, 8),
    datetime(2024, 1, 9),
]

for dt, price in zip(dates, prices):
    context.update_bars(dt, [
        Bar(dt, "600000.SH", price, price, price, price, 100000, prev_close=price)
    ])

d = context.data.symbol("600000.SH")
rsi3 = RSI(d.close, period=3)

print("RSI[0]:", rsi3[0])
预期输出说明

RSI 应返回一个 0~100 区间内的浮点数。
只要：

不是 None

且在 [0, 100] 之间

就说明这版实现可用。

六、补 ATR
为什么 ATR 也值得先做

ATR 对于：

波动率度量

止损

仓位控制

趋势过滤

都很常用。

ATR 需要：

high

low

close/prev_close

所以它也正好验证我们当前的数据层是否足够支撑更复杂指标。

Step 12.3：编写 aquant/indicators/atr.py
from aquant.indicators.base import Indicator


class ATR(Indicator):
    """
    Average True Range，平均真实波幅。

    说明：
    - ATR 依赖 high / low / prev_close 三条 line
    - 不再直接继承 LineIndicator，因为它不是单输入 line
    """

    def __init__(self, high_line, low_line, prev_close_line, period: int):
        self.high_line = high_line
        self.low_line = low_line
        self.prev_close_line = prev_close_line
        self.period = period

    def _true_range_at_offset(self, offset: int):
        high = self.high_line[offset]
        low = self.low_line[offset]
        prev_close = self.prev_close_line[offset]

        if high is None or low is None or prev_close is None:
            return None

        tr = max(
            high - low,
            abs(high - prev_close),
            abs(low - prev_close),
        )
        return tr

    def __getitem__(self, idx: int):
        if idx > 0:
            raise IndexError("Positive index is not supported for ATR. Use 0 or negative indices.")

        trs = self.get(self.period + abs(idx))
        if len(trs) < self.period + abs(idx):
            return None

        end = len(trs) + idx if idx < 0 else len(trs)
        start = end - self.period
        if start < 0 or end <= 0:
            return None

        window = trs[start:end]
        if len(window) < self.period or any(v is None for v in window):
            return None

        return sum(window) / self.period

    def get(self, size: int) -> list:
        if size <= 0:
            return []

        values = []
        for offset in range(-(size - 1), 1):
            values.append(self._true_range_at_offset(offset))
        return values
Step 12.3：验证 ATR
from datetime import datetime
from aquant.core.context import Context
from aquant.portfolio.portfolio import Portfolio
from aquant.data.bar import Bar
from aquant.indicators.atr import ATR

portfolio = Portfolio(initial_cash=100000)
context = Context(portfolio=portfolio)

bars = [
    Bar(datetime(2024, 1, 2), "600000.SH", 10, 11, 9, 10, 100000, prev_close=9.5),
    Bar(datetime(2024, 1, 3), "600000.SH", 10, 12, 10, 11, 100000, prev_close=10),
    Bar(datetime(2024, 1, 4), "600000.SH", 11, 13, 11, 12, 100000, prev_close=11),
    Bar(datetime(2024, 1, 5), "600000.SH", 12, 14, 12, 13, 100000, prev_close=12),
]

for bar in bars:
    context.update_bars(bar.dt, [bar])

d = context.data.symbol("600000.SH")
atr3 = ATR(d.high, d.low, d.prev_close, period=3)

print("ATR[0]:", atr3[0])
预期输出说明

应返回一个正数浮点值。
只要：

不是 None

大于 0

就说明逻辑已接通。

七、Step 12.4：写一个使用 EMA 的策略示例

为了验证新指标链路，我们写一个 EMA 双均线策略。

新建文件：

aquant/examples/ema_cross.py

代码如下：

from aquant.strategy.base import Strategy
from aquant.indicators.ema import EMA


class EmaCrossStrategy(Strategy):
    """
    EMA 双均线策略。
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

        d = self.context.data.symbol(self.target_symbol)
        self.ema_short = EMA(d.close, period=self.short_window)
        self.ema_long = EMA(d.close, period=self.long_window)

    def on_bars(self, dt, bars, portfolio):
        short_value = self.ema_short[0]
        long_value = self.ema_long[0]

        if short_value is None or long_value is None:
            return

        pos = portfolio.get_position(self.target_symbol)

        if short_value > long_value and pos.qty == 0:
            self.buy(symbol=self.target_symbol, qty=100, dt=dt)

        elif short_value < long_value and pos.sellable_qty > 0:
            self.sell(symbol=self.target_symbol, qty=pos.sellable_qty, dt=dt)
八、Step 12.5：写 demo 运行 EMA 策略

新建文件：

run_ema_demo.py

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
from aquant.examples.ema_cross import EmaCrossStrategy
from aquant.rules.cn_stock import CNStockRule
from aquant.analyzers.returns import ReturnsAnalyzer
from aquant.analyzers.drawdown import DrawdownAnalyzer
from aquant.analyzers.trades import TradeStatsAnalyzer
from aquant.config.backtest import BacktestConfig
from aquant.config.broker import BrokerConfig


def main():
    backtest_cfg = BacktestConfig(
        name="ema_demo",
        initial_cash=100000,
        notes="EMA 示例"
    )

    broker_cfg = BrokerConfig(
        commission_rate=0.0003,
        tax_rate=0.001,
        lot_size=100
    )

    data = {
        datetime(2024, 1, 2): [Bar(datetime(2024, 1, 2), "600000.SH", 10.0, 10.2, 9.9, 10.0, 100000, prev_close=9.9)],
        datetime(2024, 1, 3): [Bar(datetime(2024, 1, 3), "600000.SH", 10.1, 10.3, 10.0, 10.1, 100000, prev_close=10.0)],
        datetime(2024, 1, 4): [Bar(datetime(2024, 1, 4), "600000.SH", 10.2, 10.4, 10.1, 10.2, 100000, prev_close=10.1)],
        datetime(2024, 1, 5): [Bar(datetime(2024, 1, 5), "600000.SH", 10.4, 10.6, 10.3, 10.5, 100000, prev_close=10.2)],
        datetime(2024, 1, 8): [Bar(datetime(2024, 1, 8), "600000.SH", 10.6, 10.8, 10.5, 10.7, 100000, prev_close=10.5)],
        datetime(2024, 1, 9): [Bar(datetime(2024, 1, 9), "600000.SH", 10.5, 10.6, 10.2, 10.3, 100000, prev_close=10.7)],
        datetime(2024, 1, 10): [Bar(datetime(2024, 1, 10), "600000.SH", 10.2, 10.3, 9.9, 10.0, 100000, prev_close=10.3)],
    }

    rule = CNStockRule()
    portfolio = Portfolio(initial_cash=backtest_cfg.initial_cash, market_rule=rule)
    context = Context(portfolio=portfolio)

    feed = DataFeed(data_by_dt=data)
    strategy = EmaCrossStrategy(
        context=context,
        target_symbol="600000.SH",
        short_window=3,
        long_window=5,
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

    print("========== EMA Demo ==========")
    print(result.summary())

    print("\n========== Analyzer 结果 ==========")
    for name, value in result.analysis.items():
        print(name, "=>", value)


if __name__ == "__main__":
    main()
Step 12.5：运行验证
python run_ema_demo.py
你应该关注什么

只要：

策略能正常运行

analyzer 有输出

有合理的交易发生或不发生

就说明：

DataLine

EMA

Strategy

BacktestEngine

这条链路已经是通的。

九、Step 12.6：补测试

新建文件：

tests/test_more_indicators.py

代码如下：

from datetime import datetime

from aquant.core.context import Context
from aquant.portfolio.portfolio import Portfolio
from aquant.data.bar import Bar
from aquant.indicators.ema import EMA
from aquant.indicators.rsi import RSI
from aquant.indicators.atr import ATR


def build_context_with_prices(prices):
    portfolio = Portfolio(initial_cash=100000)
    context = Context(portfolio=portfolio)

    base_dates = [
        datetime(2024, 1, 2),
        datetime(2024, 1, 3),
        datetime(2024, 1, 4),
        datetime(2024, 1, 5),
        datetime(2024, 1, 8),
        datetime(2024, 1, 9),
        datetime(2024, 1, 10),
    ]

    for dt, price in zip(base_dates, prices):
        context.update_bars(dt, [
            Bar(dt, "600000.SH", price, price, price, price, 100000, prev_close=price)
        ])
    return context


def test_ema_should_return_values():
    context = build_context_with_prices([10, 11, 12, 13, 14])
    d = context.data.symbol("600000.SH")
    ema3 = EMA(d.close, period=3)

    assert ema3[0] is not None
    assert ema3[-1] is not None
    assert ema3[0] > ema3[-1]


def test_rsi_should_be_between_0_and_100():
    context = build_context_with_prices([10, 11, 12, 11, 13, 14])
    d = context.data.symbol("600000.SH")
    rsi3 = RSI(d.close, period=3)

    value = rsi3[0]
    assert value is not None
    assert 0 <= value <= 100


def test_atr_should_return_positive_value():
    portfolio = Portfolio(initial_cash=100000)
    context = Context(portfolio=portfolio)

    bars = [
        Bar(datetime(2024, 1, 2), "600000.SH", 10, 11, 9, 10, 100000, prev_close=9.5),
        Bar(datetime(2024, 1, 3), "600000.SH", 10, 12, 10, 11, 100000, prev_close=10),
        Bar(datetime(2024, 1, 4), "600000.SH", 11, 13, 11, 12, 100000, prev_close=11),
        Bar(datetime(2024, 1, 5), "600000.SH", 12, 14, 12, 13, 100000, prev_close=12),
    ]

    for bar in bars:
        context.update_bars(bar.dt, [bar])

    d = context.data.symbol("600000.SH")
    atr3 = ATR(d.high, d.low, d.prev_close, period=3)

    value = atr3[0]
    assert value is not None
    assert value > 0
Step 12.6：运行测试
pytest -q
预期输出

新增这 3 个测试必须通过。
如果你前面都已经做完，总通过数会继续增加。

十、这一步完成后，AQuant 到了什么阶段

Step 12 完成后，AQuant 已经不只是“能写策略的回测器”了，而是具备了这条很关键的链路：

DataLine

Indicator

Strategy

Broker

Portfolio

Analyzer

这已经非常接近一个成熟量化框架的核心骨架。

十一、这一步和 backtrader 的关系

backtrader 的优势在于：

数据是 lines

指标也是 lines

策略初始化时构造指标

运行时直接索引当前值

官方文档一直强调 lines 是核心抽象。(backtrader.com
)

我们现在虽然还没实现完整的 line algebra，但已经逐步接近它的关键体验：

你现在已经可以写：
d = self.context.data.symbol("600000.SH")
self.sma_short = SMA(d.close, 3)
self.sma_long = SMA(d.close, 5)

if self.sma_short[0] > self.sma_long[0]:
    ...

这已经很像 backtrader 了。

十二、当前版本的局限

这一版仍然是“轻量指标系统”，没有做满：

指标没有做结果缓存

没有指标之间的算术组合

没有 minperiod 自动传播

没有指标交叉辅助函数（如 crossover）

还没有更接近 self.data.close[0] 的最简写法

这些后面都可以继续补。

十三、你现在应该检查什么

请你确认：

aquant/indicators/ema.py 是否已创建

aquant/indicators/rsi.py 是否已创建

aquant/indicators/atr.py 是否已创建

run_indicator_demo.py 是否能跑

run_ema_demo.py 是否能跑

tests/test_more_indicators.py 是否通过

只要这些都 OK，Step 12 就完成了。

十四、下一步最自然的方向

接下来最值得做的是 AQuant Step 13：指标辅助函数与更像 backtrader 的策略写法。

也就是继续补这些很实用的东西：

CrossOver

Highest

Lowest

StdDev

returns line 风格工具

更顺手的信号判断辅助

这一步会让策略代码更短、更像成熟框架。

下一条我可以继续直接带你做 Step 13。