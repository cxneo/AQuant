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

if __name__ == "__main__":
    from aquant.broker.commission import CommissionModel
    from aquant.config.broker import BrokerConfig

    broker_cfg = BrokerConfig(
        commission_rate=0.0002,
        tax_rate=0.001
    )

    cm = CommissionModel(config=broker_cfg)

    print(cm.calc("BUY", 10.0, 100))
    print(cm.calc("SELL", 10.0, 100))