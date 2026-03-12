import json
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from aquant.reporting.plotter import Plotter


class ReportBuilder:
    """
    HTML 报告构建器。

    负责：
    - 调用 Plotter 生成图表
    - 使用 Jinja2 模板拼装完整 HTML
    - 支持多标的图表分节展示
    - 支持在标的图上叠加指标线
    """

    def __init__(self):
        self.plotter = Plotter()

        template_dir = Path(__file__).parent / "templates"
        self.env = Environment(loader=FileSystemLoader(str(template_dir)))

    def _format_pct(self, value):
        if value is None:
            return "N/A"
        return f"{value * 100:.2f}%"

    def _resolve_symbols(self, result, symbols=None):
        """
        决定需要展示哪些标的。
        """
        if symbols is not None:
            return list(symbols)

        traded_symbols = sorted({fill.symbol for fill in result.fill_history})
        return traded_symbols

    def _build_symbol_sections(self, result, symbols, overlay_indicator_map=None, default_overlay_indicators=None):
        """
        为每个 symbol 生成图表和交易列表。

        overlay_indicator_map 示例：
        {
            "600000.SH": [
                {"type": "SMA", "period": 3},
                {"type": "SMA", "period": 5},
                {"type": "EMA", "period": 3},
            ]
        }

        default_overlay_indicators 示例：
        [
            {"type": "SMA", "period": 3},
            {"type": "SMA", "period": 5},
            {"type": "EMA", "period": 3},
        ]
        """
        sections = []

        overlay_indicator_map = overlay_indicator_map or {}
        default_overlay_indicators = default_overlay_indicators or []

        for symbol in symbols:
            if result.context is None:
                continue

            bars = result.context.bar_history.get(symbol, [])
            if not bars:
                continue

            indicator_cfg = overlay_indicator_map.get(symbol, default_overlay_indicators)

            price_fig = self.plotter.build_price_trade_chart(
                result=result,
                symbol=symbol,
                overlay_indicators=indicator_cfg,
            )
            price_html = price_fig.to_html(full_html=False, include_plotlyjs=False)

            symbol_trades = [fill for fill in result.fill_history if fill.symbol == symbol]

            sections.append({
                "symbol": symbol,
                "price_chart": price_html,
                "trades": symbol_trades,
            })

        return sections

    def build_html(self, result, output_path: str, symbols=None, overlay_indicator_map=None,
                   default_overlay_indicators=None):
        template = self.env.get_template("report.html.j2")

        summary = result.summary()
        analysis = result.analysis

        returns_analysis = analysis.get("returns", {})
        drawdown_analysis = analysis.get("drawdown", {})

        display_metrics = {
            "total_return_pct": self._format_pct(returns_analysis.get("total_return")),
            "max_drawdown_pct": self._format_pct(drawdown_analysis.get("max_drawdown")),
        }

        equity_fig = self.plotter.build_equity_chart(result)
        drawdown_fig = self.plotter.build_drawdown_chart(result)

        equity_html = equity_fig.to_html(full_html=False, include_plotlyjs="cdn")
        drawdown_html = drawdown_fig.to_html(full_html=False, include_plotlyjs=False)

        resolved_symbols = self._resolve_symbols(result, symbols=symbols)
        symbol_sections = self._build_symbol_sections(
            result=result,
            symbols=resolved_symbols,
            overlay_indicator_map=overlay_indicator_map,
            default_overlay_indicators=default_overlay_indicators,
        )

        html = template.render(
            title="AQuant 回测报告",
            summary=summary,
            analysis=analysis,
            display_metrics=display_metrics,
            analysis_text=json.dumps(analysis, ensure_ascii=False, indent=2, default=str),
            equity_chart=equity_html,
            drawdown_chart=drawdown_html,
            symbol_sections=symbol_sections,
        )

        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)
        output_file.write_text(html, encoding="utf-8")

        return str(output_file)