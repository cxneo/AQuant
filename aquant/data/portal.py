from aquant.data.bar import Bar


class DataLine:
    """
    字段代理对象。

    用来表示某个 symbol 的某个 field 对应的一条“时间序列线”。

    示例：
        close = context.data.line("600000.SH", "close")
        close[0]    # 当前值
        close[-1]   # 前一根值
        close.get(5)  # 最近5个值

    设计说明：
    - 这是向 backtrader 的 lines 风格靠拢的一步
    - 但当前仍然基于 Context 的 bar_history 实现
    - 暂时不做复杂运算符重载，只先支持访问
    """

    def __init__(self, context, symbol: str, field: str):
        self.context = context
        self.symbol = symbol
        self.field = field

    def _get_bar_field(self, bar: Bar):
        """
        从单个 bar 上读取字段值。
        """
        if not hasattr(bar, self.field):
            raise AttributeError(f"Bar has no field '{self.field}'")
        return getattr(bar, self.field)

    def __getitem__(self, idx: int):
        """
        支持 line[index] 形式访问。

        约定：
        - [0]  表示当前 bar
        - [-1] 表示前一根 bar
        - [-2] 表示前两根 bar

        说明：
        当前我们不支持正数 [1] 表示未来，因为回测里未来数据不应被访问。
        """
        bars = self.context.bar_history.get(self.symbol, [])
        if not bars:
            return None

        if idx > 0:
            raise IndexError("Positive index is not supported for DataLine. Use 0 or negative indices.")

        actual_index = len(bars) - 1 + idx
        if actual_index < 0 or actual_index >= len(bars):
            return None

        return self._get_bar_field(bars[actual_index])

    def get(self, size: int) -> list:
        """
        获取最近 size 个值，按时间从旧到新返回。

        示例：
            close.get(3) -> [older, ..., latest]
        """
        if size <= 0:
            return []

        bars = self.context.bar_history.get(self.symbol, [])[-size:]
        return [self._get_bar_field(bar) for bar in bars]


class DataSymbolView:
    """
    单标的数据视图代理。

    目标：
    让策略可以写出更像 backtrader 的访问方式，例如：
        d = context.data.symbol("600000.SH")
        d.close[0]
        d.close.get(20)
        d.prev_close[0]

    它通过 __getattr__ 动态返回 DataLine。
    """

    def __init__(self, context, symbol: str):
        self.context = context
        self.symbol = symbol

    def __getattr__(self, field: str):
        """
        动态把字段访问转成 DataLine。
        """
        return DataLine(self.context, self.symbol, field)


class DataPortal:
    """
    数据访问层。

    当前支持三种使用方式：

    1) 查询式：
        current(symbol, field)
        history(symbol, field, n)

    2) line 风格：
        line(symbol, field)[0]
        line(symbol, field).get(20)

    3) symbol 视图风格：
        symbol("600000.SH").close[0]
        symbol("600000.SH").close.get(20)

    当前字段主要来自 Bar 对象，例如：
    - open
    - high
    - low
    - close
    - volume
    - prev_close
    - paused
    - amount

    未来可以扩展到：
    - market_cap
    - factor_xxx
    - fundamentals
    """

    def __init__(self, context):
        self.context = context

    def _get_bar_field(self, bar: Bar, field: str):
        """
        从单个 bar 上读取字段。
        """
        if not hasattr(bar, field):
            raise AttributeError(f"Bar has no field '{field}'")
        return getattr(bar, field)

    def current(self, symbol: str, field: str):
        """
        获取某个标的当前最新一个字段值。
        """
        latest_bar = self.context.latest_bar(symbol)
        if latest_bar is None:
            return None
        return self._get_bar_field(latest_bar, field)

    def history(self, symbol: str, field: str, n: int) -> list:
        """
        获取某个标的最近 n 根 bar 的某个字段值列表。
        """
        bars = self.context.history(symbol, n)
        return [self._get_bar_field(bar, field) for bar in bars]

    def line(self, symbol: str, field: str) -> DataLine:
        """
        返回某个 symbol + field 对应的 DataLine。
        """
        return DataLine(self.context, symbol, field)

    def symbol(self, symbol: str) -> DataSymbolView:
        """
        返回某个 symbol 的字段代理视图。
        """
        return DataSymbolView(self.context, symbol)