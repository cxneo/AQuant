这一步我们把“DataLine 能取值”升级成“可以在它上面构建指标”。先不做 backtrader 那种完整 lines/indicator 图谱，而是先做一层稳定、够用、可维护的指标基类和最常用的 SMA。

已思考 4s

好，继续 AQuant Step 11：指标系统（Indicator Layer）。

这一步的目标是让 AQuant 从：

能取数据

能写策略

升级到：

能在数据之上定义指标

策略能直接使用指标结果

也就是开始往 backtrader 那种体验靠近。

一、这一步要解决什么问题

到现在为止，你在策略里算均线还是这样：

closes = d.close.get(self.long_window)
short_ma = sum(closes[-self.short_window:]) / self.short_window
long_ma = sum(closes[-self.long_window:]) / self.long_window

这当然能跑，但有几个问题：

1. 指标逻辑散落在策略里

以后每个策略都在重复写：

SMA

EMA

ATR

RSI

会很乱。

2. 不利于复用

你写好的均线逻辑，别的策略还得复制。

3. 不利于后面逼近 backtrader 的体验

backtrader 的一个核心优势就是：

数据是 lines

指标也是 lines

策略只关心指标值

所以这一步的目标就是：

给 AQuant 加一层独立的指标系统。

二、这一步做什么，不做什么

这一轮我们先做一个轻量、稳妥、够用的指标系统。

这一步做：

Indicator 基类

LineIndicator 基类

SMA 指标

支持：

indicator[0]

indicator[-1]

indicator.get(n)

这一步先不做：

EMA

ATR

RSI

运算符重载

指标自动缓存图谱

minperiod 自动传播

完整 backtrader line algebra

先把最小骨架立起来。

三、这一阶段的目录结构

新增一个 indicators/ 目录：

AQuant/
├── aquant/
│   ├── indicators/
│   │   ├── __init__.py
│   │   ├── base.py
│   │   └── sma.py
Step 11.0：创建目录和文件
mkdir -p AQuant/aquant/indicators
touch AQuant/aquant/indicators/__init__.py
touch AQuant/aquant/indicators/base.py
touch AQuant/aquant/indicators/sma.py
四、先设计指标系统的边界

这里非常关键，别一上来过度模仿 backtrader。

我建议你先定这几个边界：

1. 指标依赖数据源，但不负责推进数据

数据推进仍然由 Engine / Context 负责。

2. 指标是“只读计算对象”

它不改账户，不下单。

3. 指标优先依赖 DataLine

这点非常重要，因为我们刚做完 Step 9/10。

也就是说，AQuant 的第一版指标系统要建立在：

d.close

这种 DataLine 之上。

4. 指标本身也尽量表现得像 line

例如：

self.sma_short[0]
self.sma_short[-1]
self.sma_short.get(5)

这会明显更像 backtrader 风格。

五、Step 11.1：写指标基类

文件路径：

aquant/indicators/base.py

代码如下：

class Indicator:
    """
    指标基类。

    设计目标：
    - 统一指标接口
    - 后续所有指标都继承它
    - 当前指标默认是“按需计算”，不做复杂缓存图谱
    """

    def __getitem__(self, idx: int):
        raise NotImplementedError

    def get(self, size: int) -> list:
        raise NotImplementedError


class LineIndicator(Indicator):
    """
    面向“时间序列线”的指标基类。

    说明：
    - 它依赖一个输入 line，例如 d.close
    - 它支持 [0] / [-1] / get(n) 访问
    - 它定义了计算窗口值的通用逻辑
    """

    def __init__(self, line, period: int):
        self.line = line
        self.period = period

    def _calculate_at_offset(self, offset: int):
        """
        计算某个相对位置的指标值。

        约定：
        - offset = 0 表示当前
        - offset = -1 表示前一根
        - offset = -2 表示前两根

        子类必须实现。
        """
        raise NotImplementedError

    def __getitem__(self, idx: int):
        """
        支持 indicator[0], indicator[-1], indicator[-2]
        """
        if idx > 0:
            raise IndexError("Positive index is not supported for Indicator. Use 0 or negative indices.")
        return self._calculate_at_offset(idx)

    def get(self, size: int) -> list:
        """
        获取最近 size 个指标值，按时间从旧到新返回。
        """
        if size <= 0:
            return []

        values = []
        # 例如 size=3 => offsets [-2, -1, 0]
        for offset in range(-(size - 1), 1):
            values.append(self._calculate_at_offset(offset))
        return values
这里为什么叫 LineIndicator

因为它明确表达：

这一类指标是建立在 line 上的

这和我们当前的 DataLine 设计是对齐的。

也就是说，现在 AQuant 的关系开始变成：

DataLine

Indicator(LineIndicator)

Strategy 使用二者

这已经开始有 backtrader 味道了。

Step 11.1：验证基类能导入
from aquant.indicators.base import Indicator, LineIndicator

print(Indicator)
print(LineIndicator)
预期输出

能正常打印类对象即可，没有异常。

六、Step 11.2：实现 SMA

文件路径：

aquant/indicators/sma.py

代码如下：

from aquant.indicators.base import LineIndicator


class SMA(LineIndicator):
    """
    Simple Moving Average，简单移动平均。

    依赖一个输入 line，例如：
        SMA(d.close, period=5)

    行为：
    - 如果历史不足 period，则返回 None
    - 否则返回对应窗口的均值
    """

    def _calculate_at_offset(self, offset: int):
        """
        计算某个 offset 下的 SMA 值。

        例如：
        - offset=0  -> 当前 SMA
        - offset=-1 -> 前一根的 SMA
        """
        series = self.line.get(self.period + abs(offset))

        # 如果历史不足，则直接返回 None
        if len(series) < self.period + abs(offset):
            return None

        # 对 offset 做切片：
        # offset=0 时取最后 period 个
        # offset=-1 时取倒数第2根结尾的 period 个
        end = len(series) + offset if offset < 0 else len(series)
        start = end - self.period

        if start < 0 or end <= 0:
            return None

        window = series[start:end]

        if len(window) < self.period:
            return None

        return sum(window) / self.period
这段实现你要注意什么

这版 SMA 的思路是：

从输入 line 拿足够长的数据

根据 offset 切出对应窗口

算均值

例如：

如果 close 序列是：

[10, 11, 12, 13, 14]

period = 3

那么：

sma[0] = (12 + 13 + 14) / 3 = 13

sma[-1] = (11 + 12 + 13) / 3 = 12

这就是我们想要的效果。

Step 11.2：手动验证 SMA

运行下面这段代码：

from datetime import datetime
from aquant.core.context import Context
from aquant.portfolio.portfolio import Portfolio
from aquant.data.bar import Bar
from aquant.indicators.sma import SMA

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
sma3 = SMA(d.close, period=3)

print("SMA[0]:", sma3[0])
print("SMA[-1]:", sma3[-1])
print("SMA.get(3):", sma3.get(3))
预期输出
SMA[0]: 13.0
SMA[-1]: 12.0
SMA.get(3): [11.0, 12.0, 13.0]

解释：

11.0 = (10 + 11 + 12) / 3

12.0 = (11 + 12 + 13) / 3

13.0 = (12 + 13 + 14) / 3

七、Step 11.3：把 SMA 接进策略

现在我们把 SmaCrossStrategy 改成真正使用指标对象，而不是自己手算。

文件路径：

aquant/examples/sma_cross.py

替换成下面版本：

from aquant.strategy.base import Strategy
from aquant.indicators.sma import SMA


class SmaCrossStrategy(Strategy):
    """
    最简单的均线策略：

    - 短均线上穿长均线：买入
    - 短均线下穿长均线：卖出

    当前版本使用：
    - DataLine 访问数据
    - SMA 指标对象计算均线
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
        self.sma_short = SMA(d.close, period=self.short_window)
        self.sma_long = SMA(d.close, period=self.long_window)

    def on_bars(self, dt, bars, portfolio):
        short_value = self.sma_short[0]
        long_value = self.sma_long[0]

        # 历史不足时不交易
        if short_value is None or long_value is None:
            return

        pos = portfolio.get_position(self.target_symbol)

        if short_value > long_value and pos.qty == 0:
            self.buy(symbol=self.target_symbol, qty=100, dt=dt)

        elif short_value < long_value and pos.sellable_qty > 0:
            self.sell(symbol=self.target_symbol, qty=pos.sellable_qty, dt=dt)
为什么这里在 __init__ 里创建指标对象

这是故意向 backtrader 的风格靠近。

backtrader 常见的写法就是：

在策略初始化时构造指标

在 next() / 运行阶段直接用指标值

所以这里我们也这么做：

self.sma_short = SMA(d.close, period=self.short_window)
self.sma_long = SMA(d.close, period=self.long_window)

这样策略逻辑就干净很多。

八、Step 11.4：更新 run_sma_demo.py

现在 run_sma_demo.py 已经自动会走指标系统了，因为 SmaCrossStrategy 已经改了。
这里你只需要重新运行它。

python run_sma_demo.py
你应该关注什么

重点不是收益一定多少，而是：

策略能正常跑

没有因为指标接入而报错

输出仍然合理

fill_count、returns、drawdown 都正常

如果能正常跑通，说明：

DataLine -> SMA -> Strategy
这条链路已经打通了。

九、Step 11.5：写一个专门演示指标的 demo

新建文件：

run_indicator_demo.py

代码如下：

from datetime import datetime

from aquant.core.context import Context
from aquant.portfolio.portfolio import Portfolio
from aquant.data.bar import Bar
from aquant.indicators.sma import SMA


def main():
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
    sma3 = SMA(d.close, period=3)

    print("close.get(5):", d.close.get(5))
    print("sma3[0]:", sma3[0])
    print("sma3[-1]:", sma3[-1])
    print("sma3.get(3):", sma3.get(3))


if __name__ == "__main__":
    main()
Step 11.5：运行验证
python run_indicator_demo.py
预期输出
close.get(5): [10, 11, 12, 13, 14]
sma3[0]: 13.0
sma3[-1]: 12.0
sma3.get(3): [11.0, 12.0, 13.0]
十、Step 11.6：补测试

新建文件：

tests/test_indicators.py

代码如下：

from datetime import datetime

from aquant.core.context import Context
from aquant.portfolio.portfolio import Portfolio
from aquant.data.bar import Bar
from aquant.indicators.sma import SMA


def test_sma_should_return_none_when_not_enough_history():
    portfolio = Portfolio(initial_cash=100000)
    context = Context(portfolio=portfolio)

    context.update_bars(datetime(2024, 1, 2), [
        Bar(datetime(2024, 1, 2), "600000.SH", 10, 10, 10, 10, 100000, prev_close=10)
    ])
    context.update_bars(datetime(2024, 1, 3), [
        Bar(datetime(2024, 1, 3), "600000.SH", 11, 11, 11, 11, 100000, prev_close=11)
    ])

    d = context.data.symbol("600000.SH")
    sma3 = SMA(d.close, period=3)

    assert sma3[0] is None


def test_sma_current_and_previous_values():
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
    sma3 = SMA(d.close, period=3)

    assert sma3[0] == 13.0
    assert sma3[-1] == 12.0
    assert sma3.get(3) == [11.0, 12.0, 13.0]
Step 11.6：运行测试
pytest -q
预期输出

你应该看到所有测试继续通过。新增这 2 个测试必须通过。

十一、这一步的意义到底是什么

Step 11 的价值非常大，因为它让 AQuant 的数据访问层进一步向“可组合计算”迈进了。

现在关系变成：

DataLine

Indicator(LineIndicator)

Strategy 使用 Indicator

这已经是典型的量化框架结构。

现在策略的代码层次更干净了

之前是：

closes = d.close.get(self.long_window)
short_ma = ...
long_ma = ...

现在是：

short_value = self.sma_short[0]
long_value = self.sma_long[0]

这明显更像一个框架，而不是脚本。

这也是后面继续逼近 backtrader 的关键台阶

backtrader 的强项不只是数据访问，而是：

data feeds

indicators

strategies

都统一围绕 lines 运作。官方文档明确把 Lines 作为核心概念；strategy 初始化时构造指标、运行期通过索引访问，也是它的常见使用模式。(backtrader.com
)

我们现在虽然还没做完整 line algebra，但已经开始站到这条路线上了。

十二、当前版本的局限

这一步依然是第一版，刻意没做满：

只有 SMA

没有 EMA / ATR / RSI

没有指标之间的组合运算

没有自动缓存

没有最小周期传播

没有完整的 self.data.close 风格

没有 line 运算符重载

这些都可以后面一步步做。

十三、你现在应该检查什么

请你确认：

aquant/indicators/ 目录是否已创建

SMA 是否能正常导入

run_indicator_demo.py 是否输出正确

SmaCrossStrategy 是否已经接入 SMA

run_sma_demo.py 是否仍能跑通

tests/test_indicators.py 是否通过

只要这些都 OK，Step 11 就完成了。

十四、下一步最自然的方向

接下来最值得做的是 AQuant Step 12：指标扩展与更像 backtrader 的 line 体验。

也就是继续补：

EMA

RSI

ATR

指标组合

更接近 self.data.close[0] 的策略快捷写法

这一步会让 AQuant 从“有指标系统”继续升级成“指标体验更像成熟框架”。

下一条我可以继续直接带你做 Step 12。