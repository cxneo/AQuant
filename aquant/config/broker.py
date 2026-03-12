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

if __name__ == "__main__":
    from aquant.config.broker import BrokerConfig

    cfg = BrokerConfig(
        commission_rate=0.0002,
        tax_rate=0.001,
        lot_size=100
    )

    print(cfg)