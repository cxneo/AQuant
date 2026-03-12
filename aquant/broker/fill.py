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

if __name__ == '__main__':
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