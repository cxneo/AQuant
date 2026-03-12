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

if __name__ == '__main__':
    from aquant.config.backtest import BacktestConfig

    cfg = BacktestConfig(
        name="sma_demo",
        initial_cash=200000,
        notes="配置对象测试"
    )

    print(cfg)