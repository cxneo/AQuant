from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import pandas as pd

from aquant.data.bar import Bar


@dataclass
class MarketDataBundle:
    """
    DataFeed 所需的标准数据包。

    - data_by_dt: 基础行情，供 Bar / Matcher / Portfolio 使用
    - extra_data_by_dt: 扩展字段，供 Context.data 使用
    """
    data_by_dt: dict
    extra_data_by_dt: dict


class CSVDataLoader:
    """
    从真实 CSV / DataFrame 加载 AQuant 可用数据。

    推荐输入列：
    必需列：
    - dt
    - symbol
    - open
    - high
    - low
    - close
    - volume
    - prev_close

    可选基础列：
    - paused
    - amount

    其余列默认都会进入 extra_data_by_dt，例如：
    - market_cap
    - industry
    - factor_score
    """

    BAR_FIELDS = {
        "dt",
        "symbol",
        "open",
        "high",
        "low",
        "close",
        "volume",
        "amount",
        "prev_close",
        "paused",
    }

    REQUIRED_COLUMNS = {
        "dt",
        "symbol",
        "open",
        "high",
        "low",
        "close",
        "volume",
        "prev_close",
    }

    def from_csv(self, filepath: str | Path) -> MarketDataBundle:
        df = pd.read_csv(filepath)
        return self.from_dataframe(df)

    def from_folder(self, folderpath: str | Path) -> MarketDataBundle:
        """
        从“一个股票一个 CSV”的目录加载并自动合并。
        """
        folder = Path(folderpath)
        files = sorted(folder.glob("*.csv"))
        if not files:
            raise ValueError(f"目录中没有找到 CSV 文件: {folder}")

        frames = []
        for fp in files:
            df = pd.read_csv(fp)
            frames.append(df)

        merged = pd.concat(frames, ignore_index=True)
        return self.from_dataframe(merged)

    def from_dataframe(self, df: pd.DataFrame) -> MarketDataBundle:
        df = df.copy()

        missing = self.REQUIRED_COLUMNS - set(df.columns)
        if missing:
            raise ValueError(f"缺少必需列: {sorted(missing)}")

        df["dt"] = pd.to_datetime(df["dt"])
        df["symbol"] = df["symbol"].astype(str)

        if "paused" not in df.columns:
            df["paused"] = False
        df["paused"] = df["paused"].astype(bool)

        if "amount" not in df.columns:
            df["amount"] = None

        df = df.sort_values(["dt", "symbol"]).reset_index(drop=True)

        extra_fields = [col for col in df.columns if col not in self.BAR_FIELDS]

        data_by_dt: dict = {}
        extra_data_by_dt: dict = {}

        for dt, group in df.groupby("dt", sort=True):
            bars = []
            extra_map = {}

            for _, row in group.iterrows():
                symbol = row["symbol"]

                bar = Bar(
                    dt=dt.to_pydatetime() if hasattr(dt, "to_pydatetime") else dt,
                    symbol=symbol,
                    open=float(row["open"]),
                    high=float(row["high"]),
                    low=float(row["low"]),
                    close=float(row["close"]),
                    volume=float(row["volume"]),
                    amount=None if pd.isna(row["amount"]) else float(row["amount"]),
                    prev_close=None if pd.isna(row["prev_close"]) else float(row["prev_close"]),
                    paused=bool(row["paused"]),
                )
                bars.append(bar)

                field_map = {}
                for field in extra_fields:
                    value = row[field]
                    if pd.isna(value):
                        continue
                    field_map[field] = value

                if field_map:
                    extra_map[symbol] = field_map

            data_by_dt[bar.dt] = bars
            extra_data_by_dt[bar.dt] = extra_map

        return MarketDataBundle(
            data_by_dt=data_by_dt,
            extra_data_by_dt=extra_data_by_dt,
        )