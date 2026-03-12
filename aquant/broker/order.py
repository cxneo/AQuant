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

if __name__ == "__main__":
    order = Order(
        symbol="600000.SH",
        side="BUY",
        qty=100,
        order_type="MARKET",
        dt=datetime(2024, 1, 2)
    )

    print(order)
    print(order.order_id)