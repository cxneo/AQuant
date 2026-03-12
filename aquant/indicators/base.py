class Indicator:
    """
    指标基类。

    设计目标：
    - 统一指标接口
    - 后续所有指标都继承它
    - 当前指标默认是“按需计算”，不做复杂缓存图谱
    """

    def __getitem__(self, idx: int):
        raise NotImplementedError

    def get(self, size: int) -> list:
        raise NotImplementedError


class LineIndicator(Indicator):
    """
    面向“时间序列线”的指标基类。

    说明：
    - 它依赖一个输入 line，例如 d.close
    - 它支持 [0] / [-1] / get(n) 访问
    - 它定义了计算窗口值的通用逻辑
    """

    def __init__(self, line, period: int):
        self.line = line
        self.period = period

    def _calculate_at_offset(self, offset: int):
        """
        计算某个相对位置的指标值。

        约定：
        - offset = 0 表示当前
        - offset = -1 表示前一根
        - offset = -2 表示前两根

        子类必须实现。
        """
        raise NotImplementedError

    def __getitem__(self, idx: int):
        """
        支持 indicator[0], indicator[-1], indicator[-2]
        """
        if idx > 0:
            raise IndexError("Positive index is not supported for Indicator. Use 0 or negative indices.")
        return self._calculate_at_offset(idx)

    def get(self, size: int) -> list:
        """
        获取最近 size 个指标值，按时间从旧到新返回。
        """
        if size <= 0:
            return []

        values = []
        # 例如 size=3 => offsets [-2, -1, 0]
        for offset in range(-(size - 1), 1):
            values.append(self._calculate_at_offset(offset))
        return values

if __name__ == "__main__":
    from aquant.indicators.base import Indicator, LineIndicator

    print(Indicator)
    print(LineIndicator)