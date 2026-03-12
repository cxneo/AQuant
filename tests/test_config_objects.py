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