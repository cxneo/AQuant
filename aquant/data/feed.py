from aquant.data.bar import Bar


class DataFeed:
    """
    最简单的数据推进器。

    输入格式是：
    {
        dt1: [Bar(...), Bar(...)],
        dt2: [Bar(...), Bar(...)],
    }

    它的职责只有一个：
    按时间顺序把 bar 批量吐出来。
    """

    def __init__(self, data_by_dt: dict):
        # 按时间排序，确保推进顺序正确
        self.data_by_dt = dict(sorted(data_by_dt.items(), key=lambda x: x[0]))
        self._dts = list(self.data_by_dt.keys())
        self._index = 0

    def eof(self) -> bool:
        """
        是否已经读到末尾。
        """
        return self._index >= len(self._dts)

    def next_bars(self) -> list[Bar]:
        """
        读取当前时点的一批 bars，并推进游标。
        """
        if self.eof():
            return []

        dt = self._dts[self._index]
        bars = self.data_by_dt[dt]
        self._index += 1
        return bars

    def current_dt(self):
        """
        返回最近一次读取的时间点。
        """
        if self._index == 0:
            return None
        return self._dts[self._index - 1]

if __name__ == "__main__":
    from datetime import datetime
    from aquant.data.feed import DataFeed
    from aquant.data.bar import Bar

    data = {
        datetime(2024, 1, 2): [
            Bar(datetime(2024, 1, 2), "600000.SH", 10, 10.5, 9.8, 10.2, 100000)
        ],
        datetime(2024, 1, 3): [
            Bar(datetime(2024, 1, 3), "600000.SH", 10.3, 10.8, 10.1, 10.7, 120000)
        ],
    }

    feed = DataFeed(data)

    while not feed.eof():
        bars = feed.next_bars()
        print(feed.current_dt(), bars)