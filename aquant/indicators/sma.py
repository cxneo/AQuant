from aquant.indicators.base import LineIndicator


class SMA(LineIndicator):
    """
    Simple Moving Average，简单移动平均。

    依赖一个输入 line，例如：
        SMA(d.close, period=5)

    行为：
    - 如果历史不足 period，则返回 None
    - 否则返回对应窗口的均值
    """

    def _calculate_at_offset(self, offset: int):
        """
        计算某个 offset 下的 SMA 值。

        例如：
        - offset=0  -> 当前 SMA
        - offset=-1 -> 前一根的 SMA
        """
        series = self.line.get(self.period + abs(offset))

        # 如果历史不足，则直接返回 None
        if len(series) < self.period + abs(offset):
            return None

        # 对 offset 做切片：
        # offset=0 时取最后 period 个
        # offset=-1 时取倒数第2根结尾的 period 个
        end = len(series) + offset if offset < 0 else len(series)
        start = end - self.period

        if start < 0 or end <= 0:
            return None

        window = series[start:end]

        if len(window) < self.period:
            return None

        return sum(window) / self.period