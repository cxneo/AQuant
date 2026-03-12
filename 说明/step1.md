这个部分非常关键，因为框架以后好不好维护，取决于现在的边界有没有划清楚。

原则 1：模块职责单一

每个模块只做一件事。

例如：

data：只负责数据

strategy：只负责产生交易意图

broker：只负责订单与成交

portfolio：只负责记账

engine：只负责调度

这样以后你改一个模块，不会把全系统带崩。

原则 2：策略不能直接改账户

策略只能说：

“我要买”
“我要卖”
“我想把仓位调到多少”

但策略不能直接扣现金、改持仓。

因为：

账户变化应该由成交驱动

下单不等于成交

后面还有 rejected / partial / cancel 等状态

所以：

Strategy -> Order

Broker -> Fill

Portfolio -> 根据 Fill 记账

原则 3：市场规则必须可插拔

A 股、ETF、期货、港股规则不同，不能写死。

所以必须有：

MarketRule 基类

CNStockRule

CNETFRule

后面可以扩 CNFutureRule

这样 AQuant 才是“框架”，不是“一次性脚本”。

原则 4：先做最小闭环，再加复杂功能

不要一开始就写：

多账户

实盘

Tick 撮合

参数优化

图形界面

因子研究平台

先把：

数据

策略

下单

成交

账户

这条主链路跑通。

三、AQuant 第一阶段的目录结构

先不要建太复杂。第一阶段用这个目录：

AQuant/
├── aquant/
│   ├── __init__.py
│   ├── core/
│   │   ├── __init__.py
│   │   └── engine.py
│   ├── data/
│   │   ├── __init__.py
│   │   ├── bar.py
│   │   └── feed.py
│   ├── broker/
│   │   ├── __init__.py
│   │   ├── order.py
│   │   ├── fill.py
│   │   ├── commission.py
│   │   ├── matcher.py
│   │   └── broker.py
│   ├── portfolio/
│   │   ├── __init__.py
│   │   ├── position.py
│   │   └── portfolio.py
│   ├── strategy/
│   │   ├── __init__.py
│   │   └── base.py
│   └── examples/
│       ├── __init__.py
│       └── buy_and_hold.py
├── tests/
│   └── test_smoke.py
├── run_demo.py
└── requirements.txt
为什么第一阶段就要这样拆

因为这是长期维护最划算的拆法。

aquant/core

放引擎和调度逻辑。

aquant/data

放数据对象和数据推进器。

aquant/broker

放订单、成交、费用、撮合、Broker。

aquant/portfolio

放持仓和账户。

aquant/strategy

放策略基类。

aquant/examples

放示例策略，不污染主代码。

tests

放测试。

四、第一步：创建项目骨架

先建目录和空文件。

你可以手动建，也可以用命令行。

Step 0：创建目录
mkdir -p AQuant/aquant/core
mkdir -p AQuant/aquant/data
mkdir -p AQuant/aquant/broker
mkdir -p AQuant/aquant/portfolio
mkdir -p AQuant/aquant/strategy
mkdir -p AQuant/aquant/examples
mkdir -p AQuant/tests
Step 0：创建 __init__.py
touch AQuant/aquant/__init__.py
touch AQuant/aquant/core/__init__.py
touch AQuant/aquant/data/__init__.py
touch AQuant/aquant/broker/__init__.py
touch AQuant/aquant/portfolio/__init__.py
touch AQuant/aquant/strategy/__init__.py
touch AQuant/aquant/examples/__init__.py
Step 0：创建 requirements.txt

第一阶段先尽量少依赖：

pandas>=2.0.0
pytest>=8.0.0
为什么暂时不加很多库

因为第一阶段我们主要做框架骨架，不需要：

TA-Lib

numpy-heavy feature engine

plotly

sqlalchemy

pyarrow

能少依赖就少依赖，这样最稳。

Step 0：验证项目结构

进入项目目录后执行：

tree AQuant

如果你没有 tree，可以用：

find AQuant -maxdepth 3 -type f
Step 0 预期验证结果

你应该能看到类似：

AQuant/
├── aquant/
│   ├── __init__.py
│   ├── broker/
│   │   └── __init__.py
│   ├── core/
│   │   └── __init__.py
│   ├── data/
│   │   └── __init__.py
│   ├── examples/
│   │   └── __init__.py
│   ├── portfolio/
│   │   └── __init__.py
│   └── strategy/
│       └── __init__.py
├── requirements.txt
└── tests/

如果这个都不对，后面先别写代码。

五、第二步：先写最基础的数据对象

这一步非常重要。
先把系统里的基础“语言”定义出来。

我们先写 4 个核心对象：

Bar

Order

Fill

Position

六、Step 1：写 Bar

文件路径：

aquant/data/bar.py

代码如下：

from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass
class Bar:
    """
    表示一根K线数据。

    这是量化回测里最基础的数据对象之一。
    DataFeed 会不断产出 Bar，
    Strategy 会读取 Bar，
    Broker 会用 Bar 做撮合，
    Portfolio 会用 Bar 做盯市。

    字段说明：
    - dt: bar 对应的时间
    - symbol: 标的代码，例如 600000.SH
    - open/high/low/close: OHLC 价格
    - volume: 成交量
    - amount: 成交额（可选）
    - paused: 是否停牌（默认 False）
    """
    dt: datetime
    symbol: str
    open: float
    high: float
    low: float
    close: float
    volume: float
    amount: Optional[float] = None
    paused: bool = False
为什么 Bar 要用 dataclass

因为它是一个纯数据对象：

没有复杂行为

主要作用是装数据

dataclass 自带初始化和打印，维护起来简单

这是长期维护里非常推荐的做法。

Step 1：验证 Bar

在项目根目录新建一个临时测试文件，或者直接在 Python 解释器里运行：

from datetime import datetime
from aquant.data.bar import Bar

bar = Bar(
    dt=datetime(2024, 1, 2),
    symbol="600000.SH",
    open=10.0,
    high=10.5,
    low=9.8,
    close=10.2,
    volume=100000
)

print(bar)
Step 1 预期输出
Bar(dt=datetime.datetime(2024, 1, 2, 0, 0), symbol='600000.SH', open=10.0, high=10.5, low=9.8, close=10.2, volume=100000, amount=None, paused=False)

说明 Bar 定义没问题。

七、Step 2：写 Order

文件路径：

aquant/broker/order.py

代码如下：

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional
import uuid


@dataclass
class Order:
    """
    订单对象。

    Strategy 不会直接改账户，而是生成 Order，
    然后交给 Broker 去处理。

    字段说明：
    - symbol: 标的代码
    - side: BUY 或 SELL
    - qty: 下单数量
    - order_type: MARKET 或 LIMIT
    - dt: 下单时间
    - limit_price: 限价单价格，市价单可为 None
    - status: 订单状态
    - order_id: 唯一订单ID，默认自动生成
    """
    symbol: str
    side: str
    qty: int
    order_type: str
    dt: datetime
    limit_price: Optional[float] = None
    status: str = "NEW"
    order_id: str = field(default_factory=lambda: str(uuid.uuid4()))
为什么订单一定要单独建类

因为策略的“意图”和市场的“结果”不是同一个东西。

比如：

策略想买 1000 股

Broker 发现资金不足

或者涨停无法成交

或者成交一部分

所以中间一定要有一个“委托对象”作为桥梁。

Step 2：验证 Order
from datetime import datetime
from aquant.broker.order import Order

order = Order(
    symbol="600000.SH",
    side="BUY",
    qty=100,
    order_type="MARKET",
    dt=datetime(2024, 1, 2)
)

print(order)
print(order.order_id)
Step 2 预期输出

你会看到类似：

Order(symbol='600000.SH', side='BUY', qty=100, order_type='MARKET', dt=datetime.datetime(2024, 1, 2, 0, 0), limit_price=None, status='NEW', order_id='...')

order_id 是一个 UUID 字符串，每次都不同，这正常。

八、Step 3：写 Fill

文件路径：

aquant/broker/fill.py

代码如下：

from dataclasses import dataclass
from datetime import datetime


@dataclass
class Fill:
    """
    成交对象。

    Order 是委托，
    Fill 是委托真正成交后的结果。

    一个订单可能：
    - 完全不成交
    - 完全成交
    - 部分成交（后面可以扩展）

    当前第一阶段先支持“整笔成交”。
    """
    order_id: str
    symbol: str
    side: str
    qty: int
    price: float
    dt: datetime
    commission: float = 0.0
    tax: float = 0.0
为什么 Fill 不能和 Order 合并

因为一个 Order 代表“我要买/卖”，
一个 Fill 代表“市场真的成交了”。

这两个语义必须分开，否则未来做：

部分成交

多次成交

撤单

订单追踪

都会非常痛苦。

Step 3：验证 Fill
from datetime import datetime
from aquant.broker.fill import Fill

fill = Fill(
    order_id="abc123",
    symbol="600000.SH",
    side="BUY",
    qty=100,
    price=10.2,
    dt=datetime(2024, 1, 2),
    commission=0.3,
    tax=0.0
)

print(fill)
Step 3 预期输出
Fill(order_id='abc123', symbol='600000.SH', side='BUY', qty=100, price=10.2, dt=datetime.datetime(2024, 1, 2, 0, 0), commission=0.3, tax=0.0)
九、Step 4：写 Position

文件路径：

aquant/portfolio/position.py

代码如下：

from dataclasses import dataclass


@dataclass
class Position:
    """
    某个标的的持仓对象。

    这里记录的是“某一只股票/ETF 当前在账户中的持仓状态”。

    字段说明：
    - symbol: 标的代码
    - qty: 当前总持仓数量
    - sellable_qty: 当前可卖数量
    - avg_cost: 持仓均价
    - last_price: 最新价格（用于盯市）
    - realized_pnl: 已实现盈亏
    """
    symbol: str
    qty: int = 0
    sellable_qty: int = 0
    avg_cost: float = 0.0
    last_price: float = 0.0
    realized_pnl: float = 0.0

    def market_value(self) -> float:
        """
        当前持仓市值 = 持仓数量 * 最新价格
        """
        return self.qty * self.last_price

    def unrealized_pnl(self) -> float:
        """
        当前浮动盈亏 = 持仓数量 * (最新价 - 持仓成本)
        """
        return self.qty * (self.last_price - self.avg_cost)
为什么 Position 里要有 sellable_qty

因为国内市场里“持仓数量”和“可卖数量”不是一回事。

这个字段虽然在第一阶段还不会 fully 用到，但必须从第一天就设计进去。

否则后面你加 T+1 时要重构很多地方。

Step 4：验证 Position
from aquant.portfolio.position import Position

pos = Position(symbol="600000.SH", qty=100, sellable_qty=100, avg_cost=10.0, last_price=10.5)

print("市值:", pos.market_value())
print("浮盈:", pos.unrealized_pnl())
Step 4 预期输出
市值: 1050.0
浮盈: 50.0
十、到这里先做一次小结

我们已经完成了 AQuant 的第一批核心对象：

Bar

Order

Fill

Position

这一步的意义是：

先把系统里“最基础的数据语言”定义清楚

后面所有模块都会围绕这些对象展开。

十一、Step 5：写 Portfolio

这是第一阶段里最关键的类之一。
因为回测系统最终可信不可信，很大程度上取决于账户记账是否正确。

文件路径：

aquant/portfolio/portfolio.py

代码如下：

from typing import Dict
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
    Portfolio 不负责下单，也不负责撮合，
    它只负责“账户账本”。
    """

    def __init__(self, initial_cash: float):
        """
        初始化账户。

        参数：
        - initial_cash: 初始资金
        """
        self.initial_cash = initial_cash
        self.cash = initial_cash
        self.positions: Dict[str, Position] = {}
        self.history_nav = []

    def get_position(self, symbol: str) -> Position:
        """
        获取某个标的的持仓对象。
        如果当前没有该标的持仓，则创建一个空持仓。

        这样可以避免外部到处判断 if symbol not in positions。
        """
        if symbol not in self.positions:
            self.positions[symbol] = Position(symbol=symbol)
        return self.positions[symbol]

    def update_last_price(self, symbol: str, price: float) -> None:
        """
        更新某个标的的最新价格。
        用于计算持仓市值和浮动盈亏。
        """
        pos = self.get_position(symbol)
        pos.last_price = price

    def on_fill(self, fill: Fill) -> None:
        """
        根据一笔成交回报更新账户。

        这里是整个账户记账的核心逻辑之一。

        BUY:
            - 扣现金
            - 增持仓
            - 更新持仓均价
            - 增加可卖数量（第一阶段先这么做，后续接 T+1 规则再改）

        SELL:
            - 加现金
            - 减持仓
            - 更新已实现盈亏
        """
        pos = self.get_position(fill.symbol)

        if fill.side == "BUY":
            total_cost = fill.qty * fill.price + fill.commission + fill.tax

            # 扣减现金
            self.cash -= total_cost

            # 原持仓总成本
            old_total_cost = pos.avg_cost * pos.qty

            # 新买入成本（这里只算成交价，不含手续费到持仓成本里）
            new_total_cost = fill.qty * fill.price

            new_qty = pos.qty + fill.qty

            if new_qty > 0:
                pos.avg_cost = (old_total_cost + new_total_cost) / new_qty

            pos.qty = new_qty

            # 第一阶段简化处理：买入后立即可卖
            pos.sellable_qty += fill.qty

        elif fill.side == "SELL":
            revenue = fill.qty * fill.price - fill.commission - fill.tax

            # 增加现金
            self.cash += revenue

            # 更新已实现盈亏
            pos.realized_pnl += fill.qty * (fill.price - pos.avg_cost) - fill.commission - fill.tax

            pos.qty -= fill.qty
            pos.sellable_qty -= fill.qty

            # 如果仓位归零，则把成本清零
            if pos.qty == 0:
                pos.avg_cost = 0.0

    def total_market_value(self) -> float:
        """
        返回所有持仓总市值。
        """
        return sum(pos.market_value() for pos in self.positions.values())

    def total_equity(self) -> float:
        """
        账户总权益 = 现金 + 持仓总市值
        """
        return self.cash + self.total_market_value()

    def snapshot(self, dt) -> None:
        """
        记录一个时点的账户快照。
        后面可用于画净值曲线、算回撤等。
        """
        self.history_nav.append({
            "dt": dt,
            "cash": self.cash,
            "market_value": self.total_market_value(),
            "equity": self.total_equity(),
        })
为什么 Portfolio 设计成这样

这段代码里，最关键的是这几点：

1. Portfolio 只记账

它不关心：

为什么要买

为什么能成交

市场规则是什么

它只关心：

成交结果是什么

账户要怎么更新

这就是单一职责。

2. get_position() 自动创建空持仓

这样别的模块用起来非常干净，减少到处写判断。

3. history_nav 从第一阶段就保留

后面做：

净值曲线

回撤

月收益

绩效分析

都离不开它。

Step 5：验证 Portfolio

写一个简单验证脚本：

from datetime import datetime
from aquant.portfolio.portfolio import Portfolio
from aquant.broker.fill import Fill

portfolio = Portfolio(initial_cash=100000)

# 模拟买入成交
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
portfolio.update_last_price("600000.SH", 10.5)

print("现金:", portfolio.cash)
print("持仓:", portfolio.get_position("600000.SH"))
print("总权益:", portfolio.total_equity())
Step 5 预期输出
现金: 98999.0
持仓: Position(symbol='600000.SH', qty=100, sellable_qty=100, avg_cost=10.0, last_price=10.5, realized_pnl=0.0)
总权益: 100049.0

解释一下：

初始资金 100000

买入 100 股，价格 10，共 1000 元

手续费 1 元

现金变成 98999

最新价 10.5，所以持仓市值 1050

总权益 = 98999 + 1050 = 100049

如果结果不一致，先不要往下走。

十二、Step 6：写费用模型 CommissionModel

文件路径：

aquant/broker/commission.py

代码如下：

class CommissionModel:
    """
    费用模型。

    当前第一阶段使用一个非常简单的费用模型：
    - 佣金：成交额 * 0.0003
    - 印花税：卖出时成交额 * 0.001
    """

    def calc(self, side: str, price: float, qty: int) -> tuple[float, float]:
        """
        计算手续费和税费。

        返回：
        - commission: 手续费
        - tax: 税费
        """
        turnover = price * qty
        commission = turnover * 0.0003
        tax = turnover * 0.001 if side == "SELL" else 0.0
        return commission, tax
为什么费用模型单独抽类

因为后面你很可能要扩展：

股票手续费

ETF 手续费

期货手续费

最低佣金

沪深差异

分段费率

如果把这些全塞进 Broker，以后会很乱。

Step 6：验证费用模型
from aquant.broker.commission import CommissionModel

cm = CommissionModel()

print(cm.calc("BUY", 10.0, 100))
print(cm.calc("SELL", 10.0, 100))
Step 6 预期输出
(0.3, 0.0)
(0.3, 1.0)

说明：

买入：佣金 0.3，税费 0

卖出：佣金 0.3，印花税 1.0

十三、Step 7：写撮合器 SimpleMatcher

文件路径：

aquant/broker/matcher.py

代码如下：

from aquant.broker.order import Order
from aquant.data.bar import Bar


class SimpleMatcher:
    """
    最简单的撮合器。

    第一阶段先做“bar 级别撮合”：
    - 市价单：按当前 bar.close 成交
    - 限价单：如果限价落在 [low, high] 区间内，则认为成交
    - 停牌：不成交

    这是一个最小可运行版本，
    后面再逐步扩展到更贴近 A 股实际的撮合逻辑。
    """

    def match(self, order: Order, bar: Bar) -> tuple[bool, float]:
        """
        尝试撮合一个订单。

        返回：
        - matched: 是否成交
        - price: 成交价（如果未成交则返回 0.0）
        """
        # 停牌无法成交
        if bar.paused:
            return False, 0.0

        # 市价单：直接按收盘价成交
        if order.order_type == "MARKET":
            return True, bar.close

        # 限价单：若限价落在当根K线价格区间内，则认为成交
        if order.order_type == "LIMIT":
            if order.limit_price is not None and bar.low <= order.limit_price <= bar.high:
                return True, order.limit_price

        return False, 0.0
为什么第一阶段的撮合故意简单

因为撮合会迅速变得极其复杂：

部分成交

一字板

涨跌停封单

量价约束

集合竞价

盘口深度

如果一开始就把撮合写复杂，你整个项目会陷入泥潭。

第一阶段目标是：

先建立正确架构，而不是先建立最复杂规则

Step 7：验证 SimpleMatcher
from datetime import datetime
from aquant.broker.order import Order
from aquant.data.bar import Bar
from aquant.broker.matcher import SimpleMatcher

matcher = SimpleMatcher()

bar = Bar(
    dt=datetime(2024, 1, 2),
    symbol="600000.SH",
    open=10.0,
    high=10.5,
    low=9.8,
    close=10.2,
    volume=100000
)

market_order = Order(
    symbol="600000.SH",
    side="BUY",
    qty=100,
    order_type="MARKET",
    dt=datetime(2024, 1, 2)
)

limit_order = Order(
    symbol="600000.SH",
    side="BUY",
    qty=100,
    order_type="LIMIT",
    dt=datetime(2024, 1, 2),
    limit_price=10.1
)

print(matcher.match(market_order, bar))
print(matcher.match(limit_order, bar))
Step 7 预期输出
(True, 10.2)
(True, 10.1)
十四、Step 8：写 Broker

文件路径：

aquant/broker/broker.py

代码如下：

from aquant.broker.order import Order
from aquant.broker.fill import Fill
from aquant.broker.commission import CommissionModel
from aquant.broker.matcher import SimpleMatcher
from aquant.portfolio.portfolio import Portfolio
from aquant.data.bar import Bar


class Broker:
    """
    Broker 是“模拟券商”。

    它负责：
    - 接收订单
    - 做基础校验
    - 调用撮合器撮合
    - 生成 Fill

    它不负责：
    - 策略逻辑
    - 账户记账
    """

    def __init__(self, commission_model: CommissionModel, matcher: SimpleMatcher):
        self.commission_model = commission_model
        self.matcher = matcher
        self.active_orders: list[Order] = []

    def submit_order(self, order: Order, portfolio: Portfolio) -> None:
        """
        提交订单。

        第一阶段先做最基础校验：
        - 数量必须大于0
        - 卖出数量不能超过可卖数量
        """
        if order.qty <= 0:
            order.status = "REJECTED"
            return

        if order.side == "SELL":
            pos = portfolio.get_position(order.symbol)
            if order.qty > pos.sellable_qty:
                order.status = "REJECTED"
                return

        order.status = "SUBMITTED"
        self.active_orders.append(order)

    def match_orders(self, dt, bars: list[Bar]) -> list[Fill]:
        """
        用当前时点的行情去撮合所有待成交订单。
        """
        fills = []

        # 为了快速查找 symbol 对应的 bar，先构造映射
        bar_map = {bar.symbol: bar for bar in bars}

        remaining_orders = []

        for order in self.active_orders:
            bar = bar_map.get(order.symbol)

            # 如果当前时点没有这个标的的行情，则暂时保留订单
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
为什么 Broker 只做最基础校验

因为第一阶段我们先建立最小闭环。

后面第二阶段加入中国市场规则时，会把：

最小手数

T+1

涨跌停

停牌限制

有效价格区间

全部逐步迁移到 MarketRule。

这也是为什么第一阶段不要把 Broker 写太“重”。

Step 8：验证 Broker
from datetime import datetime
from aquant.broker.broker import Broker
from aquant.broker.order import Order
from aquant.broker.commission import CommissionModel
from aquant.broker.matcher import SimpleMatcher
from aquant.portfolio.portfolio import Portfolio
from aquant.data.bar import Bar

portfolio = Portfolio(initial_cash=100000)
broker = Broker(
    commission_model=CommissionModel(),
    matcher=SimpleMatcher()
)

order = Order(
    symbol="600000.SH",
    side="BUY",
    qty=100,
    order_type="MARKET",
    dt=datetime(2024, 1, 2)
)

broker.submit_order(order, portfolio)

bars = [
    Bar(
        dt=datetime(2024, 1, 2),
        symbol="600000.SH",
        open=10.0,
        high=10.5,
        low=9.8,
        close=10.2,
        volume=100000
    )
]

fills = broker.match_orders(datetime(2024, 1, 2), bars)
print(fills)
Step 8 预期输出

会看到一条 Fill(...) 记录，类似：

[Fill(order_id='...', symbol='600000.SH', side='BUY', qty=100, price=10.2, dt=datetime.datetime(2024, 1, 2, 0, 0), commission=0.306, tax=0.0)]
十五、Step 9：写 DataFeed

文件路径：

aquant/data/feed.py

代码如下：

from aquant.data.bar import Bar


class DataFeed:
    """
    最简单的数据推进器。

    输入格式是：
    {
        dt1: [Bar(...), Bar(...)],
        dt2: [Bar(...), Bar(...)],
    }

    它的职责只有一个：
    按时间顺序把 bar 批量吐出来。
    """

    def __init__(self, data_by_dt: dict):
        # 按时间排序，确保推进顺序正确
        self.data_by_dt = dict(sorted(data_by_dt.items(), key=lambda x: x[0]))
        self._dts = list(self.data_by_dt.keys())
        self._index = 0

    def eof(self) -> bool:
        """
        是否已经读到末尾。
        """
        return self._index >= len(self._dts)

    def next_bars(self) -> list[Bar]:
        """
        读取当前时点的一批 bars，并推进游标。
        """
        if self.eof():
            return []

        dt = self._dts[self._index]
        bars = self.data_by_dt[dt]
        self._index += 1
        return bars

    def current_dt(self):
        """
        返回最近一次读取的时间点。
        """
        if self._index == 0:
            return None
        return self._dts[self._index - 1]
为什么 DataFeed 返回的是“当前时点的一批 bars”

因为股票策略很多时候不是单标的，而是组合策略：

同一天看多只股票

排名

调仓

横截面比较

所以一开始就用“批量 bar”比用“单个 bar”更合理。

Step 9：验证 DataFeed
from datetime import datetime
from aquant.data.feed import DataFeed
from aquant.data.bar import Bar

data = {
    datetime(2024, 1, 2): [
        Bar(datetime(2024, 1, 2), "600000.SH", 10, 10.5, 9.8, 10.2, 100000)
    ],
    datetime(2024, 1, 3): [
        Bar(datetime(2024, 1, 3), "600000.SH", 10.3, 10.8, 10.1, 10.7, 120000)
    ],
}

feed = DataFeed(data)

while not feed.eof():
    bars = feed.next_bars()
    print(feed.current_dt(), bars)
Step 9 预期输出
2024-01-02 00:00:00 [Bar(...)]
2024-01-03 00:00:00 [Bar(...)]
十六、Step 10：写策略基类 Strategy

文件路径：

aquant/strategy/base.py

代码如下：

from aquant.broker.order import Order


class Strategy:
    """
    策略基类。

    子类应该重写：
    - on_start()
    - on_bars()
    - on_finish()

    Strategy 只负责产生订单，不负责记账。
    """

    def __init__(self):
        self._pending_orders: list[Order] = []

    def on_start(self):
        """
        回测开始时调用一次。
        """
        pass

    def on_bars(self, dt, bars, portfolio):
        """
        每个时点调用一次。
        子类应重写该方法来实现策略逻辑。
        """
        pass

    def on_finish(self):
        """
        回测结束时调用一次。
        """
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

    def drain_orders(self):
        """
        取出当前轮生成的所有订单，并清空缓存。
        """
        orders = self._pending_orders[:]
        self._pending_orders.clear()
        return orders
为什么策略基类设计成这样

因为策略只做一件事：

接收当前时点信息，然后生成订单意图

这样未来你写任何策略，都只是在 on_bars() 里写逻辑，不会污染别的模块。

Step 10：验证 Strategy
from datetime import datetime
from aquant.strategy.base import Strategy

class DemoStrategy(Strategy):
    def on_bars(self, dt, bars, portfolio):
        self.buy("600000.SH", 100, dt)

s = DemoStrategy()
s.on_bars(datetime(2024, 1, 2), [], None)
orders = s.drain_orders()

print(orders)
print(s.drain_orders())
Step 10 预期输出

第一次打印有订单，第二次为空：

[Order(...)]
[]

这说明 pending order 机制正常。

十七、Step 11：写回测引擎 BacktestEngine

文件路径：

aquant/core/engine.py

代码如下：

from aquant.data.feed import DataFeed
from aquant.strategy.base import Strategy
from aquant.broker.broker import Broker
from aquant.portfolio.portfolio import Portfolio


class BacktestEngine:
    """
    回测引擎。

    它是整个系统的“调度器”，负责串联：
    - DataFeed
    - Strategy
    - Broker
    - Portfolio

    但它本身不做策略逻辑、不做撮合细节、不做账户记账。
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
        """
        回测主循环。
        """
        self.strategy.on_start()

        while not self.feed.eof():
            # 1. 取当前时点所有 bar
            bars = self.feed.next_bars()
            dt = self.feed.current_dt()

            # 2. 更新账户中各持仓的最新价格（盯市）
            for bar in bars:
                self.portfolio.update_last_price(bar.symbol, bar.close)

            # 3. 让策略看到当前时点行情
            self.strategy.on_bars(dt, bars, self.portfolio)

            # 4. 取出策略这一轮生成的订单
            orders = self.strategy.drain_orders()

            # 5. 订单提交给 Broker
            for order in orders:
                self.broker.submit_order(order, self.portfolio)

            # 6. Broker 用当前行情撮合
            fills = self.broker.match_orders(dt, bars)

            # 7. 成交结果更新到 Portfolio
            for fill in fills:
                self.portfolio.on_fill(fill)

            # 8. 记录账户快照
            self.portfolio.snapshot(dt)

        self.strategy.on_finish()
        return self.portfolio
为什么 Engine 是框架核心

因为它定义了整个系统的生命周期：

市场推进

更新价格

策略观察

策略下单

Broker 撮合

Portfolio 记账

账户快照

只要这个流程对了，AQuant 的骨架就对了。

十八、Step 12：写示例策略 BuyAndHoldStrategy

文件路径：

aquant/examples/buy_and_hold.py

代码如下：

from aquant.strategy.base import Strategy


class BuyAndHoldStrategy(Strategy):
    """
    最简单的买入持有策略：

    - 第一次看到目标标的时买入
    - 后续不再重复买入
    """

    def __init__(self, target_symbol: str, qty: int):
        super().__init__()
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
十九、Step 13：写运行脚本 run_demo.py

文件路径：

run_demo.py

代码如下：

from datetime import datetime

from aquant.data.bar import Bar
from aquant.data.feed import DataFeed
from aquant.broker.commission import CommissionModel
from aquant.broker.matcher import SimpleMatcher
from aquant.broker.broker import Broker
from aquant.portfolio.portfolio import Portfolio
from aquant.core.engine import BacktestEngine
from aquant.examples.buy_and_hold import BuyAndHoldStrategy


def main():
    # 构造几天模拟数据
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
                high=11.0,
                low=10.5,
                close=10.9,
                volume=90000
            )
        ],
    }

    # 创建各模块
    feed = DataFeed(data)
    strategy = BuyAndHoldStrategy(target_symbol="600000.SH", qty=100)
    broker = Broker(
        commission_model=CommissionModel(),
        matcher=SimpleMatcher()
    )
    portfolio = Portfolio(initial_cash=100000)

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
二十、Step 13：验证整个 AQuant 最小闭环

在项目根目录运行：

python run_demo.py
Step 13 预期输出

你应该看到类似结果：

========== 回测结果 ==========
最终现金: 98979.694
最终总市值: 1090.0
最终总权益: 100069.694
持仓详情: {'600000.SH': Position(symbol='600000.SH', qty=100, sellable_qty=100, avg_cost=10.2, last_price=10.9, realized_pnl=0.0)}
净值快照:
{'dt': datetime.datetime(2024, 1, 2, 0, 0), 'cash': 98979.694, 'market_value': 1020.0, 'equity': 99999.694}
{'dt': datetime.datetime(2024, 1, 3, 0, 0), 'cash': 98979.694, 'market_value': 1070.0, 'equity': 100049.694}
{'dt': datetime.datetime(2024, 1, 4, 0, 0), 'cash': 98979.694, 'market_value': 1090.0, 'equity': 100069.694}
为什么这个输出是合理的

第一天买入：

100 股

按收盘价 10.2 成交

成交额 1020

佣金 1020 × 0.0003 = 0.306

现金 = 100000 - 1020 - 0.306 = 98979.694

后面价格涨到 10.9：

市值 = 1090

总权益 = 98979.694 + 1090 = 100069.694

这个结果说明：

数据推进正常

策略下单正常

Broker 撮合正常

Portfolio 记账正常

净值快照正常

到这里，AQuant 第一版最小闭环已经成立。

二十一、Step 14：加一个最基础 smoke test

文件路径：

tests/test_smoke.py

代码如下：

from datetime import datetime

from aquant.data.bar import Bar
from aquant.data.feed import DataFeed
from aquant.broker.commission import CommissionModel
from aquant.broker.matcher import SimpleMatcher
from aquant.broker.broker import Broker
from aquant.portfolio.portfolio import Portfolio
from aquant.core.engine import BacktestEngine
from aquant.examples.buy_and_hold import BuyAndHoldStrategy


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
    }

    feed = DataFeed(data)
    strategy = BuyAndHoldStrategy(target_symbol="600000.SH", qty=100)
    broker = Broker(
        commission_model=CommissionModel(),
        matcher=SimpleMatcher()
    )
    portfolio = Portfolio(initial_cash=100000)

    engine = BacktestEngine(feed, strategy, broker, portfolio)
    result = engine.run()

    # 基本断言：回测成功运行并持有仓位
    assert result.get_position("600000.SH").qty == 100
    assert result.total_equity() > 0
    assert len(result.history_nav) == 2
验证测试

运行：

pytest -q
预期输出
1 passed
二十二、到这里 AQuant 第一阶段已经完成什么

现在的 AQuant 已经具备这些正式能力：

规范项目结构

基础领域对象

账户持仓管理

Broker 与撮合器

数据推进器

策略基类

回测引擎

示例策略

最基础自动化测试

这已经不是“零散脚本”，而是一个真正的框架雏形。

二十三、为什么这个结构适合长期维护

因为后面你扩展时，几乎每个功能都能“原地增加”，不用大改：

要加 A 股 T+1

加 MarketRule，主要改 Broker / Portfolio 接口。

要加涨跌停

改 Matcher 和 Validator，不用动 Strategy。

要加组合调仓

在 Strategy 基类里增加 order_target_value()。

要加 Analyzer

直接新建 aquant/analyzers/。

要接实盘

新加一个 LiveBroker，不动 Portfolio。

这就是“边界设计正确”的价值。

二十四、你现在不要做的事

在这一版完成之前，不要急着加：

pandas factor engine

技术指标系统

多线程

数据库存储

回测图表系统

实盘接口

优化器

先确保这一版代码：

全都能运行

输出和预期一致

测试通过

目录结构稳定

二十五、下一步该怎么做

下一阶段，我们应该进入 AQuant Step 2：面向国内市场规则重构。

也就是加入：

MarketRule 基类

CNStockRule

T+1

买入 100 股整数倍

卖出可卖数量校验

日终结转

为未来涨跌停/停牌/ETF 规则留扩展口

这是 AQuant 真正开始“适配国内市场”的关键一步。

下一条我可以继续直接带你做 AQuant Step 2，仍然按这套方式来：

先讲为什么要改

再给目录和代码

每个类写详细注释

每一步给验证方法

给出预期输出

保证代码结构继续可维护