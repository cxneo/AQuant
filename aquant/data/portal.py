from aquant.data.bar import Bar


class DataLine:
    """
    字段代理对象。

    表示某个 symbol 的某个 field 对应的一条“时间序列线”。

    支持两类字段来源：
    1. Bar 原生字段：close, open, volume, prev_close ...
    2. Context.extra_history 中的扩展字段：market_cap, industry, factor_score ...
    """

    def __init__(self, context, symbol: str, field: str):
        self.context = context
        self.symbol = symbol
        self.field = field

    def _is_bar_field(self) -> bool:
        """
        判断该字段是否属于 Bar 原生字段。
        """
        return self.field in getattr(Bar, "__annotations__", {})

    def _get_value_at_index(self, actual_index: int):
        """
        根据实际索引读取对应值。
        """
        if self._is_bar_field():
            bars = self.context.bar_history.get(self.symbol, [])
            if actual_index < 0 or actual_index >= len(bars):
                return None

            bar = bars[actual_index]
            return getattr(bar, self.field)

        # 否则认为是扩展字段
        values = self.context.extra_history.get(self.symbol, {}).get(self.field, [])
        if actual_index < 0 or actual_index >= len(values):
            return None

        return values[actual_index]

    def _get_series_length(self) -> int:
        """
        获取该字段序列长度。

        对原生字段，使用 bar_history 长度。
        对扩展字段，使用对应 extra_history[field] 长度。
        """
        if self._is_bar_field():
            return len(self.context.bar_history.get(self.symbol, []))

        return len(self.context.extra_history.get(self.symbol, {}).get(self.field, []))

    def __getitem__(self, idx: int):
        """
        支持 line[index] 形式访问。

        约定：
        - [0]  表示当前值
        - [-1] 表示前一根
        - [-2] 表示前两根
        """
        series_len = self._get_series_length()
        if series_len == 0:
            return None

        if idx > 0:
            raise IndexError("Positive index is not supported for DataLine. Use 0 or negative indices.")

        actual_index = series_len - 1 + idx
        return self._get_value_at_index(actual_index)

    def get(self, size: int) -> list:
        """
        获取最近 size 个值，按时间从旧到新返回。
        """
        if size <= 0:
            return []

        series_len = self._get_series_length()
        if series_len == 0:
            return []

        start = max(0, series_len - size)
        return [self._get_value_at_index(i) for i in range(start, series_len)]


class DataSymbolView:
    """
    单标的数据视图代理。

    示例：
        d = context.data.symbol("600000.SH")
        d.close[0]
        d.close.get(20)
        d.market_cap[0]
        d.factor_score.get(5)
    """

    def __init__(self, context, symbol: str):
        self.context = context
        self.symbol = symbol

    def __getattr__(self, field: str):
        return DataLine(self.context, self.symbol, field)


class DataPortal:
    """
    数据访问层。

    支持三种使用方式：

    1) 查询式：
        current(symbol, field)
        history(symbol, field, n)

    2) line 风格：
        line(symbol, field)[0]
        line(symbol, field).get(20)

    3) symbol 视图风格：
        symbol("600000.SH").close[0]
        symbol("600000.SH").market_cap[0]
    """

    def __init__(self, context):
        self.context = context

    def current(self, symbol: str, field: str):
        """
        获取当前最新一个字段值。
        """
        return self.line(symbol, field)[0]

    def history(self, symbol: str, field: str, n: int) -> list:
        """
        获取最近 n 个字段值。
        """
        return self.line(symbol, field).get(n)

    def line(self, symbol: str, field: str) -> DataLine:
        return DataLine(self.context, symbol, field)

    def symbol(self, symbol: str) -> DataSymbolView:
        return DataSymbolView(self.context, symbol)

if __name__ == "__main__":
    from datetime import datetime
    from aquant.core.context import Context
    from aquant.portfolio.portfolio import Portfolio
    from aquant.data.bar import Bar

    portfolio = Portfolio(initial_cash=100000)
    context = Context(portfolio=portfolio)

    context.update_bars(datetime(2024, 1, 2), [
        Bar(datetime(2024, 1, 2), "600000.SH", 10.0, 10.2, 9.9, 10.0, 100000, prev_close=9.8)
    ])
    context.update_extra_data(datetime(2024, 1, 2), {
        "600000.SH": {
            "market_cap": 1000,
            "industry": "bank",
            "factor_score": 0.8,
        }
    })

    context.update_bars(datetime(2024, 1, 3), [
        Bar(datetime(2024, 1, 3), "600000.SH", 10.1, 10.3, 10.0, 10.2, 120000, prev_close=10.0)
    ])
    context.update_extra_data(datetime(2024, 1, 3), {
        "600000.SH": {
            "market_cap": 1100,
            "industry": "bank",
            "factor_score": 0.9,
        }
    })

    d = context.data.symbol("600000.SH")

    print("close[0]:", d.close[0])
    print("market_cap[0]:", d.market_cap[0])
    print("industry[0]:", d.industry[0])
    print("factor_score.get(2):", d.factor_score.get(2))