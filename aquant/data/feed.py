from aquant.data.bar import Bar


class DataFeed:
    """
    最简单的数据推进器。

    输入格式：
    data_by_dt = {
        dt1: [Bar(...), Bar(...)],
        dt2: [Bar(...), Bar(...)],
    }

    可选扩展字段格式：
    extra_data_by_dt = {
        dt1: {
            "600000.SH": {"market_cap": 1000, "factor_score": 0.8},
            "000001.SZ": {"market_cap": 2000, "factor_score": 0.7},
        },
        dt2: {
            ...
        }
    }

    它的职责：
    - 按时间顺序推进 bar 数据
    - 按时间顺序提供扩展字段
    """

    def __init__(self, data_by_dt: dict, extra_data_by_dt: dict | None = None):
        self.data_by_dt = dict(sorted(data_by_dt.items(), key=lambda x: x[0]))
        self.extra_data_by_dt = extra_data_by_dt or {}

        self._dts = list(self.data_by_dt.keys())
        self._index = 0

    def eof(self) -> bool:
        return self._index >= len(self._dts)

    def next_bars(self) -> list[Bar]:
        if self.eof():
            return []

        dt = self._dts[self._index]
        bars = self.data_by_dt[dt]
        self._index += 1
        return bars

    def current_dt(self):
        if self._index == 0:
            return None
        return self._dts[self._index - 1]

    def current_extra_data(self) -> dict:
        """
        返回当前时点对应的扩展字段。
        """
        dt = self.current_dt()
        if dt is None:
            return {}
        return self.extra_data_by_dt.get(dt, {})