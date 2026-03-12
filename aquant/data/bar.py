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
        - 国内市场很多规则都不是基于当前 close，而是基于“昨收”
        - 如果数据模型里没有这个字段，后面很多功能都只能“近似”。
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

if __name__ == "__main__":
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