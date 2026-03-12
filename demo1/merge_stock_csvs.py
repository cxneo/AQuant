from pathlib import Path
import pandas as pd


def merge_stock_csvs(folder="data/stocks_daily", output="data/all_stocks_merged.csv"):
    """
    把“一个股票一个 CSV”的目录合并成一个长表 CSV。
    """
    folder = Path(folder)
    files = sorted(folder.glob("*.csv"))
    if not files:
        raise ValueError(f"目录中没有 CSV 文件: {folder}")

    frames = [pd.read_csv(fp) for fp in files]
    merged = pd.concat(frames, ignore_index=True)
    merged = merged.sort_values(["dt", "symbol"]).reset_index(drop=True)
    merged.to_csv(output, index=False)
    print(f"已输出: {output}, rows={len(merged)}")


if __name__ == "__main__":
    merge_stock_csvs()