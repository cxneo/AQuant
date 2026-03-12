一、这一阶段你要理解的核心变化

上一版里，Broker 里写了这种逻辑：

卖出数量不能超过 sellable_qty

订单数量必须大于 0

这在第一版没问题，但它的问题是：

Broker 开始掺杂市场规则了。

而长期看：

Broker 应该负责订单生命周期

MarketRule 应该负责市场规则判断

Portfolio 应该负责记账

Strategy 应该负责下单意图

所以这一轮的目标是把职责重新划清。

二、这一轮完成后的 AQuant 会多什么

完成后你会得到：

MarketRule 规则基类

CNStockRule 中国股票规则实现

Portfolio 支持“今日买入数量”和“次日可卖”

Broker 改为调用规则类，而不是自己写死逻辑

Engine 支持“日终结转”

一组验证脚本和测试，确保 T+1 真正生效

三、这一阶段的目录调整

在 aquant/ 下新增 rules/ 目录：

AQuant/
├── aquant/
│   ├── rules/
│   │   ├── __init__.py
│   │   ├── base.py
│   │   └── cn_stock.py
Step 2.0：先创建目录和文件
mkdir -p AQuant/aquant/rules
touch AQuant/aquant/rules/__init__.py
touch AQuant/aquant/rules/base.py
touch AQuant/aquant/rules/cn_stock.py
四、先改 Position，因为 T+1 需要记录“今日买入”

上一版里，Position 只有：

qty

sellable_qty

avg_cost

但如果要做 T+1，仅有这些字段不够。

因为你必须知道：

今天买入了多少股，这部分今天不能卖，明天才能转成可卖。

所以我们要给 Position 增加一个字段：

today_buy_qty

Step 2.1：修改 aquant/portfolio/position.py

把原文件替换成下面这个版本：

from dataclasses import dataclass


@dataclass
class Position:
    """
    某个标的的持仓对象。

    字段说明：
    - symbol: 标的代码
    - qty: 当前总持仓数量
    - sellable_qty: 当前可卖数量
    - today_buy_qty: 今日买入数量（用于 T+1 规则）
    - avg_cost: 持仓均价
    - last_price: 最新价格（用于盯市）
    - realized_pnl: 已实现盈亏
    """
    symbol: str
    qty: int = 0
    sellable_qty: int = 0
    today_buy_qty: int = 0
    avg_cost: float = 0.0
    last_price: float = 0.0
    realized_pnl: float = 0.0

    def market_value(self) -> float:
        """
        当前持仓市值。
        """
        return self.qty * self.last_price

    def unrealized_pnl(self) -> float:
        """
        当前浮动盈亏。
        """
        return self.qty * (self.last_price - self.avg_cost)
为什么这里一定要提前引入 today_buy_qty

因为 T+1 不是“简单地不让卖”，而是：

总仓位会增加

但当天可卖仓位不增加

到下一个交易日，today_buy_qty 才转入 sellable_qty

这是账户状态建模问题，不是简单 if 判断能解决的。

Step 2.1：验证 Position
from aquant.portfolio.position import Position

pos = Position(symbol="600000.SH")
print(pos)

pos.today_buy_qty += 100
print("今日买入数量:", pos.today_buy_qty)
预期输出
Position(symbol='600000.SH', qty=0, sellable_qty=0, today_buy_qty=0, avg_cost=0.0, last_price=0.0, realized_pnl=0.0)
今日买入数量: 100
五、开始写规则基类 MarketRule

文件路径：

aquant/rules/base.py

代码如下：

from aquant.broker.order import Order
from aquant.portfolio.portfolio import Portfolio
from aquant.portfolio.position import Position


class MarketRule:
    """
    市场规则基类。

    设计目标：
    - 把“市场特有规则”从 Broker 中剥离出来
    - 让 Broker 只处理订单生命周期，不处理市场差异
    - 让不同市场/品种通过继承这个类来扩展

    例如后面可以有：
    - CNStockRule
    - CNETFRule
    - CNFutureRule
    """

    def validate_order(self, order: Order, portfolio: Portfolio) -> tuple[bool, str]:
        """
        校验订单是否合法。

        返回：
        - valid: True / False
        - reason: 不合法时的原因

        基类默认只做最宽松校验：
        - 数量必须大于0
        """
        if order.qty <= 0:
            return False, "委托数量必须大于0"

        return True, ""

    def on_buy_fill(self, position: Position, fill_qty: int) -> None:
        """
        买入成交后，如何更新持仓中的“可卖数量”和“今日买入数量”。

        不同市场规则不同：
        - T+0 市场：买入后立即可卖
        - T+1 市场：买入后当天不可卖，记到 today_buy_qty

        基类默认按 T+0 处理。
        """
        position.sellable_qty += fill_qty

    def on_end_of_day(self, portfolio: Portfolio) -> None:
        """
        日终结转逻辑。

        有些市场在日终需要把 today_buy_qty 转成 sellable_qty。
        基类默认什么都不做。
        """
        pass
为什么 MarketRule 里要有这三个接口

这三个接口分别解决三类不同问题：

1. validate_order

订单能不能下。

2. on_buy_fill

买入成交后账户状态怎么变化。

3. on_end_of_day

日终有哪些规则结转。

你会发现这三个点基本把“市场规则”最核心的生命周期覆盖了。

六、写 CNStockRule

文件路径：

aquant/rules/cn_stock.py

代码如下：

from aquant.rules.base import MarketRule
from aquant.broker.order import Order
from aquant.portfolio.portfolio import Portfolio
from aquant.portfolio.position import Position


class CNStockRule(MarketRule):
    """
    A股现货规则（第一版，先实现最核心约束）。

    当前实现：
    1. 数量必须大于0
    2. 买入数量必须是100股整数倍
    3. 卖出不能超过可卖数量
    4. 买入后当天不可卖（T+1）
    5. 日终后，将 today_buy_qty 转为 sellable_qty

    后续可继续扩展：
    - 零股卖出
    - 涨跌停
    - 停牌
    - ST / 创业板 / 科创板差异
    """

    def validate_order(self, order: Order, portfolio: Portfolio) -> tuple[bool, str]:
        """
        校验 A 股订单是否合法。
        """
        # 1. 数量必须 > 0
        if order.qty <= 0:
            return False, "委托数量必须大于0"

        # 2. 买入数量必须为100股整数倍
        if order.side == "BUY":
            if order.qty % 100 != 0:
                return False, "A股买入数量必须是100股整数倍"

        # 3. 卖出数量不能超过可卖数量
        if order.side == "SELL":
            pos = portfolio.get_position(order.symbol)
            if order.qty > pos.sellable_qty:
                return False, "卖出数量超过当前可卖数量"

        return True, ""

    def on_buy_fill(self, position: Position, fill_qty: int) -> None:
        """
        A股 T+1：
        买入后当天不可卖，因此不增加 sellable_qty，
        而是记入 today_buy_qty，等日终结转。
        """
        position.today_buy_qty += fill_qty

    def on_end_of_day(self, portfolio: Portfolio) -> None:
        """
        日终结转：
        把 today_buy_qty 转成 sellable_qty。
        """
        for pos in portfolio.positions.values():
            if pos.today_buy_qty > 0:
                pos.sellable_qty += pos.today_buy_qty
                pos.today_buy_qty = 0
为什么先只做这 5 条规则

因为这是 A 股最关键、最基础、最普遍的第一批规则。

先做这批是最划算的，因为它们会立刻影响：

下单校验

账户状态

策略能不能卖出

回测结果是否可信

后面再逐步扩展更复杂规则。

Step 2.2：验证 CNStockRule
from datetime import datetime
from aquant.rules.cn_stock import CNStockRule
from aquant.broker.order import Order
from aquant.portfolio.portfolio import Portfolio

rule = CNStockRule()
portfolio = Portfolio(initial_cash=100000)

# 非100股整数倍买入
order1 = Order(
    symbol="600000.SH",
    side="BUY",
    qty=150,
    order_type="MARKET",
    dt=datetime(2024, 1, 2)
)

print(rule.validate_order(order1, portfolio))

# 合法买入
order2 = Order(
    symbol="600000.SH",
    side="BUY",
    qty=100,
    order_type="MARKET",
    dt=datetime(2024, 1, 2)
)

print(rule.validate_order(order2, portfolio))
预期输出
(False, 'A股买入数量必须是100股整数倍')
(True, '')
七、改 Portfolio，让它接入 MarketRule

现在 Portfolio 的买入逻辑还是：

买入后直接增加 sellable_qty

这和 A 股 T+1 冲突，所以要改成：

Portfolio 不再自己决定买入后可卖数量怎么变化

改由 MarketRule.on_buy_fill() 决定

Step 2.3：修改 aquant/portfolio/portfolio.py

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
                # 没传市场规则时，默认按 T+0 处理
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
这里的设计意义

这一步很关键：

以前是 Portfolio 自己决定“买完后可卖不可以卖”。
现在变成：

Portfolio 只做账，规则层决定状态变化。

这就实现了解耦。

Step 2.3：验证 Portfolio + CNStockRule
from datetime import datetime
from aquant.portfolio.portfolio import Portfolio
from aquant.broker.fill import Fill
from aquant.rules.cn_stock import CNStockRule

rule = CNStockRule()
portfolio = Portfolio(initial_cash=100000, market_rule=rule)

buy_fill = Fill(
    order_id="o1",
    symbol="600000.SH",
    side="BUY",
    qty=100,
    price=10.0,
    dt=datetime(2024, 1, 2),
    commission=1.0,
    tax=0.0
)

portfolio.on_fill(buy_fill)

pos = portfolio.get_position("600000.SH")
print("总持仓:", pos.qty)
print("可卖数量:", pos.sellable_qty)
print("今日买入数量:", pos.today_buy_qty)
预期输出
总持仓: 100
可卖数量: 0
今日买入数量: 100

这说明 T+1 的买入后状态已经正确了。

八、改 Broker，让它使用 MarketRule.validate_order

之前 Broker 自己写了这些校验：

数量 > 0

卖出不能超过可卖数量

现在这些应该交给规则类。

Step 2.4：修改 aquant/broker/broker.py

替换成下面版本：

from aquant.broker.order import Order
from aquant.broker.fill import Fill
from aquant.broker.commission import CommissionModel
from aquant.broker.matcher import SimpleMatcher
from aquant.portfolio.portfolio import Portfolio
from aquant.data.bar import Bar
from aquant.rules.base import MarketRule


class Broker:
    """
    Broker 是模拟券商。

    它负责：
    - 接收订单
    - 调用 MarketRule 校验订单
    - 调用 Matcher 撮合
    - 生成 Fill

    注意：
    - Broker 不自己定义市场规则
    - 市场规则由注入的 MarketRule 决定
    """

    def __init__(
        self,
        commission_model: CommissionModel,
        matcher: SimpleMatcher,
        market_rule: MarketRule
    ):
        self.commission_model = commission_model
        self.matcher = matcher
        self.market_rule = market_rule
        self.active_orders: list[Order] = []

    def submit_order(self, order: Order, portfolio: Portfolio) -> None:
        """
        提交订单，先由市场规则统一校验。
        """
        valid, reason = self.market_rule.validate_order(order, portfolio)

        if not valid:
            order.status = "REJECTED"
            print(f"[Broker] 订单被拒绝: {reason} | order={order}")
            return

        order.status = "SUBMITTED"
        self.active_orders.append(order)

    def match_orders(self, dt, bars: list[Bar]) -> list[Fill]:
        fills = []
        bar_map = {bar.symbol: bar for bar in bars}
        remaining_orders = []

        for order in self.active_orders:
            bar = bar_map.get(order.symbol)

            if bar is None:
                remaining_orders.append(order)
                continue

            matched, price = self.matcher.match(order, bar)

            if matched:
                commission, tax = self.commission_model.calc(order.side, price, order.qty)

                fill = Fill(
                    order_id=order.order_id,
                    symbol=order.symbol,
                    side=order.side,
                    qty=order.qty,
                    price=price,
                    dt=dt,
                    commission=commission,
                    tax=tax
                )
                order.status = "FILLED"
                fills.append(fill)
            else:
                remaining_orders.append(order)

        self.active_orders = remaining_orders
        return fills

    def end_of_day(self, portfolio: Portfolio) -> None:
        """
        日终时由规则系统执行结转。
        """
        self.market_rule.on_end_of_day(portfolio)
为什么 end_of_day() 放在 Broker 上

严格说，日终结转也可以放在 Engine 直接调 Rule。
但这里放在 Broker 上有两个好处：

Broker 是“订单生命周期”的统一入口，更贴近“券商/交易系统”职责

Engine 不需要知道规则细节，只知道“调用 Broker 的日终结转”

这样 Engine 更干净。

Step 2.4：验证 Broker 拒绝非法订单
from datetime import datetime
from aquant.broker.broker import Broker
from aquant.broker.order import Order
from aquant.broker.commission import CommissionModel
from aquant.broker.matcher import SimpleMatcher
from aquant.rules.cn_stock import CNStockRule
from aquant.portfolio.portfolio import Portfolio

rule = CNStockRule()
portfolio = Portfolio(initial_cash=100000, market_rule=rule)

broker = Broker(
    commission_model=CommissionModel(),
    matcher=SimpleMatcher(),
    market_rule=rule
)

# 非100股整数倍买入，应被拒绝
order = Order(
    symbol="600000.SH",
    side="BUY",
    qty=150,
    order_type="MARKET",
    dt=datetime(2024, 1, 2)
)

broker.submit_order(order, portfolio)
print("订单状态:", order.status)
print("待成交订单数:", len(broker.active_orders))
预期输出
[Broker] 订单被拒绝: A股买入数量必须是100股整数倍 | order=...
订单状态: REJECTED
待成交订单数: 0
九、改 Engine，支持日终结转

如果不加日终结转，today_buy_qty 永远不会转成可卖。

Step 2.5：修改 aquant/core/engine.py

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

            # 1. 更新最新价格
            for bar in bars:
                self.portfolio.update_last_price(bar.symbol, bar.close)

            # 2. 策略生成订单
            self.strategy.on_bars(dt, bars, self.portfolio)
            orders = self.strategy.drain_orders()

            # 3. 提交订单
            for order in orders:
                self.broker.submit_order(order, self.portfolio)

            # 4. 撮合成交
            fills = self.broker.match_orders(dt, bars)

            # 5. 更新账户
            for fill in fills:
                self.portfolio.on_fill(fill)

            # 6. 记录快照
            self.portfolio.snapshot(dt)

            # 7. 日终结转（例如 T+1 把 today_buy_qty -> sellable_qty）
            self.broker.end_of_day(self.portfolio)

        self.strategy.on_finish()
        return self.portfolio
这里为什么把结转放在 snapshot 后面

因为通常你会希望：

当天快照反映的是“当天收盘后的资产情况”

而可卖数量这种交易状态，进入下一交易日才生效

这个顺序更符合直觉，也更适合后面扩展。

十、写一个专门验证 T+1 的策略

我们需要一个策略来验证：

第一天买入

第二天尝试卖出

因为前一天结转完成，所以第二天可以卖

同时也要能验证：

同一天买入后，策略若再次尝试卖出，应被拒绝

这里先做一个两阶段策略。

Step 2.6：新建 aquant/examples/t1_strategy.py
from aquant.strategy.base import Strategy


class BuyThenSellNextDayStrategy(Strategy):
    """
    验证 T+1 的策略：

    - 第一天买入 100 股
    - 第二天卖出 100 股

    用于验证：
    - 买入后当天不可卖
    - 次日结转后可以卖
    """

    def __init__(self, target_symbol: str):
        super().__init__()
        self.target_symbol = target_symbol
        self.step = 0

    def on_bars(self, dt, bars, portfolio):
        for bar in bars:
            if bar.symbol != self.target_symbol:
                continue

            # 第一次看到时买入
            if self.step == 0:
                self.buy(symbol=bar.symbol, qty=100, dt=dt)
                self.step = 1
                return

            # 第二次看到时卖出
            if self.step == 1:
                self.sell(symbol=bar.symbol, qty=100, dt=dt)
                self.step = 2
                return
十一、更新 run_demo.py，做 T+1 验证

你可以保留原来的 run_demo.py，也可以新增一个 run_t1_demo.py。
这里我建议新增，便于区分。

Step 2.7：新建 run_t1_demo.py
from datetime import datetime

from aquant.data.bar import Bar
from aquant.data.feed import DataFeed
from aquant.broker.commission import CommissionModel
from aquant.broker.matcher import SimpleMatcher
from aquant.broker.broker import Broker
from aquant.portfolio.portfolio import Portfolio
from aquant.core.engine import BacktestEngine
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
                volume=100000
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
                volume=120000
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
                volume=110000
            )
        ],
    }

    rule = CNStockRule()

    feed = DataFeed(data)
    strategy = BuyThenSellNextDayStrategy(target_symbol="600000.SH")
    broker = Broker(
        commission_model=CommissionModel(),
        matcher=SimpleMatcher(),
        market_rule=rule
    )
    portfolio = Portfolio(initial_cash=100000, market_rule=rule)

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
Step 2.7：运行验证
python run_t1_demo.py
预期输出逻辑

你应该看到：

第一天买入成功

第二天卖出成功

最终持仓归零

账户现金略高于初始资金（因为 10.2 买，10.7 卖，扣除费用后仍有盈利）

输出大致类似：

========== T+1 回测结果 ==========
最终现金: 100047.xxx
最终总市值: 0
最终总权益: 100047.xxx
持仓详情: {'600000.SH': Position(symbol='600000.SH', qty=0, sellable_qty=0, today_buy_qty=0, avg_cost=0.0, last_price=10.5, realized_pnl=...)}
净值快照:
...

数值不一定和我这完全一样，但方向应该一致。

十二、再做一个“同日买入后立刻卖出会失败”的验证

为了确认 T+1 真生效，我们再做一个专门的测试。

Step 2.8：写测试 tests/test_cn_stock_rule.py
from datetime import datetime

from aquant.rules.cn_stock import CNStockRule
from aquant.portfolio.portfolio import Portfolio
from aquant.broker.fill import Fill
from aquant.broker.order import Order


def test_cn_stock_buy_should_not_be_sellable_same_day():
    rule = CNStockRule()
    portfolio = Portfolio(initial_cash=100000, market_rule=rule)

    # 模拟当天买入成交
    buy_fill = Fill(
        order_id="o1",
        symbol="600000.SH",
        side="BUY",
        qty=100,
        price=10.0,
        dt=datetime(2024, 1, 2),
        commission=0.3,
        tax=0.0
    )

    portfolio.on_fill(buy_fill)
    pos = portfolio.get_position("600000.SH")

    # 当天买入后，不可卖
    assert pos.qty == 100
    assert pos.sellable_qty == 0
    assert pos.today_buy_qty == 100

    # 当天直接卖出，应被规则拒绝
    sell_order = Order(
        symbol="600000.SH",
        side="SELL",
        qty=100,
        order_type="MARKET",
        dt=datetime(2024, 1, 2)
    )

    valid, reason = rule.validate_order(sell_order, portfolio)
    assert valid is False
    assert "可卖数量" in reason


def test_cn_stock_position_should_be_sellable_next_day_after_eod():
    rule = CNStockRule()
    portfolio = Portfolio(initial_cash=100000, market_rule=rule)

    buy_fill = Fill(
        order_id="o1",
        symbol="600000.SH",
        side="BUY",
        qty=100,
        price=10.0,
        dt=datetime(2024, 1, 2),
        commission=0.3,
        tax=0.0
    )

    portfolio.on_fill(buy_fill)

    # 日终结转
    rule.on_end_of_day(portfolio)

    pos = portfolio.get_position("600000.SH")

    # 次日可卖
    assert pos.qty == 100
    assert pos.sellable_qty == 100
    assert pos.today_buy_qty == 0
Step 2.8：运行测试
pytest -q
预期输出
3 passed

因为你现在应该至少有：

原来的 smoke test

这里新增的两个 test

十三、这一轮你完成了什么

现在的 AQuant 已经发生了本质升级：

升级 1：Broker 不再写死市场规则

Broker 现在只做：

接收订单

调规则校验

撮合

生成 Fill

这使得 Broker 更稳定，更适合长期维护。

升级 2：Portfolio 不再定义可卖规则

Portfolio 只做账，
可卖数量什么时候增加，由 Rule 决定。

这意味着你以后换市场时，不需要改 Portfolio 逻辑。

升级 3：T+1 已成为系统级能力，而不是临时 if

这是最关键的。

很多人写回测会在卖出时临时写：

if today_buy:
    reject

这种写法不稳，因为它没有进入“账户状态模型”。

而你现在是：

买入后记录 today_buy_qty

日终结转

次日变成可卖

这是正确建模。

十四、这一阶段的设计价值

你以后再做这些扩展时，就会非常轻松：

做 ETF 规则

新建一个 CNETFRule，覆盖：

买入手数规则

T+0 / T+1 逻辑

做涨跌停

在 Rule 或 Matcher 里增加价格限制判断。

做停牌

Rule 校验或 Matcher 层直接拒绝成交。

做零股卖出

只改 CNStockRule.validate_order() 即可。

十五、这一轮结束后，建议你自己做一次完整检查

你现在应该检查这些点：

Portfolio.on_fill() 是否已经不再直接加 sellable_qty

Broker.submit_order() 是否已经调用 market_rule.validate_order()

Engine.run() 是否已经调用 broker.end_of_day()

Position 是否已有 today_buy_qty

Portfolio 和 Broker 是否都注入了同一个 rule

只要这 5 条都成立，当前结构就对了。

十六、下一步最该做什么

接下来最合理的下一阶段，不是马上上指标系统，而是继续把国内市场仿真能力补齐。

我建议下一步做：

AQuant Step 3：订单校验器和撮合器细化

具体包括：

拆出 OrderValidator

增加停牌校验

增加涨跌停价格限制

增加限价单更合理撮合

为后续“一字板不成交”“部分成交”预留接口

保持 Rule / Validator / Matcher 的边界清晰

这是让 AQuant 从“能表达中国规则”继续升级成“更像真实中国市场”的关键一步。

下一条我就继续带你做 AQuant Step 3，还是保持一样的方式：有代码、注释、验证和预期输出。