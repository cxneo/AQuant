# AQuant 小市值 TopN（真实 CSV / DataFrame 接入示例）

这个压缩包包含：

1. `data/stocks_daily/`  
   一个股票一个 CSV 的日线数据示例（模拟数据）

2. `aquant/data/loaders.py`  
   把单股票 CSV 文件夹或 DataFrame 转成 AQuant 的 `data_by_dt / extra_data_by_dt`

3. `aquant/examples/small_cap_topn_strategy.py`  
   小市值 TopN 选股策略

4. `run_small_cap_csv_demo.py`  
   直接从 `data/stocks_daily/` 读取并回测的示例脚本

5. `merge_stock_csvs.py`  
   把“一个股票一个 CSV”合并成长表 CSV 的小工具

---

## 单股票 CSV 推荐格式

每个 CSV 一只股票，推荐列：

- dt
- symbol
- open
- high
- low
- close
- volume
- prev_close
- paused
- market_cap

例如：

dt,symbol,open,high,low,close,volume,prev_close,paused,market_cap
2024-01-02,600000.SH,10.0,10.2,9.9,10.1,100000,10.0,0,12000000000

---

## 如何接入你自己的真实数据

### 方案 A：一只股票一个 CSV
把你自己的文件替换到：

`data/stocks_daily/`

然后直接运行：

```bash
python run_small_cap_csv_demo.py
```

### 方案 B：你已经有一个 DataFrame
参考 `aquant/data/loaders.py`：

```python
from aquant.data.loaders import CSVDataLoader
from aquant.data.feed import DataFeed

loader = CSVDataLoader()
bundle = loader.from_dataframe(df)

feed = DataFeed(
    data_by_dt=bundle.data_by_dt,
    extra_data_by_dt=bundle.extra_data_by_dt,
)
```

---

## 小市值策略逻辑

- 每 5 个 bar 调仓一次
- 读取每只股票当前 `market_cap`
- 从小到大排序
- 选最小的前 5 只
- 等权配置
- 调用 `rebalance()` 做组合调仓

---

## 注意

这份压缩包里的 CSV 是**模拟数据**，主要用于演示 AQuant 的接入方式和回测流程。
你后续应替换成自己的真实日线数据和真实 `market_cap` 字段。