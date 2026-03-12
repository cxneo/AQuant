class CommissionModel:
    """
    费用模型。

    当前第一阶段使用一个非常简单的费用模型：
    - 佣金：成交额 * 0.0003
    - 印花税：卖出时成交额 * 0.001
    """

    def calc(self, side: str, price: float, qty: int) -> tuple[float, float]:
        """
        计算手续费和税费。

        返回：
        - commission: 手续费
        - tax: 税费
        """
        turnover = price * qty
        commission = turnover * 0.0003
        tax = turnover * 0.001 if side == "SELL" else 0.0
        return commission, tax

if __name__ == "__main__":
    from aquant.broker.commission import CommissionModel

    cm = CommissionModel()

    print(cm.calc("BUY", 10.0, 100))
    print(cm.calc("SELL", 10.0, 100))