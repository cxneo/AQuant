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
        volume=100000
    )

    print(bar)