这一阶段我们做 AQuant Step 3：

把“订单校验”和“订单撮合”进一步拆开，让框架更接近真实交易系统。

这一轮做完，你会得到这些收益：

Broker 继续瘦身

MarketRule 继续只管规则

新增 OrderValidator，专门负责“这单能不能报”

Matcher 继续专门负责“这单能不能成”

初步支持：

停牌不可成交

涨跌停边界判断

限价单合理校验

为后续扩展：

一字板

封板买不到/卖不掉

部分成交

更复杂的成交率模型

打下结构基础。

一、先讲清楚：为什么还要再拆一层

你现在的结构已经比一开始好很多了：

Strategy 只发单

Broker 调规则

Portfolio 记账

Rule 管 T+1

但目前还有一个可以继续优化的点：

现在 Broker.submit_order() 里直接调用 market_rule.validate_order()。

这虽然可以工作，但长期看还不够细。

因为“订单是否合法”其实会分成两类：

第一类：静态校验

这些校验属于“报单时就能知道”的事情，比如：

数量是否大于 0

买入数量是否是 100 股整数倍

卖出数量是否超过可卖数量

限价单价格是否为空

限价是否为正数

这些属于 Order Validation。

第二类：动态成交判断

这些不是“能不能报”，而是“报了以后这根 bar 能不能成”的问题，比如：

当前停牌，不成交

限价不在价格区间内，不成交

涨停买单，不一定成交

跌停卖单，不一定成交

这些属于 Matching / Fill Logic。

为什么一定要把它们分开

因为：

校验器回答的是：

“这张订单是否是合法订单？”

撮合器回答的是：

“合法订单，在当前市场状态下能否成交？”

这两个问题不一样。

如果把它们混在一起，后面你会遇到这些混乱：

某些不该报的单被送去撮合

某些合法但暂时不能成交的单被错误 reject

一字板、涨跌停、停牌逻辑越来越难维护

所以这一步一定值得做。

二、这一步完成后的结构变化

目前 broker/ 下我们会新增一个文件：

aquant/
├── broker/
│   ├── validator.py

同时我们会稍微升级：

rules/base.py

rules/cn_stock.py

broker/matcher.py

broker/broker.py

三、Step 3.0：创建 validator.py
touch AQuant/aquant/broker/validator.py
四、先升级 Rule：增加涨跌停价格区间接口

如果我们后面要支持“涨跌停价格判断”，那 Rule 层应该能回答一个问题：

某只标的在某个 bar 上，它的涨跌停价格是多少？

虽然真实中国市场里这里会更复杂：

普通主板 10%

ST 5%

创业板 20%

科创板 20%

新股上市前几天可能无限制

但第一版我们先做一个简化版接口，默认只用 10%。

这样结构先立住，后面规则再扩。

Step 3.1：修改 aquant/rules/base.py

把文件替换成下面版本：

from aquant.broker.order import Order
from aquant.portfolio.portfolio import Portfolio
from aquant.portfolio.position import Position
from aquant.data.bar import Bar


class MarketRule:
    """
    市场规则基类。

    职责：
    - 定义订单合法性规则
    - 定义买入成交后的账户状态变化
    - 定义日终结转逻辑
    - 定义价格限制规则（例如涨跌停）

    这样未来不同市场/品种都可以通过继承来扩展。
    """

    def validate_order(self, order: Order, portfolio: Portfolio) -> tuple[bool, str]:
        """
        校验订单是否合法。
        基类默认只检查数量 > 0。
        """
        if order.qty <= 0:
            return False, "委托数量必须大于0"
        return True, ""

    def on_buy_fill(self, position: Position, fill_qty: int) -> None:
        """
        买入成交后，如何处理 sellable_qty / today_buy_qty。
        基类默认 T+0。
        """
        position.sellable_qty += fill_qty

    def on_end_of_day(self, portfolio: Portfolio) -> None:
        """
        日终结转逻辑。
        基类默认不做任何处理。
        """
        pass

    def get_price_limits(self, bar: Bar) -> tuple[float | None, float | None]:
        """
        返回当前 bar 对应的跌停价、涨停价。

        返回格式：
        - (down_limit, up_limit)

        如果某市场/品种/日期没有涨跌停限制，可以返回 (None, None)。

        基类默认：无涨跌停限制。
        """
        return None, None
为什么 get_price_limits() 放在 Rule 里

因为“涨跌停是多少”本质上是市场规则，不是撮合器逻辑。

撮合器只应该问：

当前市场规则给出的价格边界是什么？

而不是自己决定“今天涨停是多少”。

五、升级 CNStockRule：加入简化涨跌停接口

我们先做一个简化版本：

默认以前收盘价为基准

跌停 = close * 0.9

涨停 = close * 1.1

严格来说真实应基于前收，不应直接用当前 bar.close。
但因为我们当前 Bar 里还没有 prev_close 字段，先用一个架构占位版本，下一阶段再升级数据模型。

重点是先把接口和结构打通。

Step 3.2：修改 aquant/rules/cn_stock.py

替换成下面版本：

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
    6. 提供简化版涨跌停价格接口（默认按 10%）

    注意：
    当前涨跌停价格仅作为框架结构演示，
    后续会引入 prev_close、板块、ST 等更精确规则。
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

        # 限价单必须给出正数价格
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
        简化处理：
        默认按当前 close 的 ±10% 近似涨跌停边界。

        注意：
        这里只是让结构先成立。
        后续我们会把 Bar 扩展出 prev_close，
        然后改成基于 prev_close 计算。
        """
        down_limit = round(bar.close * 0.9, 2)
        up_limit = round(bar.close * 1.1, 2)
        return down_limit, up_limit
这里最关键的一点

虽然当前涨跌停计算还不“交易所级精确”，
但它已经完成了一件更重要的事：

让 AQuant 形成了“规则提供边界，撮合器消费边界”的架构关系

这比第一天就追求最精确计算更重要。

六、写 OrderValidator

文件路径：

aquant/broker/validator.py

代码如下：

from aquant.broker.order import Order
from aquant.portfolio.portfolio import Portfolio
from aquant.rules.base import MarketRule


class OrderValidator:
    """
    订单校验器。

    它的职责是：
    - 在订单进入 Broker 待成交队列之前，先做合法性检查
    - 把“能不能报单”与“能不能成交”分离

    它不负责：
    - 撮合
    - 记账
    - 生成 Fill

    设计上，它主要是对 MarketRule.validate_order() 的进一步封装。
    后续你也可以把更通用的校验逻辑放进这里。
    """

    def __init__(self, market_rule: MarketRule):
        self.market_rule = market_rule

    def validate(self, order: Order, portfolio: Portfolio) -> tuple[bool, str]:
        """
        校验订单是否合法。
        """
        return self.market_rule.validate_order(order, portfolio)
为什么还要单独封装一层 OrderValidator

看起来它现在只是简单转发了一下，但长期非常值。

因为后面你可以逐步把通用逻辑往这里放：

重复订单检查

单日最大下单次数

最小成交额约束

黑名单标的拦截

风控额度检查

这样 MarketRule 专注“市场规则”，OrderValidator 专注“订单进入交易系统前的过滤”。

七、升级 Matcher：让它理解价格边界

之前的 SimpleMatcher 只知道：

停牌不成交

市价按 close 成交

限价落在 low-high 内就成交

现在我们要让它再懂一点点中国市场语义：

如果价格触及涨停/跌停边界，要能做最基础限制判断

市价单遇到涨停买/跌停卖的场景，要先做保守处理

限价单落在非法价格边界之外时，不成交

注意：
这里仍然不是“最真实的 A 股撮合”，而是“更清晰、更安全的结构升级”。

Step 3.3：修改 aquant/broker/matcher.py

替换成下面版本：

from aquant.broker.order import Order
from aquant.data.bar import Bar
from aquant.rules.base import MarketRule


class SimpleMatcher:
    """
    最简单但结构更合理的撮合器。

    当前行为：
    1. 停牌不成交
    2. 支持从 MarketRule 获取价格边界（例如涨跌停）
    3. 市价单默认按 close 成交
    4. 限价单若价格落在 [low, high] 区间内，则成交
    5. 若限价超出涨跌停边界，则不成交
    6. 若当前 close 已在涨停/跌停位置，对市价单做保守处理：
       - 涨停时，买单不成交
       - 跌停时，卖单不成交

    这是一个“结构先行”的版本，
    后续可以继续扩展：
    - 一字板
    - 部分成交
    - 成交率模型
    - 更真实的盘口规则
    """

    def __init__(self, market_rule: MarketRule):
        self.market_rule = market_rule

    def match(self, order: Order, bar: Bar) -> tuple[bool, float]:
        """
        尝试撮合订单。

        返回：
        - matched: 是否成交
        - price: 成交价，未成交时返回 0.0
        """
        # 1. 停牌时不成交
        if bar.paused:
            return False, 0.0

        down_limit, up_limit = self.market_rule.get_price_limits(bar)

        # 2. 如果当前 close 已触及涨停，保守处理：买单不成交
        if up_limit is not None and bar.close >= up_limit and order.side == "BUY":
            return False, 0.0

        # 3. 如果当前 close 已触及跌停，保守处理：卖单不成交
        if down_limit is not None and bar.close <= down_limit and order.side == "SELL":
            return False, 0.0

        # 4. 市价单：按当前 close 成交
        if order.order_type == "MARKET":
            return True, bar.close

        # 5. 限价单
        if order.order_type == "LIMIT":
            if order.limit_price is None:
                return False, 0.0

            # 若超出涨跌停边界，直接不成交
            if down_limit is not None and order.limit_price < down_limit:
                return False, 0.0
            if up_limit is not None and order.limit_price > up_limit:
                return False, 0.0

            # 如果限价落在当根bar的价格区间内，则成交
            if bar.low <= order.limit_price <= bar.high:
                return True, order.limit_price

        return False, 0.0
这一版 Matcher 的核心意义

不是“已经足够拟真”，而是它第一次把三件事明确分开了：

Rule 提供市场边界

Validator 判断订单是否合法

Matcher 决定当前市场里是否成交

这是以后继续演进的关键。

Step 3.3：验证 Matcher
from datetime import datetime
from aquant.broker.order import Order
from aquant.data.bar import Bar
from aquant.rules.cn_stock import CNStockRule
from aquant.broker.matcher import SimpleMatcher

rule = CNStockRule()
matcher = SimpleMatcher(market_rule=rule)

bar = Bar(
    dt=datetime(2024, 1, 2),
    symbol="600000.SH",
    open=10.0,
    high=10.5,
    low=9.8,
    close=10.0,
    volume=100000
)

limit_order = Order(
    symbol="600000.SH",
    side="BUY",
    qty=100,
    order_type="LIMIT",
    dt=datetime(2024, 1, 2),
    limit_price=10.2
)

print(matcher.match(limit_order, bar))
预期输出
(True, 10.2)
八、升级 Broker：接入 OrderValidator

之前 Broker 直接拿 Rule 去校验。
现在改成：

Broker 调 Validator

Validator 再调 Rule

这让结构更清晰。

Step 3.4：修改 aquant/broker/broker.py

替换成下面版本：

from aquant.broker.order import Order
from aquant.broker.fill import Fill
from aquant.broker.commission import CommissionModel
from aquant.broker.matcher import SimpleMatcher
from aquant.broker.validator import OrderValidator
from aquant.portfolio.portfolio import Portfolio
from aquant.data.bar import Bar


class Broker:
    """
    Broker 是模拟券商。

    它负责：
    - 接收订单
    - 通过 OrderValidator 校验订单
    - 通过 Matcher 撮合
    - 生成 Fill
    - 调用日终结转

    Broker 本身不定义市场规则细节。
    """

    def __init__(
        self,
        commission_model: CommissionModel,
        matcher: SimpleMatcher,
        validator: OrderValidator
    ):
        self.commission_model = commission_model
        self.matcher = matcher
        self.validator = validator
        self.active_orders: list[Order] = []

    def submit_order(self, order: Order, portfolio: Portfolio) -> None:
        """
        提交订单，先交给 Validator 校验。
        """
        valid, reason = self.validator.validate(order, portfolio)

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
                # 合法但当前未成交的订单继续保留
                remaining_orders.append(order)

        self.active_orders = remaining_orders
        return fills

    def end_of_day(self, portfolio: Portfolio) -> None:
        """
        日终结转交给市场规则处理。
        """
        self.validator.market_rule.on_end_of_day(portfolio)
为什么 Broker.end_of_day() 通过 validator.market_rule 调规则

因为当前结构里：

validator 持有 market_rule

matcher 也持有 market_rule

这样 Broker 不需要额外再持有一份规则引用，避免重复。

当然，将来你也可以改成显式注入 market_rule 给 Broker，这都可以。
当前版本这样写最简洁。

九、更新运行脚本

因为 Broker 和 Matcher 构造函数变了，示例脚本都要更新。

Step 3.5：修改 run_demo.py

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

    rule = CNStockRule()

    feed = DataFeed(data)
    strategy = BuyAndHoldStrategy(target_symbol="600000.SH", qty=100)

    matcher = SimpleMatcher(market_rule=rule)
    validator = OrderValidator(market_rule=rule)

    broker = Broker(
        commission_model=CommissionModel(),
        matcher=matcher,
        validator=validator
    )
    portfolio = Portfolio(initial_cash=100000, market_rule=rule)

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
Step 3.6：修改 run_t1_demo.py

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

    matcher = SimpleMatcher(market_rule=rule)
    validator = OrderValidator(market_rule=rule)

    broker = Broker(
        commission_model=CommissionModel(),
        matcher=matcher,
        validator=validator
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
十、给 Matcher 增加专门测试

这一轮最值得立刻补的测试，是：

停牌不成交

限价超出区间不成交

合法限价能成交

非法限价被 Validator 拒绝

Step 3.7：新建 tests/test_matcher_and_validator.py
from datetime import datetime

from aquant.broker.order import Order
from aquant.broker.matcher import SimpleMatcher
from aquant.broker.validator import OrderValidator
from aquant.data.bar import Bar
from aquant.rules.cn_stock import CNStockRule
from aquant.portfolio.portfolio import Portfolio


def test_limit_order_should_match_when_price_in_bar_range():
    rule = CNStockRule()
    matcher = SimpleMatcher(market_rule=rule)

    bar = Bar(
        dt=datetime(2024, 1, 2),
        symbol="600000.SH",
        open=10.0,
        high=10.5,
        low=9.8,
        close=10.0,
        volume=100000
    )

    order = Order(
        symbol="600000.SH",
        side="BUY",
        qty=100,
        order_type="LIMIT",
        dt=datetime(2024, 1, 2),
        limit_price=10.2
    )

    matched, price = matcher.match(order, bar)
    assert matched is True
    assert price == 10.2


def test_limit_order_should_not_match_when_price_outside_bar_range():
    rule = CNStockRule()
    matcher = SimpleMatcher(market_rule=rule)

    bar = Bar(
        dt=datetime(2024, 1, 2),
        symbol="600000.SH",
        open=10.0,
        high=10.5,
        low=9.8,
        close=10.0,
        volume=100000
    )

    order = Order(
        symbol="600000.SH",
        side="BUY",
        qty=100,
        order_type="LIMIT",
        dt=datetime(2024, 1, 2),
        limit_price=10.8
    )

    matched, price = matcher.match(order, bar)
    assert matched is False
    assert price == 0.0


def test_paused_bar_should_not_match_any_order():
    rule = CNStockRule()
    matcher = SimpleMatcher(market_rule=rule)

    bar = Bar(
        dt=datetime(2024, 1, 2),
        symbol="600000.SH",
        open=10.0,
        high=10.5,
        low=9.8,
        close=10.0,
        volume=100000,
        paused=True
    )

    order = Order(
        symbol="600000.SH",
        side="BUY",
        qty=100,
        order_type="MARKET",
        dt=datetime(2024, 1, 2)
    )

    matched, price = matcher.match(order, bar)
    assert matched is False
    assert price == 0.0


def test_validator_should_reject_invalid_lot_size():
    rule = CNStockRule()
    validator = OrderValidator(market_rule=rule)
    portfolio = Portfolio(initial_cash=100000, market_rule=rule)

    order = Order(
        symbol="600000.SH",
        side="BUY",
        qty=150,
        order_type="MARKET",
        dt=datetime(2024, 1, 2)
    )

    valid, reason = validator.validate(order, portfolio)
    assert valid is False
    assert "100股整数倍" in reason


def test_validator_should_reject_limit_order_without_price():
    rule = CNStockRule()
    validator = OrderValidator(market_rule=rule)
    portfolio = Portfolio(initial_cash=100000, market_rule=rule)

    order = Order(
        symbol="600000.SH",
        side="BUY",
        qty=100,
        order_type="LIMIT",
        dt=datetime(2024, 1, 2),
        limit_price=None
    )

    valid, reason = validator.validate(order, portfolio)
    assert valid is False
    assert "limit_price" in reason
Step 3.7：运行测试
pytest -q
预期输出

你应该能看到类似：

8 passed

具体数量取决于你前面已有多少测试，但这些新测试应该全部通过。

十一、再做一个手动运行检查

现在分别运行：

python run_demo.py
python run_t1_demo.py
你应该重点观察什么
run_demo.py

买入成功

T+1 不影响买入持有策略

最终仍持仓

run_t1_demo.py

第一天买入

第二天卖出

最终仓位归零

现金高于初始值（若卖价高于买价）

如果这两个都正常，说明 Step 3 改造是稳定的。

十二、这一轮最重要的结构成果

你现在的 AQuant，核心链路已经很像一个真正的交易框架了。

现在的职责边界
Strategy

只负责发订单意图。

OrderValidator

只负责报单合法性校验。

MarketRule

只定义市场规则。

Matcher

只负责当前 bar 下的成交判断。

Broker

只做订单流转与 Fill 生成。

Portfolio

只做账和持仓状态更新。

Engine

只做生命周期编排。

这就是长期可维护架构的基本盘。

十三、当前版本还刻意“没做满”的地方

你会注意到，我这一轮虽然加入了涨跌停边界接口，但没有把它做得特别真实。

这是故意的。

因为现在还有两个更重要的前置问题没解决：

1. Bar 里没有 prev_close

真实涨跌停要基于昨收，而不是当前 close。

2. 中国市场规则需要区分品种和板块

比如：

主板

创业板

科创板

ST

ETF

所以当前这版涨跌停只是架构占位实现。

十四、这一步为什么仍然非常有价值

因为即使涨跌停数值现在还是简化版，
你已经完成了更关键的结构设计：

Rule 提供边界

Matcher 消费边界

Validator 做报单校验

Broker 不写死规则

只要结构对了，下一步升级精度会非常自然。

十五、你现在应该自己做的代码检查

我建议你对照检查这几件事：

broker.py 里是否已经没有直接写市场规则判断

validator.py 是否已经成为 Broker 的前置入口

matcher.py 是否已经通过 market_rule.get_price_limits() 获取边界

rules/base.py 是否已经有 get_price_limits()

CNStockRule 是否已经处理了 LIMIT 单价格合法性

所有 demo 是否都已经更新到新的 Broker 构造方式

这几条都成立，说明 Step 3 结构升级完成。

十六、下一步最值得做什么

接下来最值得做的，不是马上上指标系统，而是继续把 数据模型补强。

因为你现在已经明显碰到一个限制了：

真实涨跌停需要 prev_close，而我们当前 Bar 还没有这个字段

所以下一阶段最合理的是：

AQuant Step 4：数据模型升级与 Context 引入

具体做：

给 Bar 增加 prev_close

给 Bar 增加更多扩展字段预留

升级 CNStockRule.get_price_limits()，改成基于 prev_close

引入 Context

支持策略读取历史窗口

为后面写均线、动量、调仓接口打基础

这是从“交易框架骨架”迈向“可写真实策略”的关键一步。

下一条我继续直接带你做 AQuant Step 4。