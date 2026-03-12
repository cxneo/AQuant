现在进入 AQuant Step 4：升级数据模型，并引入 Context。

这一阶段非常关键，因为它解决两个核心问题：

规则精度问题
之前涨跌停接口只是“结构先行”的简化版，因为 Bar 里没有 prev_close。
这一轮我们把它补上。

策略可写性问题
现在策略只能看到“当前这一批 bars”，还不能优雅地拿历史数据。
这一轮我们引入 Context，让策略开始具备“历史窗口访问能力”。

这一轮完成后，AQuant 会从：

一个能跑的交易框架骨架

升级到：

一个可以开始写像样策略的研究执行框架

一、这一步要做什么

这一阶段我们做 5 件事：

升级 Bar，增加 prev_close

升级 CNStockRule，让涨跌停真正基于 prev_close

新增 Context

让 Engine 在每轮推进时更新 Context

写一个真正使用历史窗口的均线策略

完成后你就能开始写类似：

MA 金叉死叉

动量

N 日突破

简单调仓

这类策略了。

二、为什么 Context 现在必须引入

如果不引入 Context，策略每次都只能拿到：

on_bars(dt, bars, portfolio)

这在最小闭环时够用，但很快会遇到问题：

我要看最近 5 根 K 线，怎么办？

我要看最近 20 天收盘价均值，怎么办？

我要看历史最高价，怎么办？

我要在策略里访问账户和历史行情的统一入口，怎么办？

如果你把这些逻辑都塞进 Strategy 子类里，会越来越乱。

所以从长期维护角度，策略层应该有一个统一“运行环境对象”：

Context

它负责给策略提供：

当前时间

历史行情

账户引用

以后还能加 universe、factor、calendar、config

三、这一阶段的目录变化

我们会在 aquant/core/ 下新增一个文件：

aquant/
├── core/
│   └── context.py
Step 4.0：创建文件
touch AQuant/aquant/core/context.py
四、先升级 Bar

现在的 Bar 还没有 prev_close，这会导致后面很多事情都不够准确：

涨跌停计算

涨跌幅计算

gap 计算

一些技术指标和风控判断

所以这一轮先把它补进去。

Step 4.1：修改 aquant/data/bar.py

把文件替换成下面这个版本：

from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass
class Bar:
    """
    表示一根K线数据。

    这是量化回测中的基础数据对象。

    字段说明：
    - dt: bar 对应的时间
    - symbol: 标的代码，例如 600000.SH
    - open/high/low/close: OHLC 价格
    - volume: 成交量
    - amount: 成交额（可选）
    - prev_close: 昨收价（非常重要，用于涨跌停、涨跌幅等计算）
    - paused: 是否停牌
    """
    dt: datetime
    symbol: str
    open: float
    high: float
    low: float
    close: float
    volume: float
    amount: Optional[float] = None
    prev_close: Optional[float] = None
    paused: bool = False
为什么 prev_close 非常重要

因为国内市场很多规则都不是基于当前 close，而是基于“昨收”：

涨跌停价

涨跌幅

昨收相关风控

缺口分析

如果数据模型里没有这个字段，后面很多功能都只能“近似”。

所以这一步不是小修小补，而是数据模型升级。

Step 4.1：验证 Bar
from datetime import datetime
from aquant.data.bar import Bar

bar = Bar(
    dt=datetime(2024, 1, 2),
    symbol="600000.SH",
    open=10.0,
    high=10.5,
    low=9.8,
    close=10.2,
    volume=100000,
    prev_close=10.0
)

print(bar)
print("昨收:", bar.prev_close)
预期输出
Bar(dt=datetime.datetime(2024, 1, 2, 0, 0), symbol='600000.SH', open=10.0, high=10.5, low=9.8, close=10.2, volume=100000, amount=None, prev_close=10.0, paused=False)
昨收: 10.0
五、升级 CNStockRule.get_price_limits()

现在我们终于可以把涨跌停从“用当前 close 近似”改成更正确的方式：

跌停价 = prev_close * 0.9

涨停价 = prev_close * 1.1

当前阶段先继续维持主板 10% 简化逻辑。
板块/ST 差异，后面再做。

Step 4.2：修改 aquant/rules/cn_stock.py

只替换 get_price_limits() 这个方法，完整版本如下：

from aquant.rules.base import MarketRule
from aquant.broker.order import Order
from aquant.portfolio.portfolio import Portfolio
from aquant.portfolio.position import Position
from aquant.data.bar import Bar


class CNStockRule(MarketRule):
    """
    A股现货规则（当前版本）。

    当前实现：
    1. 数量必须大于0
    2. 买入数量必须是100股整数倍
    3. 卖出不能超过可卖数量
    4. 买入后当天不可卖（T+1）
    5. 日终后将 today_buy_qty 转为 sellable_qty
    6. 涨跌停边界基于 prev_close 计算（当前简化为 10%）
    """

    def validate_order(self, order: Order, portfolio: Portfolio) -> tuple[bool, str]:
        if order.qty <= 0:
            return False, "委托数量必须大于0"

        if order.side == "BUY":
            if order.qty % 100 != 0:
                return False, "A股买入数量必须是100股整数倍"

        if order.side == "SELL":
            pos = portfolio.get_position(order.symbol)
            if order.qty > pos.sellable_qty:
                return False, "卖出数量超过当前可卖数量"

        if order.order_type == "LIMIT":
            if order.limit_price is None:
                return False, "限价单必须提供 limit_price"
            if order.limit_price <= 0:
                return False, "限价单价格必须大于0"

        return True, ""

    def on_buy_fill(self, position: Position, fill_qty: int) -> None:
        position.today_buy_qty += fill_qty

    def on_end_of_day(self, portfolio: Portfolio) -> None:
        for pos in portfolio.positions.values():
            if pos.today_buy_qty > 0:
                pos.sellable_qty += pos.today_buy_qty
                pos.today_buy_qty = 0

    def get_price_limits(self, bar: Bar) -> tuple[float | None, float | None]:
        """
        基于昨收价计算涨跌停边界。

        当前简化为：
        - 跌停 = prev_close * 0.9
        - 涨停 = prev_close * 1.1

        如果 prev_close 缺失，则返回 (None, None)，表示暂不做涨跌停限制。
        """
        if bar.prev_close is None or bar.prev_close <= 0:
            return None, None

        down_limit = round(bar.prev_close * 0.9, 2)
        up_limit = round(bar.prev_close * 1.1, 2)
        return down_limit, up_limit
为什么这里选择“缺失 prev_close 时返回 None”

因为这是一个更稳妥的设计：

如果数据没给全，不要强行算错

直接告诉 Matcher：当前这根 bar 暂时没有价格边界限制

这样能避免“数据缺失导致错误交易限制”。

Step 4.2：验证涨跌停接口
from datetime import datetime
from aquant.rules.cn_stock import CNStockRule
from aquant.data.bar import Bar

rule = CNStockRule()

bar = Bar(
    dt=datetime(2024, 1, 2),
    symbol="600000.SH",
    open=10.0,
    high=10.5,
    low=9.8,
    close=10.2,
    volume=100000,
    prev_close=10.0
)

print(rule.get_price_limits(bar))
预期输出
(9.0, 11.0)
六、写 Context

文件路径：

aquant/core/context.py

代码如下：

from collections import defaultdict
from aquant.data.bar import Bar
from aquant.portfolio.portfolio import Portfolio


class Context:
    """
    策略运行上下文。

    作用：
    - 给策略提供统一访问入口
    - 维护历史 bar 缓存
    - 记录当前时间
    - 提供账户引用

    未来可以继续扩展：
    - universe
    - factor 数据
    - 参数配置
    - 交易日历
    - 日志器
    """

    def __init__(self, portfolio: Portfolio):
        self.portfolio = portfolio
        self.current_dt = None

        # 使用 defaultdict(list) 存储每个 symbol 的历史 bars
        self.bar_history: dict[str, list[Bar]] = defaultdict(list)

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

        如果历史不足 n 根，则返回当前已有的全部。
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
为什么 Context 的第一版这么简单

因为第一阶段你最急需的是：

当前时间

历史窗口

账户引用

只要这三个先有了，后面就能写很多策略。

不要一上来把 Context 做成“大杂烩”。

长期维护最好的方式是：

先只给它最核心的职责，然后再渐进扩展

Step 4.3：验证 Context
from datetime import datetime
from aquant.core.context import Context
from aquant.portfolio.portfolio import Portfolio
from aquant.data.bar import Bar

portfolio = Portfolio(initial_cash=100000)
context = Context(portfolio=portfolio)

bars = [
    Bar(datetime(2024, 1, 2), "600000.SH", 10, 10.5, 9.8, 10.2, 100000, prev_close=10.0),
    Bar(datetime(2024, 1, 3), "600000.SH", 10.3, 10.8, 10.1, 10.7, 120000, prev_close=10.2),
]

context.update_bars(datetime(2024, 1, 2), [bars[0]])
context.update_bars(datetime(2024, 1, 3), [bars[1]])

print("当前时间:", context.current_dt)
print("最近1根:", context.history("600000.SH", 1))
print("最近2根:", context.history("600000.SH", 2))
print("最新bar:", context.latest_bar("600000.SH"))
预期输出

你会看到：

当前时间是 2024-01-03

history(..., 1) 只返回最后一根

history(..., 2) 返回两根

latest_bar 返回 1 月 3 日那根

七、升级 Strategy 基类，让它接收 Context

现在策略想访问历史数据，就需要一个 context 属性。

有两种做法：

在 on_bars() 里把 context 传进去

在 Strategy 初始化时把 context 注入进去

为了长期维护，我推荐第二种：

Strategy 构造时注入 Context

这样策略对象内部可以随时访问 self.context。

Step 4.4：修改 aquant/strategy/base.py

替换成下面版本：

from aquant.broker.order import Order
from aquant.core.context import Context


class Strategy:
    """
    策略基类。

    所有策略都应继承它，并重写：
    - on_start()
    - on_bars()
    - on_finish()

    设计原则：
    - 策略只负责生成订单
    - 策略不直接修改账户
    - 策略通过 context 获取历史数据和运行环境
    """

    def __init__(self, context: Context):
        self.context = context
        self._pending_orders: list[Order] = []

    def on_start(self):
        pass

    def on_bars(self, dt, bars, portfolio):
        pass

    def on_finish(self):
        pass

    def buy(self, symbol: str, qty: int, dt, limit_price=None):
        order = Order(
            symbol=symbol,
            side="BUY",
            qty=qty,
            order_type="LIMIT" if limit_price is not None else "MARKET",
            dt=dt,
            limit_price=limit_price
        )
        self._pending_orders.append(order)

    def sell(self, symbol: str, qty: int, dt, limit_price=None):
        order = Order(
            symbol=symbol,
            side="SELL",
            qty=qty,
            order_type="LIMIT" if limit_price is not None else "MARKET",
            dt=dt,
            limit_price=limit_price
        )
        self._pending_orders.append(order)

    def drain_orders(self):
        orders = self._pending_orders[:]
        self._pending_orders.clear()
        return orders
为什么要在基类里直接保存 self.context

因为未来所有策略都要访问：

self.context.history(...)

self.context.portfolio

self.context.current_dt

这比每次传一堆参数更干净。

八、升级示例策略

既然基类构造函数改了，示例策略也要一起改。

Step 4.5：修改 aquant/examples/buy_and_hold.py
from aquant.strategy.base import Strategy


class BuyAndHoldStrategy(Strategy):
    """
    最简单的买入持有策略：
    第一次看到目标标的时买入，后续不再重复买。
    """

    def __init__(self, context, target_symbol: str, qty: int):
        super().__init__(context=context)
        self.target_symbol = target_symbol
        self.qty = qty
        self.has_bought = False

    def on_bars(self, dt, bars, portfolio):
        if self.has_bought:
            return

        for bar in bars:
            if bar.symbol == self.target_symbol:
                self.buy(symbol=bar.symbol, qty=self.qty, dt=dt)
                self.has_bought = True
                break
Step 4.6：修改 aquant/examples/t1_strategy.py
from aquant.strategy.base import Strategy


class BuyThenSellNextDayStrategy(Strategy):
    """
    验证 T+1 的策略：
    - 第一天买入 100 股
    - 第二天卖出 100 股
    """

    def __init__(self, context, target_symbol: str):
        super().__init__(context=context)
        self.target_symbol = target_symbol
        self.step = 0

    def on_bars(self, dt, bars, portfolio):
        for bar in bars:
            if bar.symbol != self.target_symbol:
                continue

            if self.step == 0:
                self.buy(symbol=bar.symbol, qty=100, dt=dt)
                self.step = 1
                return

            if self.step == 1:
                self.sell(symbol=bar.symbol, qty=100, dt=dt)
                self.step = 2
                return
九、升级 Engine，让它驱动 Context

现在 Engine 每轮推进时，除了：

更新 Portfolio 最新价格

调用 Strategy

还应该做一件事：

更新 Context 的历史缓存

Step 4.7：修改 aquant/core/engine.py

替换成下面版本：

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
    """

    def __init__(
        self,
        feed: DataFeed,
        strategy: Strategy,
        broker: Broker,
        portfolio: Portfolio
    ):
        self.feed = feed
        self.strategy = strategy
        self.broker = broker
        self.portfolio = portfolio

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
        return self.portfolio
为什么由 Engine 更新 Context，而不是 Strategy 自己更新

因为历史推进是系统级职责，不应该让每个策略自己维护。

如果让每个策略自己 append bar：

容易漏

容易写错

代码重复

不利于统一维护

所以 Context 的更新必须由 Engine 统一负责。

十、写一个真正利用历史窗口的策略：均线策略

现在我们可以写一个真正“开始有策略味道”的例子了。

Step 4.8：新建 aquant/examples/sma_cross.py
from aquant.strategy.base import Strategy


class SmaCrossStrategy(Strategy):
    """
    最简单的均线策略：

    - 短均线上穿长均线：买入
    - 短均线下穿长均线：卖出

    这里为了保持逻辑简单：
    - 只处理单标的
    - 有仓位时不重复买
    - 无仓位时不卖
    """

    def __init__(self, context, target_symbol: str, short_window: int = 3, long_window: int = 5):
        super().__init__(context=context)
        self.target_symbol = target_symbol
        self.short_window = short_window
        self.long_window = long_window

    def on_bars(self, dt, bars, portfolio):
        history = self.context.history(self.target_symbol, self.long_window)

        # 历史数据不足时，直接返回
        if len(history) < self.long_window:
            return

        closes = [bar.close for bar in history]

        short_ma = sum(closes[-self.short_window:]) / self.short_window
        long_ma = sum(closes[-self.long_window:]) / self.long_window

        pos = portfolio.get_position(self.target_symbol)

        # 金叉逻辑（简化版：短均线 > 长均线且当前无仓）
        if short_ma > long_ma and pos.qty == 0:
            self.buy(symbol=self.target_symbol, qty=100, dt=dt)

        # 死叉逻辑（简化版：短均线 < 长均线且当前有可卖仓）
        elif short_ma < long_ma and pos.sellable_qty > 0:
            self.sell(symbol=self.target_symbol, qty=pos.sellable_qty, dt=dt)
为什么先写“简化均线策略”

因为我们当前的目标不是“做最强策略”，而是验证：

Context 的历史窗口能不能用

Strategy 能不能方便地访问历史数据

T+1 下卖出逻辑能不能跑通

Framework 的分层是否开始真正服务策略开发

这一步更像是“系统验收用策略”。

十一、写一个新的运行脚本来跑均线策略
Step 4.9：新建 run_sma_demo.py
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
from aquant.examples.sma_cross import SmaCrossStrategy
from aquant.rules.cn_stock import CNStockRule


def main():
    data = {
        datetime(2024, 1, 2): [
            Bar(datetime(2024, 1, 2), "600000.SH", 10.0, 10.2, 9.9, 10.0, 100000, prev_close=9.9)
        ],
        datetime(2024, 1, 3): [
            Bar(datetime(2024, 1, 3), "600000.SH", 10.1, 10.3, 10.0, 10.1, 100000, prev_close=10.0)
        ],
        datetime(2024, 1, 4): [
            Bar(datetime(2024, 1, 4), "600000.SH", 10.2, 10.4, 10.1, 10.2, 100000, prev_close=10.1)
        ],
        datetime(2024, 1, 5): [
            Bar(datetime(2024, 1, 5), "600000.SH", 10.4, 10.6, 10.3, 10.5, 100000, prev_close=10.2)
        ],
        datetime(2024, 1, 8): [
            Bar(datetime(2024, 1, 8), "600000.SH", 10.6, 10.8, 10.5, 10.7, 100000, prev_close=10.5)
        ],
        datetime(2024, 1, 9): [
            Bar(datetime(2024, 1, 9), "600000.SH", 10.5, 10.6, 10.2, 10.3, 100000, prev_close=10.7)
        ],
        datetime(2024, 1, 10): [
            Bar(datetime(2024, 1, 10), "600000.SH", 10.2, 10.3, 9.9, 10.0, 100000, prev_close=10.3)
        ],
    }

    rule = CNStockRule()

    portfolio = Portfolio(initial_cash=100000, market_rule=rule)
    context = Context(portfolio=portfolio)

    feed = DataFeed(data)
    strategy = SmaCrossStrategy(
        context=context,
        target_symbol="600000.SH",
        short_window=3,
        long_window=5
    )

    matcher = SimpleMatcher(market_rule=rule)
    validator = OrderValidator(market_rule=rule)

    broker = Broker(
        commission_model=CommissionModel(),
        matcher=matcher,
        validator=validator
    )

    engine = BacktestEngine(
        feed=feed,
        strategy=strategy,
        broker=broker,
        portfolio=portfolio
    )

    result = engine.run()

    print("========== SMA 回测结果 ==========")
    print("最终现金:", result.cash)
    print("最终总市值:", result.total_market_value())
    print("最终总权益:", result.total_equity())
    print("持仓详情:", result.positions)
    print("净值快照:")
    for row in result.history_nav:
        print(row)


if __name__ == "__main__":
    main()
十二、别忘了更新旧 demo

因为 Strategy 现在要求传入 context，你之前两个 demo 也要改。

Step 4.10：修改 run_demo.py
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


def main():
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
        datetime(2024, 1, 4): [
            Bar(
                dt=datetime(2024, 1, 4),
                symbol="600000.SH",
                open=10.6,
                high=11.0,
                low=10.5,
                close=10.9,
                volume=90000,
                prev_close=10.7
            )
        ],
    }

    rule = CNStockRule()

    portfolio = Portfolio(initial_cash=100000, market_rule=rule)
    context = Context(portfolio=portfolio)

    feed = DataFeed(data)
    strategy = BuyAndHoldStrategy(context=context, target_symbol="600000.SH", qty=100)

    matcher = SimpleMatcher(market_rule=rule)
    validator = OrderValidator(market_rule=rule)

    broker = Broker(
        commission_model=CommissionModel(),
        matcher=matcher,
        validator=validator
    )

    engine = BacktestEngine(
        feed=feed,
        strategy=strategy,
        broker=broker,
        portfolio=portfolio
    )

    result = engine.run()

    print("========== 回测结果 ==========")
    print("最终现金:", result.cash)
    print("最终总市值:", result.total_market_value())
    print("最终总权益:", result.total_equity())
    print("持仓详情:", result.positions)
    print("净值快照:")
    for row in result.history_nav:
        print(row)


if __name__ == "__main__":
    main()
Step 4.11：修改 run_t1_demo.py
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
from aquant.examples.t1_strategy import BuyThenSellNextDayStrategy
from aquant.rules.cn_stock import CNStockRule


def main():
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
        datetime(2024, 1, 4): [
            Bar(
                dt=datetime(2024, 1, 4),
                symbol="600000.SH",
                open=10.6,
                high=10.9,
                low=10.4,
                close=10.5,
                volume=110000,
                prev_close=10.7
            )
        ],
    }

    rule = CNStockRule()

    portfolio = Portfolio(initial_cash=100000, market_rule=rule)
    context = Context(portfolio=portfolio)

    feed = DataFeed(data)
    strategy = BuyThenSellNextDayStrategy(context=context, target_symbol="600000.SH")

    matcher = SimpleMatcher(market_rule=rule)
    validator = OrderValidator(market_rule=rule)

    broker = Broker(
        commission_model=CommissionModel(),
        matcher=matcher,
        validator=validator
    )

    engine = BacktestEngine(
        feed=feed,
        strategy=strategy,
        broker=broker,
        portfolio=portfolio
    )

    result = engine.run()

    print("========== T+1 回测结果 ==========")
    print("最终现金:", result.cash)
    print("最终总市值:", result.total_market_value())
    print("最终总权益:", result.total_equity())
    print("持仓详情:", result.positions)
    print("净值快照:")
    for row in result.history_nav:
        print(row)


if __name__ == "__main__":
    main()
十三、补测试：Context 和涨跌停边界
Step 4.12：新建 tests/test_context_and_bar.py
from datetime import datetime

from aquant.core.context import Context
from aquant.portfolio.portfolio import Portfolio
from aquant.data.bar import Bar
from aquant.rules.cn_stock import CNStockRule


def test_context_should_store_bar_history():
    portfolio = Portfolio(initial_cash=100000)
    context = Context(portfolio=portfolio)

    bar1 = Bar(datetime(2024, 1, 2), "600000.SH", 10.0, 10.2, 9.9, 10.0, 100000, prev_close=9.9)
    bar2 = Bar(datetime(2024, 1, 3), "600000.SH", 10.1, 10.3, 10.0, 10.2, 100000, prev_close=10.0)

    context.update_bars(datetime(2024, 1, 2), [bar1])
    context.update_bars(datetime(2024, 1, 3), [bar2])

    history = context.history("600000.SH", 2)

    assert len(history) == 2
    assert history[0].close == 10.0
    assert history[1].close == 10.2
    assert context.latest_bar("600000.SH").close == 10.2


def test_cn_stock_rule_should_use_prev_close_for_price_limits():
    rule = CNStockRule()

    bar = Bar(
        dt=datetime(2024, 1, 2),
        symbol="600000.SH",
        open=10.0,
        high=10.5,
        low=9.8,
        close=10.2,
        volume=100000,
        prev_close=10.0
    )

    down_limit, up_limit = rule.get_price_limits(bar)

    assert down_limit == 9.0
    assert up_limit == 11.0
Step 4.12：运行测试
pytest -q
预期输出

你应该看到所有测试继续通过，例如：

10 passed

数量根据你已有测试而定，但新增测试必须通过。

十四、运行 demo 验证

依次运行：

python run_demo.py
python run_t1_demo.py
python run_sma_demo.py
你应该关注的结果
run_demo.py

仍然能正常买入持有

说明 Context 引入没有破坏原有流程

run_t1_demo.py

仍然能正常验证 T+1

说明 Context 引入没有破坏账户与规则系统

run_sma_demo.py

策略会在历史数据足够后开始产生信号

至少能看到一段正常的净值变化

可能最终持仓为 0 或 100，取决于最后几根数据关系

十五、这一步最关键的架构意义

这一阶段不是“多加了几个字段”，而是完成了两件很重要的升级。

升级 1：数据模型终于足够支撑规则精化

有了 prev_close，你后面可以更合理地做：

涨跌停

涨跌幅

缺口分析

更精确的交易规则

这使得 AQuant 的数据模型从“极简可跑”走向“可以承载真实规则”。

升级 2：策略终于拥有统一运行环境

有了 Context，你的策略不再只是“看当前 bar 就决定”。

而是开始具备：

历史窗口

最新行情访问

当前时间访问

账户统一引用

这是把框架从“demo 级”带到“可写研究策略级”的关键一步。

十六、为什么这一步对长期维护特别重要

因为如果你没有 Context，后面每写一个策略，你都会重复造轮子：

各自缓存历史 bars

各自维护当前时间

各自管理账户引用

这样会导致：

代码重复

不同策略行为不一致

Bug 很难排查

而现在你已经把“策略的运行环境”抽出来了，这就是长期维护非常值钱的设计。

十七、当前版本的局限，必须明确知道

虽然现在已经能写均线策略，但还有几个限制你要清楚：

Context.history() 目前只返回原始 bars，不支持 DataFrame 或字段切片

还没有指标模块

还没有 order_target_value() / order_target_percent()

还没有 Analyzer

还没有配置系统

涨跌停仍然是主板 10% 简化版，没有板块/ST 区分

这些都不是问题，因为当前阶段的主线是正确的。

十八、你现在最好做的检查

请你自己对照确认：

Bar 是否已经有 prev_close

CNStockRule.get_price_limits() 是否已经基于 prev_close

Context 是否已经由 Engine 统一更新

Strategy 是否已经持有 self.context

所有 demo 是否都已经改成传入 context

测试是否全部通过

只要这 6 条都成立，Step 4 就完成了。

十九、下一步最该做什么

下一阶段最自然的方向是：

AQuant Step 5：策略下单接口升级

也就是加入真正适合国内股票回测的组合下单能力：

order_target_value

order_target_percent

rebalance

根据当前持仓自动计算买卖差额

向 100 股整数倍取整

与 T+1 和可卖数量联动

这是从“能写单标的策略”迈向“能写组合调仓策略”的关键一步。

下一条我就继续带你做 AQuant Step 5。