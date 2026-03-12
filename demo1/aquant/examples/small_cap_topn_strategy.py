from aquant.strategy.base import Strategy


class SmallCapTopNStrategy(Strategy):
    """
    小市值 TopN 选股策略。

    策略逻辑：
    1. 在给定 universe 中读取每只股票当前 market_cap
    2. 过滤停牌、缺失价格、缺失市值的股票
    3. 按 market_cap 从小到大排序
    4. 选最小的前 top_n 只股票
    5. 对入选股票等权配置
    6. 调用 rebalance() 做组合调仓
    """

    def __init__(
        self,
        context,
        universe: list[str],
        top_n: int = 20,
        rebalance_every_n_bars: int = 5,
        lot_size: int = 100,
    ):
        super().__init__(context=context, lot_size=lot_size)
        self.universe = universe
        self.top_n = top_n
        self.rebalance_every_n_bars = rebalance_every_n_bars
        self.bar_count = 0

    def on_bars(self, dt, bars, portfolio):
        self.bar_count += 1

        if self.bar_count % self.rebalance_every_n_bars != 0:
            return

        candidates = []
        price_map = {}

        for symbol in self.universe:
            d = self.context.data.symbol(symbol)

            close = d.close[0]
            paused = d.paused[0]
            market_cap = d.market_cap[0]

            if close is None:
                continue

            price_map[symbol] = close

            if market_cap is None or paused:
                continue

            candidates.append({
                "symbol": symbol,
                "market_cap": market_cap,
                "close": close,
            })

        if not candidates:
            self.rebalance(targets={}, price_map=price_map, dt=dt)
            return

        candidates.sort(key=lambda x: x["market_cap"])
        selected = candidates[:self.top_n]

        if not selected:
            self.rebalance(targets={}, price_map=price_map, dt=dt)
            return

        weight = 1.0 / len(selected)
        targets = {item["symbol"]: weight for item in selected}
        self.rebalance(targets=targets, price_map=price_map, dt=dt)