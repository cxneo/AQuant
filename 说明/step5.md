好，我们继续 AQuant Step 5，并且沿用你刚刚确认过的边界：

账户状态 / 交易语义 继续由框架内建

策略研究输入 不写死到核心里，后面通过数据访问层扩展

所以这一轮我们只做：

目标市值 / 目标仓位 / 组合调仓接口

不碰你说的那些研究字段。

一、这一步的目标再明确一次

Step 5 完成后，策略可以这样写：

self.order_target_value("600000.SH", 100000, price, dt)
self.order_target_percent("600000.SH", 0.2, price, dt)
self.rebalance({"600000.SH": 0.5, "000001.SZ": 0.5}, price_map, dt)

而不是自己在策略里手搓：

当前仓位

当前市值

差额

买多少股

卖多少股

100 股取整

这些计算逻辑应该沉到框架层。

二、这一步为什么仍然合理

你刚才担心“市值是不是不该写死”。

现在我们明确一下，这一步里出现的“市值”只有两种：

1. 账户持仓市值

例如：

current_value = pos.qty * price

这属于账户状态，应该由框架维护。
这一步用的就是这个。

2. 股票总市值 / 流通市值因子

这个不属于当前步骤，不放到框架核心里。
后面单独做数据访问层。

所以 Step 5 继续做没有问题。

三、Step 5 的代码落点

我们主要改这几个地方：

aquant/strategy/base.py

新增一个示例策略 aquant/examples/rebalance_strategy.py

新增演示脚本 run_rebalance_demo.py

新增测试 tests/test_strategy_target_orders.py

四、Step 5.1：升级 Strategy 基类

文件路径：

aquant/strategy/base.py

请把它替换成下面这个版本。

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
        """
        生成买单。
        """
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
        """
        生成卖单。
        """
        order = Order(
            symbol=symbol,
            side="SELL",
            qty=qty,
            order_type="LIMIT" if limit_price is not None else "MARKET",
            dt=dt,
            limit_price=limit_price
        )
        self._pending_orders.append(order)

    def _round_down_to_lot(self, qty: int, lot_size: int = 100) -> int:
        """
        将数量按最小交易单位向下取整。

        对 A 股普通买入来说，通常按 100 股整数倍。
        例如：
        - 356 -> 300
        - 100 -> 100
        - 99  -> 0
        """
        if qty <= 0:
            return 0
        return (qty // lot_size) * lot_size

    def order_target_value(self, symbol: str, target_value: float, price: float, dt) -> None:
        """
        将某个标的调整到目标市值。

        参数：
        - symbol: 标的代码
        - target_value: 目标市值（元）
        - price: 当前参考价格
        - dt: 当前时间

        逻辑：
        1. 计算当前持仓市值
        2. 计算目标与当前之间的差额
        3. 差额 > 0 则买入
        4. 差额 < 0 则卖出
        5. 买入按100股向下取整
        6. 卖出不超过当前可卖数量
        """
        if price <= 0:
            return

        portfolio = self.context.portfolio
        pos = portfolio.get_position(symbol)

        current_value = pos.qty * price
        diff_value = target_value - current_value

        # 需要买入
        if diff_value > 0:
            raw_qty = int(diff_value / price)
            buy_qty = self._round_down_to_lot(raw_qty, lot_size=100)

            if buy_qty > 0:
                self.buy(symbol=symbol, qty=buy_qty, dt=dt)

        # 需要卖出
        elif diff_value < 0:
            raw_qty = int(abs(diff_value) / price)

            # 卖出数量不能超过当前可卖数量
            sell_qty = min(raw_qty, pos.sellable_qty)

            # 当前版本先不对卖出做100股强取整
            # 后面如要细化零股卖出/整手规则，再单独升级
            if sell_qty > 0:
                self.sell(symbol=symbol, qty=sell_qty, dt=dt)

    def order_target_percent(self, symbol: str, target_percent: float, price: float, dt) -> None:
        """
        将某个标的调整到目标仓位比例。

        参数：
        - symbol: 标的代码
        - target_percent: 目标仓位，例如 0.2 表示 20%
        - price: 当前参考价格
        - dt: 当前时间
        """
        portfolio = self.context.portfolio
        total_equity = portfolio.total_equity()
        target_value = total_equity * target_percent
        self.order_target_value(symbol=symbol, target_value=target_value, price=price, dt=dt)

    def rebalance(self, targets: dict[str, float], price_map: dict[str, float], dt) -> None:
        """
        按目标仓位比例对多个标的进行调仓。

        参数：
        - targets: 目标仓位字典，例如 {"600000.SH": 0.5, "000001.SZ": 0.5}
        - price_map: 当前价格字典，例如 {"600000.SH": 10.0, "000001.SZ": 12.0}
        - dt: 当前时间

        当前版本简化逻辑：
        1. 当前持有但不在 targets 中的标的，尝试调到 0
        2. targets 中的标的，按目标权重调仓
        """
        portfolio = self.context.portfolio

        # 先处理当前持仓中不在目标列表里的标的
        current_symbols = list(portfolio.positions.keys())
        for symbol in current_symbols:
            if symbol not in targets and symbol in price_map:
                self.order_target_percent(symbol, 0.0, price_map[symbol], dt)

        # 再处理目标组合中的标的
        for symbol, target_percent in targets.items():
            price = price_map.get(symbol)
            if price is None or price <= 0:
                continue
            self.order_target_percent(symbol, target_percent, price, dt)

    def drain_orders(self):
        """
        取出当前轮生成的所有订单，并清空缓存。
        """
        orders = self._pending_orders[:]
        self._pending_orders.clear()
        return orders
五、这段代码里你要重点理解的 3 件事
1. order_target_value() 不是策略因子逻辑

它只是账户调仓语义：

当前有多少持仓

想调到多少市值

差额是多少

该下什么订单

这属于交易框架能力，不是研究数据硬编码。

2. order_target_percent() 是策略最常用抽象

多数股票策略真正想表达的是：

买到 20%

降到 5%

清仓

不是“买 1700 股”。

所以这个接口非常重要。

3. rebalance() 让组合策略第一次真正可写

这个接口是以后做：

TopN 选股

轮动

行业分配

因子组合

的基础。

六、Step 5.2：验证基础下单接口

先手动运行这段代码，确认 Strategy 新接口正常。

from datetime import datetime
from aquant.strategy.base import Strategy
from aquant.core.context import Context
from aquant.portfolio.portfolio import Portfolio


class DemoStrategy(Strategy):
    pass


portfolio = Portfolio(initial_cash=100000)
context = Context(portfolio=portfolio)
strategy = DemoStrategy(context=context)

print("356 ->", strategy._round_down_to_lot(356))
print("99 ->", strategy._round_down_to_lot(99))

strategy.order_target_value(
    symbol="600000.SH",
    target_value=10500,
    price=10.0,
    dt=datetime(2024, 1, 2)
)

orders = strategy.drain_orders()
print(orders)
预期输出

你应该看到：

356 -> 300
99 -> 0
[Order(... qty=1000 ...)]

解释：

目标市值 10500

价格 10

需要约 1050 股

向下取整后变成 1000 股

七、Step 5.3：写一个组合调仓策略示例

文件路径：

aquant/examples/rebalance_strategy.py

代码如下：

from aquant.strategy.base import Strategy


class StepRebalanceStrategy(Strategy):
    """
    一个用于验证 order_target_percent / rebalance 的示例策略。

    行为：
    - 第1次运行：调到 50% 仓位
    - 第2次运行：调到 80% 仓位
    - 第3次运行：调到 0% 仓位（尝试清仓）
    """

    def __init__(self, context, target_symbol: str):
        super().__init__(context=context)
        self.target_symbol = target_symbol
        self.step = 0

    def on_bars(self, dt, bars, portfolio):
        price_map = {bar.symbol: bar.close for bar in bars}

        if self.target_symbol not in price_map:
            return

        if self.step == 0:
            self.rebalance(
                targets={self.target_symbol: 0.5},
                price_map=price_map,
                dt=dt
            )
            self.step = 1
            return

        if self.step == 1:
            self.rebalance(
                targets={self.target_symbol: 0.8},
                price_map=price_map,
                dt=dt
            )
            self.step = 2
            return

        if self.step == 2:
            self.rebalance(
                targets={},
                price_map=price_map,
                dt=dt
            )
            self.step = 3
            return
八、Step 5.4：写演示脚本

文件路径：

run_rebalance_demo.py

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
from aquant.examples.rebalance_strategy import StepRebalanceStrategy
from aquant.rules.cn_stock import CNStockRule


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

    engine = BacktestEngine(
        feed=feed,
        strategy=strategy,
        broker=broker,
        portfolio=portfolio
    )

    result = engine.run()

    print("========== Rebalance 回测结果 ==========")
    print("最终现金:", result.cash)
    print("最终总市值:", result.total_market_value())
    print("最终总权益:", result.total_equity())
    print("持仓详情:", result.positions)
    print("净值快照:")
    for row in result.history_nav:
        print(row)


if __name__ == "__main__":
    main()
九、Step 5.5：运行这个 demo

在项目根目录执行：

python run_rebalance_demo.py
预期验证逻辑

你应该看到下面这种行为路径：

第一天

目标仓位 50%

会买入大约一半资金对应的股数

第二天

目标仓位从 50% 提高到 80%

会继续加仓

第三天

目标组合为空，相当于清仓

会根据可卖数量生成卖单

最后

仓位应接近或回到 0

账户权益会根据价格变化发生浮动

具体数字会受：

买入取整

价格变化

手续费
影响。

十、Step 5.6：补测试

文件路径：

tests/test_strategy_target_orders.py

代码如下：

from datetime import datetime

from aquant.strategy.base import Strategy
from aquant.core.context import Context
from aquant.portfolio.portfolio import Portfolio
from aquant.broker.fill import Fill
from aquant.rules.cn_stock import CNStockRule


class DemoStrategy(Strategy):
    pass


def test_round_down_to_lot():
    portfolio = Portfolio(initial_cash=100000)
    context = Context(portfolio=portfolio)
    strategy = DemoStrategy(context=context)

    assert strategy._round_down_to_lot(356) == 300
    assert strategy._round_down_to_lot(100) == 100
    assert strategy._round_down_to_lot(99) == 0


def test_order_target_value_should_generate_buy_order():
    portfolio = Portfolio(initial_cash=100000)
    context = Context(portfolio=portfolio)
    strategy = DemoStrategy(context=context)

    strategy.order_target_value(
        symbol="600000.SH",
        target_value=10500,
        price=10.0,
        dt=datetime(2024, 1, 2)
    )

    orders = strategy.drain_orders()
    assert len(orders) == 1
    assert orders[0].side == "BUY"
    assert orders[0].qty == 1000


def test_order_target_percent_should_generate_buy_order():
    portfolio = Portfolio(initial_cash=100000)
    context = Context(portfolio=portfolio)
    strategy = DemoStrategy(context=context)

    strategy.order_target_percent(
        symbol="600000.SH",
        target_percent=0.2,
        price=10.0,
        dt=datetime(2024, 1, 2)
    )

    orders = strategy.drain_orders()
    assert len(orders) == 1
    assert orders[0].side == "BUY"
    assert orders[0].qty == 2000


def test_order_target_value_should_generate_sell_order_based_on_sellable_qty():
    rule = CNStockRule()
    portfolio = Portfolio(initial_cash=100000, market_rule=rule)
    context = Context(portfolio=portfolio)
    strategy = DemoStrategy(context=context)

    # 模拟一笔买入，并做日终结转，让仓位变成可卖
    buy_fill = Fill(
        order_id="o1",
        symbol="600000.SH",
        side="BUY",
        qty=1000,
        price=10.0,
        dt=datetime(2024, 1, 2),
        commission=0.0,
        tax=0.0
    )
    portfolio.on_fill(buy_fill)
    rule.on_end_of_day(portfolio)

    # 当前持仓1000股，价格10元，市值10000
    # 目标市值5000 => 应卖出500股
    strategy.order_target_value(
        symbol="600000.SH",
        target_value=5000,
        price=10.0,
        dt=datetime(2024, 1, 3)
    )

    orders = strategy.drain_orders()
    assert len(orders) == 1
    assert orders[0].side == "SELL"
    assert orders[0].qty == 500
十一、Step 5.7：运行测试

在项目根目录执行：

pytest -q
预期输出

你应该看到新增测试通过，例如：

14 passed

具体数量取决于你前面已经累计了多少测试，但这 4 个新测试必须通过。

十二、这一步完成后，你的 AQuant 得到了什么

现在 AQuant 的策略层已经不再只是“下具体股数的订单”，而是开始具备：

目标市值调仓

目标仓位调仓

组合调仓

这会让后面写股票策略轻松很多。

十三、这一轮最重要的设计收获
1. 策略表达能力更自然了

策略更像在表达投资意图，而不是手工做会计。

2. 框架继续吸收交易细节

100 股取整、可卖数量限制都沉到了框架层。

3. 为下一步 Analyzer 做好了准备

因为现在已经能做“像样的调仓”，下一步就该分析：

收益

回撤

胜率

交易次数

换手

十四、当前版本还有哪些刻意没做满

这一轮我们故意先不做这些：

多标的调仓的现金冲突优化

先卖后买排序优化

更严格的卖出整手/零股规则

交易成本预估型调仓

调仓去重和订单合并

这些可以留到后面迭代。

十五、你现在最好做的检查

请你确认这几件事：

Strategy 里已经有：

_round_down_to_lot

order_target_value

order_target_percent

rebalance

run_rebalance_demo.py 能正常跑

tests/test_strategy_target_orders.py 全通过

原有 demo 不受影响

只要这些都成立，Step 5 就完成了。

十六、下一步最自然的方向

下一阶段最值得做的是 AQuant Step 6：Analyzer 与回测结果分析模块。

因为现在已经能：

下单

调仓

回测

持仓管理

接下来就应该让框架“会总结结果”。

下一条我继续带你做 Step 6。