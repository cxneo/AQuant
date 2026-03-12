from plotly.subplots import make_subplots
import plotly.graph_objects as go

from aquant.indicators.sma import SMA
from aquant.indicators.ema import EMA


class Plotter:
    """
    图表构建器。

    当前提供：
    - 组合收益曲线
    - 组合回撤曲线
    - 单标的 K线 + 买卖点 + 指标线 + 成交量子图
    """

    def build_equity_chart(self, result):
        nav = result.history_nav
        x = [row["dt"] for row in nav]
        y = [row["equity"] for row in nav]

        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=x,
            y=y,
            mode="lines",
            name="权益"
        ))
        fig.update_layout(
            title="组合收益曲线",
            xaxis_title="时间",
            yaxis_title="权益",
            template="plotly_white",
            height=420,
        )
        return fig

    def build_drawdown_chart(self, result):
        nav = result.history_nav
        x = [row["dt"] for row in nav]
        equities = [row["equity"] for row in nav]

        drawdowns = []
        peak = None
        for eq in equities:
            if peak is None or eq > peak:
                peak = eq
            dd = (peak - eq) / peak if peak and peak > 0 else 0.0
            drawdowns.append(dd)

        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=x,
            y=drawdowns,
            mode="lines",
            name="回撤",
            fill="tozeroy"
        ))
        fig.update_layout(
            title="组合回撤曲线",
            xaxis_title="时间",
            yaxis_title="回撤",
            template="plotly_white",
            height=320,
        )
        return fig

    def _build_indicator_values(self, result, symbol: str, overlay_indicators: list | None):
        """
        根据配置构建指标序列。

        overlay_indicators 示例：
        [
            {"type": "SMA", "period": 3},
            {"type": "SMA", "period": 5},
            {"type": "EMA", "period": 3},
        ]
        """
        if result.context is None or not overlay_indicators:
            return []

        d = result.context.data.symbol(symbol)
        outputs = []

        for cfg in overlay_indicators:
            ind_type = cfg.get("type")
            period = cfg.get("period")

            if not ind_type or not period:
                continue

            if ind_type.upper() == "SMA":
                ind = SMA(d.close, period=period)
                name = f"SMA({period})"
            elif ind_type.upper() == "EMA":
                ind = EMA(d.close, period=period)
                name = f"EMA({period})"
            else:
                # 第一版只支持 SMA / EMA
                continue

            # 指标长度与该 symbol 的 bars 对齐
            bar_len = len(result.context.bar_history.get(symbol, []))
            values = ind.get(bar_len)
            outputs.append({
                "name": name,
                "values": values,
            })

        return outputs

    def build_price_trade_chart(self, result, symbol: str, overlay_indicators: list | None = None):
        """
        构建单标的图：
        - 上图：K线 + 买卖点 + 指标线
        - 下图：成交量
        """
        if result.context is None:
            raise ValueError("BacktestResult.context 不能为空，否则无法绘制价格图。")

        bars = result.context.bar_history.get(symbol, [])
        if not bars:
            raise ValueError(f"未找到标的 {symbol} 的历史行情数据。")

        x = [bar.dt for bar in bars]
        opens = [bar.open for bar in bars]
        highs = [bar.high for bar in bars]
        lows = [bar.low for bar in bars]
        closes = [bar.close for bar in bars]
        volumes = [bar.volume for bar in bars]

        fig = make_subplots(
            rows=2,
            cols=1,
            shared_xaxes=True,
            vertical_spacing=0.06,
            row_heights=[0.72, 0.28],
            subplot_titles=(f"K线与交易点 - {symbol}", "成交量")
        )

        # K线主图
        fig.add_trace(go.Candlestick(
            x=x,
            open=opens,
            high=highs,
            low=lows,
            close=closes,
            name=f"{symbol} K线"
        ), row=1, col=1)

        # 指标线
        indicator_outputs = self._build_indicator_values(
            result=result,
            symbol=symbol,
            overlay_indicators=overlay_indicators,
        )

        for ind_output in indicator_outputs:
            fig.add_trace(go.Scatter(
                x=x,
                y=ind_output["values"],
                mode="lines",
                name=ind_output["name"]
            ), row=1, col=1)

        # 买卖点
        buy_x, buy_y = [], []
        sell_x, sell_y = [], []

        for fill in result.fill_history:
            if fill.symbol != symbol:
                continue

            if fill.side == "BUY":
                buy_x.append(fill.dt)
                buy_y.append(fill.price)
            elif fill.side == "SELL":
                sell_x.append(fill.dt)
                sell_y.append(fill.price)

        if buy_x:
            fig.add_trace(go.Scatter(
                x=buy_x,
                y=buy_y,
                mode="markers",
                name="买点",
                marker=dict(
                    symbol="triangle-up",
                    size=12,
                    color="red"
                )
            ), row=1, col=1)

        if sell_x:
            fig.add_trace(go.Scatter(
                x=sell_x,
                y=sell_y,
                mode="markers",
                name="卖点",
                marker=dict(
                    symbol="triangle-down",
                    size=12,
                    color="green"
                )
            ), row=1, col=1)

        # 成交量子图
        fig.add_trace(go.Bar(
            x=x,
            y=volumes,
            name="成交量"
        ), row=2, col=1)

        fig.update_layout(
            template="plotly_white",
            height=720,
            xaxis_rangeslider_visible=False,
            legend=dict(orientation="h"),
        )

        fig.update_yaxes(title_text="价格", row=1, col=1)
        fig.update_yaxes(title_text="成交量", row=2, col=1)
        fig.update_xaxes(title_text="时间", row=2, col=1)

        return fig