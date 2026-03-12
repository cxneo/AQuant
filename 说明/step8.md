这次我把第 8 步按“更接近 backtrader 风格”的方式重做：保留回测层和 broker 层配置，删除通用 StrategyConfig，把策略参数收回到各自策略类里，并给你一套最小重构步骤和验证方式。

已思考 18s

好，我们重做 AQuant Step 8。

这次按更合理、也更接近 backtrader 使用习惯的方式来设计：

保留 BacktestConfig

保留 BrokerConfig

删除 通用 StrategyConfig

策略参数由策略类自己定义默认值，外部实例化时覆盖传入

这一步会是一次小而正确的重构。

一、这次重做后的设计原则

先把原则定死，后面就不容易跑偏。

1. 回测运行参数归回测层

比如：

回测名称

初始资金

备注

起止时间

这些属于 BacktestConfig。

2. 交易执行参数归 Broker 层

比如：

手续费率

印花税率

最小交易单位

这些属于 BrokerConfig。

3. 策略参数归策略类自己

比如：

SmaCrossStrategy.short_window

SmaCrossStrategy.long_window

BuyAndHoldStrategy.qty

StepRebalanceStrategy.target_symbol

这些不应该放在一个通用 StrategyConfig 里。

二、这一步要做什么

这次 Step 8 我们做 6 件事：

保留 BacktestConfig

保留 BrokerConfig

删除 StrategyConfig

修改所有策略类，让它们自己定义参数和默认值

修改 demo，不再使用通用 StrategyConfig

更新测试

三、先明确要删什么

我们要删除这个文件：

aquant/config/strategy.py

如果你已经写了它，这一步直接删掉。

Step 8.1：删除 StrategyConfig
rm AQuant/aquant/config/strategy.py

如果你暂时不想删文件，也可以先不用它，但我建议直接删，避免后面混淆。

四、保留 BacktestConfig

文件路径：

aquant/config/backtest.py

代码如下：

from dataclasses import dataclass
from typing import Optional


@dataclass
class BacktestConfig:
    """
    回测配置对象。

    负责管理一次回测运行的通用参数。

    字段说明：
    - name: 回测名称
    - initial_cash: 初始资金
    - start_dt: 回测开始时间（当前版本可选）
    - end_dt: 回测结束时间（当前版本可选）
    - notes: 备注信息
    """
    name: str = "AQuant Backtest"
    initial_cash: float = 100000.0
    start_dt: Optional[str] = None
    end_dt: Optional[str] = None
    notes: str = ""
为什么这个可以保留

因为它描述的是一次回测运行本身，不是某个具体策略。

所以它是框架级公共配置，保留完全合理。

Step 8.2：验证 BacktestConfig
from aquant.config.backtest import BacktestConfig

cfg = BacktestConfig(
    name="sma_demo",
    initial_cash=200000,
    notes="配置对象测试"
)

print(cfg)
预期输出
BacktestConfig(name='sma_demo', initial_cash=200000, start_dt=None, end_dt=None, notes='配置对象测试')
五、保留 BrokerConfig

文件路径：

aquant/config/broker.py

代码如下：

from dataclasses import dataclass


@dataclass
class BrokerConfig:
    """
    Broker / 交易执行层配置。

    字段说明：
    - commission_rate: 手续费率
    - tax_rate: 卖出印花税率
    - lot_size: 最小交易单位
    """
    commission_rate: float = 0.0003
    tax_rate: float = 0.001
    lot_size: int = 100
为什么这个也应该保留

因为这类参数属于交易执行公共规则，不是某个策略私有参数。

这和 backtrader 里 broker 层配置的思路是一致的。

Step 8.3：验证 BrokerConfig
from aquant.config.broker import BrokerConfig

cfg = BrokerConfig(
    commission_rate=0.0002,
    tax_rate=0.001,
    lot_size=100
)

print(cfg)
预期输出
BrokerConfig(commission_rate=0.0002, tax_rate=0.001, lot_size=100)
六、让 CommissionModel 继续使用 BrokerConfig

这个设计不用推翻，保留即可。

文件路径：

aquant/broker/commission.py

代码如下：

from aquant.config.broker import BrokerConfig


class CommissionModel:
    """
    费用模型。

    通过 BrokerConfig 驱动：
    - 佣金：成交额 * commission_rate
    - 印花税：卖出时成交额 * tax_rate
    """

    def __init__(self, config: BrokerConfig):
        self.config = config

    def calc(self, side: str, price: float, qty: int) -> tuple[float, float]:
        """
        计算手续费和税费。

        返回：
        - commission: 手续费
        - tax: 税费
        """
        turnover = price * qty
        commission = turnover * self.config.commission_rate
        tax = turnover * self.config.tax_rate if side == "SELL" else 0.0
        return commission, tax
Step 8.4：验证 CommissionModel
from aquant.broker.commission import CommissionModel
from aquant.config.broker import BrokerConfig

broker_cfg = BrokerConfig(
    commission_rate=0.0002,
    tax_rate=0.001
)

cm = CommissionModel(config=broker_cfg)

print(cm.calc("BUY", 10.0, 100))
print(cm.calc("SELL", 10.0, 100))
预期输出
(0.2, 0.0)
(0.2, 1.0)
七、修改 Strategy 基类：保留 lot_size，但不再依赖通用 StrategyConfig

文件路径：

aquant/strategy/base.py

代码如下：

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
    - lot_size 作为执行层相关参数，由外部传入
    """

    def __init__(self, context: Context, lot_size: int = 100):
        self.context = context
        self.lot_size = lot_size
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

    def _round_down_to_lot(self, qty: int, lot_size: int | None = None) -> int:
        """
        将数量按最小交易单位向下取整。
        """
        actual_lot_size = lot_size if lot_size is not None else self.lot_size

        if qty <= 0:
            return 0
        return (qty // actual_lot_size) * actual_lot_size

    def order_target_value(self, symbol: str, target_value: float, price: float, dt) -> None:
        """
        将某个标的调整到目标市值。
        """
        if price <= 0:
            return

        portfolio = self.context.portfolio
        pos = portfolio.get_position(symbol)

        current_value = pos.qty * price
        diff_value = target_value - current_value

        if diff_value > 0:
            raw_qty = int(diff_value / price)
            buy_qty = self._round_down_to_lot(raw_qty)

            if buy_qty > 0:
                self.buy(symbol=symbol, qty=buy_qty, dt=dt)

        elif diff_value < 0:
            raw_qty = int(abs(diff_value) / price)
            sell_qty = min(raw_qty, pos.sellable_qty)

            if sell_qty > 0:
                self.sell(symbol=symbol, qty=sell_qty, dt=dt)

    def order_target_percent(self, symbol: str, target_percent: float, price: float, dt) -> None:
        """
        将某个标的调整到目标仓位比例。
        """
        portfolio = self.context.portfolio
        total_equity = portfolio.total_equity()
        target_value = total_equity * target_percent
        self.order_target_value(symbol=symbol, target_value=target_value, price=price, dt=dt)

    def rebalance(self, targets: dict[str, float], price_map: dict[str, float], dt) -> None:
        """
        按目标仓位比例对多个标的进行调仓。
        """
        portfolio = self.context.portfolio

        current_symbols = list(portfolio.positions.keys())
        for symbol in current_symbols:
            if symbol not in targets and symbol in price_map:
                self.order_target_percent(symbol, 0.0, price_map[symbol], dt)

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
这里的关键点

注意这里我们只保留一个：

lot_size

它不是“策略私有逻辑参数”，而是策略在生成订单时需要知道的执行层约束参数。

这个从外部注入是合理的。

八、重构策略类：参数回归策略自身

现在开始把每个策略改成：

自己定义默认参数

外部实例化时覆盖传入

这就是更接近 backtrader 的方式。

Step 8.5：修改 aquant/examples/sma_cross.py
from aquant.strategy.base import Strategy


class SmaCrossStrategy(Strategy):
    """
    最简单的均线策略：

    - 短均线上穿长均线：买入
    - 短均线下穿长均线：卖出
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
        history = self.context.history(self.target_symbol, self.long_window)

        if len(history) < self.long_window:
            return

        closes = [bar.close for bar in history]

        short_ma = sum(closes[-self.short_window:]) / self.short_window
        long_ma = sum(closes[-self.long_window:]) / self.long_window

        pos = portfolio.get_position(self.target_symbol)

        if short_ma > long_ma and pos.qty == 0:
            self.buy(symbol=self.target_symbol, qty=100, dt=dt)

        elif short_ma < long_ma and pos.sellable_qty > 0:
            self.sell(symbol=self.target_symbol, qty=pos.sellable_qty, dt=dt)
Step 8.6：修改 aquant/examples/buy_and_hold.py
from aquant.strategy.base import Strategy


class BuyAndHoldStrategy(Strategy):
    """
    最简单的买入持有策略：
    第一次看到目标标的时买入，后续不再重复买。
    """

    def __init__(self, context, target_symbol: str, qty: int, lot_size: int = 100):
        super().__init__(context=context, lot_size=lot_size)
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
Step 8.7：修改 aquant/examples/rebalance_strategy.py
from aquant.strategy.base import Strategy


class StepRebalanceStrategy(Strategy):
    """
    一个用于验证 order_target_percent / rebalance 的示例策略。

    行为：
    - 第1次运行：调到 50% 仓位
    - 第2次运行：调到 80% 仓位
    - 第3次运行：调到 0% 仓位（尝试清仓）
    """

    def __init__(self, context, target_symbol: str, lot_size: int = 100):
        super().__init__(context=context, lot_size=lot_size)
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
九、修改 demo：不再使用 StrategyConfig

我们选 run_sma_demo.py 来做示范。

Step 8.8：修改 run_sma_demo.py

把文件替换成下面版本：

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
from aquant.analyzers.returns import ReturnsAnalyzer
from aquant.analyzers.drawdown import DrawdownAnalyzer
from aquant.analyzers.trades import TradeStatsAnalyzer
from aquant.config.backtest import BacktestConfig
from aquant.config.broker import BrokerConfig


def main():
    # 1. 配置对象
    backtest_cfg = BacktestConfig(
        name="sma_demo",
        initial_cash=100000,
        notes="SMA 示例"
    )

    broker_cfg = BrokerConfig(
        commission_rate=0.0003,
        tax_rate=0.001,
        lot_size=100
    )

    # 2. 数据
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

    # 3. 核心对象
    rule = CNStockRule()
    portfolio = Portfolio(initial_cash=backtest_cfg.initial_cash, market_rule=rule)
    context = Context(portfolio=portfolio)

    feed = DataFeed(data)
    strategy = SmaCrossStrategy(
        context=context,
        target_symbol="600000.SH",
        short_window=3,
        long_window=5,
        lot_size=broker_cfg.lot_size,
    )

    matcher = SimpleMatcher(market_rule=rule)
    validator = OrderValidator(market_rule=rule)
    commission_model = CommissionModel(config=broker_cfg)

    broker = Broker(
        commission_model=commission_model,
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

    print("========== 回测配置 ==========")
    print(backtest_cfg)
    print(broker_cfg)

    print("\n========== 回测摘要 ==========")
    print(result.summary())

    print("\n========== Analyzer 结果 ==========")
    for name, value in result.analysis.items():
        print(name, "=>", value)


if __name__ == "__main__":
    main()
这里你要注意的设计变化

原来是：

strategy_cfg = StrategyConfig(...)
strategy = SmaCrossStrategy(... strategy_cfg.xxx ...)

现在是：

strategy = SmaCrossStrategy(
    context=context,
    target_symbol="600000.SH",
    short_window=3,
    long_window=5,
    lot_size=broker_cfg.lot_size,
)

这就是更接近 backtrader 的风格。

十、更新测试：去掉 StrategyConfig
Step 8.9：修改 tests/test_config_objects.py

把文件替换成下面版本：

from aquant.config.backtest import BacktestConfig
from aquant.config.broker import BrokerConfig
from aquant.broker.commission import CommissionModel


def test_backtest_config():
    cfg = BacktestConfig(name="demo", initial_cash=200000, notes="test")
    assert cfg.name == "demo"
    assert cfg.initial_cash == 200000
    assert cfg.notes == "test"


def test_broker_config():
    cfg = BrokerConfig(commission_rate=0.0002, tax_rate=0.001, lot_size=100)
    assert cfg.commission_rate == 0.0002
    assert cfg.tax_rate == 0.001
    assert cfg.lot_size == 100


def test_commission_model_with_config():
    broker_cfg = BrokerConfig(commission_rate=0.0002, tax_rate=0.001)
    model = CommissionModel(config=broker_cfg)

    buy_commission, buy_tax = model.calc("BUY", 10.0, 100)
    sell_commission, sell_tax = model.calc("SELL", 10.0, 100)

    assert buy_commission == 0.2
    assert buy_tax == 0.0
    assert sell_commission == 0.2
    assert sell_tax == 1.0
十一、增加一个测试：策略参数由策略类定义、外部覆盖
Step 8.10：新建 tests/test_strategy_params_style.py
from aquant.core.context import Context
from aquant.portfolio.portfolio import Portfolio
from aquant.examples.sma_cross import SmaCrossStrategy


def test_strategy_should_define_its_own_params():
    portfolio = Portfolio(initial_cash=100000)
    context = Context(portfolio=portfolio)

    strategy = SmaCrossStrategy(
        context=context,
        target_symbol="600000.SH",
        short_window=5,
        long_window=20,
        lot_size=100,
    )

    assert strategy.target_symbol == "600000.SH"
    assert strategy.short_window == 5
    assert strategy.long_window == 20
    assert strategy.lot_size == 100
Step 8.10：运行测试
pytest -q
预期输出

你应该看到全部测试通过，例如：

23 passed

具体数量取决于你前面已有多少测试，但这里新增的测试必须通过。

十二、手动运行验证

建议你至少运行：

python run_sma_demo.py
python run_rebalance_demo.py
python run_demo.py
python run_t1_demo.py
你应该重点看什么
run_sma_demo.py

不再出现 StrategyConfig

策略参数直接在策略实例化时传入

回测能正常跑完

其他 demo

即使还没全部迁移到“参数自定义风格”，至少不能被这次重构破坏

十三、这次重做 Step 8 后，AQuant 的参数设计就更合理了

现在的边界是：

框架公共配置

BacktestConfig

BrokerConfig

策略私有参数

由策略类自己定义

默认值写在策略类构造函数里

外部可以覆盖传入

这个设计比“通用 StrategyConfig”明显更稳。

十四、为什么这个方案更适合长期维护

因为以后策略越来越多时：

每个策略参数各自清晰

不会有一个不断膨胀的 StrategyConfig

外部调用方式仍然统一

更像 backtrader，也更符合使用直觉

十五、这一步你现在应该确认的内容

请你确认这几件事：

aquant/config/strategy.py 是否已经删除

BacktestConfig 和 BrokerConfig 是否保留

策略类是否已经自己定义参数

demo 是否已经不再依赖通用 StrategyConfig

测试是否全部通过

只要这些都 OK，这次重做后的 Step 8 就完成了。

十六、下一步最自然的方向

接下来最值得做的，就是 AQuant Step 9：数据访问层（DataPortal / DataView）。

这一步正好回应你前面提的那个关键点：

策略需要什么输入，就配置什么数据，然后策略里面去拿

Step 9 里我们会正式把这层做出来，让 AQuant 开始支持：

context.data.current("600000.SH", "close")
context.data.history("600000.SH", "close", 20)
context.data.current("600000.SH", "market_cap")

这样策略输入层和交易状态层就会彻底分开。