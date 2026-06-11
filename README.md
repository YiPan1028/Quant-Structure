# open_quant — 量化基础框架
[![Star History Chart](https://api.star-history.com/chart?repos=ShenzhenLime/open_quant&type=date&legend=top-left)](https://www.star-history.com/?repos=ShenzhenLime%2Fopen_quant&type=date&legend=top-left)

**使用示例视频**：【耗时一个月，我搭建了最适合新手的完整量化框架。】 https://www.bilibili.com/video/BV1skXeBTEq3/?share_source=copy_web&vd_source=268eee2a1463962256f74e1052f0bbc1
------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

## 📖 写在前面

> **熙熙攘攘，皆为利往，安于传道，能有几何？**
>
> 恰逢大一暑假，我看到油管上一个介绍 AI 量化交易的视频，便觉得量化很有意思。**让电脑交易，自己坐享其成，岂不美哉？** 然而初次的尝试却在各种环境配置、接口选择上接连碰壁，无奈之下，只好放弃。
>
> 一年之后，学院的《量化投资》课程给了我重操旧业的机会。在专业平台的助力下，我能花上几个周末的时间来学习研究，却未曾感到疲惫。也是在那时，通过几期视频，我便掌握了 SQL、Pandas的基础语法，也入门了机器学习。由此感慨，**量化并非深不可测，许多人只是被那些晦涩的技术名词挡在了门外。**
>
> 课程结束以后，我决定脱离云平台，尝试在本地搭建一套完整的量化环境。在这个过程中，又继续不断摸索，在数据下载、处理上掉了不少坑，最终整个环境才初具雏形。回想起这一路的不易，我便决定将搭建的这个环境在 GitHub 上免费地分享出来。我相信，这个项目能让更多想入门的朋友少走弯路，**从第一行成功返回的数据开始，感受量化的魅力** 。

---

## 为什么还需要这个仓库？

你可能会问：**现在 Tushare 有 MCP、Skill 等工具，AI Agent 都能直接下载数据了，为什么还需要这个仓库？**

确实，借助 Tushare MCP，你可以让 AI 直接获取数据。**但数据下载只是量化研究的第一步**——拿到数据后，你还需要：

- **数据存储与管理**：如何高效地存储、更新、查询海量行情数据？
- **因子计算**：如何基于原始行情计算各类定价因子？如何避免未来数据泄漏？
- **因子评估**：如何用科学的方法评估因子的 IC、IR、Sharpe？如何做分组回测？
- **交易模拟**：如何在回测中加入手续费、滑点、板块过滤，更贴近实盘？

这个仓库提供的就是**从数据到研究的完整工具链**——不只是帮你"拿到数据"，而是帮你**规范地做研究**，少踩坑、少走弯路。

---

`src/quant_infra` 是一套基于 **Tushare** 数据源、面向 A 股量化研究的基础设施库，提供从数据入库、因子预处理到因子评估、模拟交易的完整代码。所有行情数据以 **DuckDB** 本地数据库存储，避免对大 CSV 文件的反复读写；核心计算任务通过 **Joblib** 并行加速。

---

## 获取示例因子

本仓库使用 **Git Submodule** 管理因子库，克隆时请根据需要选择以下方式：

```bash
# 推荐：同时获取示例因子
git clone --recursive https://github.com/ShenzhenLime/open_quant.git

# 已克隆但尚未初始化子模块
git submodule update --init --recursive

# 不需要示例因子
git clone https://github.com/ShenzhenLime/open_quant.git
```

---

## 量化真经

- 打板策略不可信，实际交易时，根本不可能以开盘价或前一日收盘价成交。更专业的来说：**没有考虑滑点**。
- 从定价知识来看，逻辑简单的，通常没有好用的
- 在大盘股（估值低）和小盘股（业绩好）之间来回轮换的策略很多，聚宽社区里很常见，但本质上是风险的暴露

---

## 目前回测不错的因子

- spec_vol 特质波动率

---

## 模块总览

```
src/quant_infra/
├── const.py          # 全局常量
├── db_utils.py       # DuckDB 读写工具
├── get_data.py       # 行情 & 基本面数据多进程获取（Tushare）
├── factor_calc.py    # 定价因子 & 残差收益计算
├── factor_analyze.py # 因子评估 & 可视化
└── trade.py          # 真实交易模拟回测（含手续费 & 滑点）
```

---

## 模块详解

### `const.py` — 全局常量

| 常量                   | 说明                                                      |
| ---------------------- | --------------------------------------------------------- |
| `INDEX_NAME_TO_CODE` | 指数名称 → Tushare 代码映射（中证800、中证1000、全市场） |
| `FREQ_MAP`           | 中文频率 → Pandas 频率缩写（日度/周度/月度 → D/W/M）    |

---

### `db_utils.py` — 数据库工具

以 DuckDB 文件（`Data/data.db`）作为统一数据仓库，封装了三个核心函数：

| 函数                                       | 说明                                                                           |
| ------------------------------------------ | ------------------------------------------------------------------------------ |
| `init_db()`                              | 初始化并返回数据库连接，自动创建目录                                           |
| `read_sql(query)`                        | 执行任意 SQL，返回 DataFrame                                                   |
| `write_to_db(df, table_name, save_mode)` | 将 DataFrame 写入指定表，支持 `replace`（覆盖）和 `append`（追加）两种模式 |

---

### `get_data.py` — 数据获取

通过 **Tushare Pro** 接口下载数据并持久化到 DuckDB。Token 从环境变量 `TS_TOKEN` 读取，**不硬编码**于代码中。

#### 增量更新机制

`get_dates_todo(table_name)` 是所有下载函数的核心调度器，会自动完成：

1. 读取本地交易日历（`Data/Metadata/trade_day.csv`），如日历过期则自动更新；
2. 查询 DuckDB 中目标表的最新日期；
3. 返回"尚未入库"的交易日列表，**避免重复下载**。

#### 数据获取函数

| 函数                           | DuckDB 表 / 本地文件             | 说明                                                                                      |
| ------------------------------ | -------------------------------- | ----------------------------------------------------------------------------------------- |
| `get_stock_data_by_date()`   | `stock_bar`                    | 全市场股票日频行情（open/close/pct_chg 等），自动过滤涨跌幅异常（>35%）数据，内置重试机制 |
| `get_daily_basic()`          | `daily_basic`                  | 每日指标（PB、PE、总市值、换手率等）                                                      |
| `get_index_data(index_code)` | `index_data`                   | 指定指数的日频行情                                                                        |
| `get_ins(index_code)`        | `Data/Metadata/{code}_ins.csv` | 获取指数最近一个月的成分股列表                                                            |
| `get_trade(start, end)`      | `Data/Metadata/trade_day.csv`  | 更新交易日历                                                                              |

所有日频数据下载均通过 `joblib.Parallel` + `tqdm` 进行**多进程并行**，并内置限流重试（遇到 Tushare 频率限制时自动等待）。

---

### `factor_calc.py` — 因子计算

#### 1. Fama-French 四因子（`compute_pricing_factors()`）

基于全市场日线数据，按交易日并行计算 MKT / SMB / HML / UMD 四个定价因子，结果写入 `pricing_factors` 表。

| 因子          | 计算逻辑                                                                             |
| ------------- | ------------------------------------------------------------------------------------ |
| **MKT** | 当日全市场股票平均收益率                                                             |
| **SMB** | 按**上月末流通市值**排序，后三分之一（小盘）减去前三分之一（大盘）的收益       |
| **HML** | 按**上月末 PB** 排序，前三分之一（低PB/价值）减去后三分之一（高PB/成长）的收益 |
| **UMD** | 按**上月累积收益率**排序，后三分之一（强势）减去前三分之一（弱势）的收益       |

> 所有排序基准均使用**上月末**已知数据，杜绝未来数据泄漏。

#### 2. 股票残差收益率（`calc_resid()`）

对每只股票用全历史数据回归四因子模型（OLS），将 Beta 系数存入 `stock_betas` 表，再计算每日实际收益与模型预测值之差，得到残差收益率（`stock_resids` 表）。残差收益率可作为剥离系统性风险后的纯 Alpha 信号。

整个流程支持**增量更新**：已有 Beta 无需重新回归，仅补齐缺失日期的残差。

#### 3. 去极值（`winsorize(series, n=3)`）

按 n 倍标准差对序列上下缩尾，用于压制异常值对因子分析的干扰。

---

### `factor_analyze.py` — 因子评估

#### `evaluate_factor(factor_table, fac_freq)`

因子评估主函数，对因子在**多样本 × 多调仓频率**的所有组合下进行并行回测，输出评价指标。

**样本范围**：中证800 / 中证1000 / 全市场
**调仓频率**：根据因子自身频率自动过滤（如月频因子不会评估日度调仓）

每种组合的评估流程：

1. 若非日频，将日度收益和因子值按周期聚合；
2. 合并因子与下期收益，计算 **Rank IC**（Spearman 相关系数）；
3. 按当期因子值分 **10 组**，追踪各组日度持仓收益；
4. 输出 **IC / IR / Sharpe**（多空组合年化）及各分组累计收益。

汇总指标保存至 `factor_mining/{factor_table}/output/summary.csv`，日度多空收益序列写入 DuckDB 的 `{factor_table}_daily_ls` 表。

#### `group_plot(sample, freq, line, factor_table, mode)`

从 DuckDB 读取指定样本 & 频率的日度收益序列，绘制**累计净值曲线**并保存为 PNG。

| `mode` 参数          | 读取的 DuckDB 表                    | 可选 `line`                     |
| ---------------------- | ----------------------------------- | --------------------------------- |
| `'evaluate'`（默认） | `{factor_table}_daily_ls`         | `ls_ret` / `long` / `short` |
| `'trade'`            | `{factor_table}_trade_daily_ret`  | `long`                          |
| `'pathway'`          | `{factor_table}_pathway_daily_ls` | `ls_ret` / `long` / `short` |

---

### `trade.py` — 交易模拟

#### `simulate_trade(factor_table, trade_freq, ...)`

真实交易模拟回测，评价因子对头部股票的选股能力。相比 `factor_analyze` 中的等权分组回测，本模块更贴近实盘，具体增加了：

- **手续费 + 滑点**：双边计算，默认单边万 2.5 手续费 + 0.1% 滑点；
- **板块过滤**：可排除创业板（300 开头）、科创板（68 开头）、北交所（4/8 开头）；
- **高价股过滤**：默认过滤收盘价 > 100 元的股票。

**参数**

| 参数                | 默认值                           | 说明                                     |
| ------------------- | -------------------------------- | ---------------------------------------- |
| `factor_table`    | —                               | 因子表名（DuckDB）                       |
| `trade_freq`      | —                               | 调仓频率（如 `'月度'`）                |
| `bench_index`     | `'000002.SH'`                  | 基准指数                                 |
| `sample`          | `'全市场'`                     | 回测样本                                 |
| `n_top`           | `5`                            | 每期持仓股票数                           |
| `is_ascending`    | `False`                        | 因子排序方向，`False` 表示因子越大越好 |
| `commission_rate` | `2.5`                          | 单边手续费（万分比）                     |
| `slippage_rate`   | `0.1`                          | 单边滑点（百分比）                       |
| `price_max`       | `100.0`                        | 高价股过滤上限（元）                     |
| `filter_boards`   | `('创业板','科创板','北交所')` | 排除的板块，传空元组不过滤               |

**输出**

- `factor_mining/{factor_table}/output/trade_holdings.csv`：每期换仓时持仓股票列表；
- DuckDB 表 `{factor_table}_trade_daily_ret`：日度净值序列（含 `long` 及 `bench_ret` 列），供 `group_plot(mode='trade')` 使用。

#### `compute_portfolio_daily_ret(stk_df, holdings, ...)`

`simulate_trade` 的内部函数，按换仓周期合并日度等权收益，在每期首日扣除**双边交易成本**（仅对实际发生换手的仓位计费）。通过 `joblib` 多线程并行处理各期，最终返回完整日度 `long` 收益序列。

---

## 数据流示意

```
Tushare API
    │
    ▼  get_data.py（增量下载）
┌─────────────────────────┐
│  DuckDB (Data/data.db)  │
│  ├── stock_bar          │  ← 日频行情
│  ├── daily_basic        │  ← 每日指标
│  ├── index_data         │  ← 指数行情
│  ├── pricing_factors    │  ← MKT/SMB/HML/UMD
│  ├── stock_betas        │  ← 四因子 Beta
│  └── stock_resids       │  ← 残差收益率
└─────────────────────────┘
    │
    ▼  factor_analyze.py
因子评估结果
  ├── summary.csv              ← IC / IR / Sharpe / 分组收益
  ├── {factor}_daily_ls        ← 日度多空收益（DuckDB）
  └── *_curve.png              ← 净值曲线图
    │
    ▼  trade.py
交易模拟结果
  ├── trade_holdings.csv       ← 每期换仓持仓记录
  └── {factor}_trade_daily_ret ← 日度净值序列（DuckDB）
```

---

## 快速使用指令

本项目现在提供统一入口 `run_quant.py`。所有常用操作都可以从项目根目录用 `python3 run_quant.py ...` 执行。

进入项目目录：

```bash
cd /Users/panyi/trade/open_quant-main
```

### 1. 配置 Tushare Token

不要把真实 Token 写进代码或提交到 GitHub。推荐写入本机环境变量：

```bash
echo 'export TS_TOKEN="你的真实tushare_token"' >> ~/.zshrc
source ~/.zshrc
python3 run_quant.py check-token
```

如果输出 `Tushare Token 已配置。`，说明配置成功。

### 2. 下载或更新最新数据

日常更新建议按这个顺序执行：

```bash
python3 run_quant.py download basic
python3 run_quant.py download stock
python3 run_quant.py download daily-basic
python3 run_quant.py download index --index-code 000002.SH
```

各命令含义：

| 命令 | 写入表 | 内容 |
| --- | --- | --- |
| `download basic` | `stock_basic` | 股票名称、行业、上市日期、实际控制人等基础信息 |
| `download stock` | `stock_bar` | A 股日线行情，包含开高低收、成交量、涨跌幅 |
| `download daily-basic` | `daily_basic` | PE、PB、市值、换手率、股息率等每日指标 |
| `download index` | `index_data` | 指数日线行情，用作基准 |

财务数据用于剔除连续三年亏损股票，第一次下载会比较慢，支持断点续跑：

```bash
python3 run_quant.py download financial --financial-sleep 0.8 --financial-batch-size 20
```

如果触发 Tushare 频率限制，把 `--financial-sleep` 调大，例如：

```bash
python3 run_quant.py download financial --financial-sleep 1.0 --financial-batch-size 20
```

### 3. 生成可交易股票池

股票池会剔除：

- ST / *ST 股票
- 最近三年年报连续亏损股票

```bash
python3 run_quant.py universe --show-excluded
```

生成表：

```text
stock_universe
```

关键字段：

| 字段 | 含义 |
| --- | --- |
| `is_st` | 是否 ST / *ST |
| `is_three_year_loss` | 是否连续三年亏损 |
| `is_tradable` | 是否进入可交易股票池 |
| `exclude_reason` | 剔除原因 |

查看股票池统计：

```bash
python3 run_quant.py sql "SELECT COUNT(*) AS total, SUM(CASE WHEN is_tradable THEN 1 ELSE 0 END) AS tradable FROM stock_universe"
```

### 4. 数据质量检查

```bash
python3 run_quant.py quality stock_basic --keys ts_code
python3 run_quant.py quality stock_bar --return-col pct_chg
python3 run_quant.py quality daily_basic
```

也可以直接查 DuckDB：

```bash
python3 run_quant.py sql "SELECT MIN(trade_date), MAX(trade_date), COUNT(*) FROM stock_bar"
python3 run_quant.py sql "SELECT MIN(trade_date), MAX(trade_date), COUNT(*) FROM daily_basic"
```

### 5. 计算因子

如果刚刚更新了股票池，建议用 `--rebuild` 按当前股票池重算旧结果：

```bash
python3 run_quant.py calc pricing --rebuild
python3 run_quant.py calc resid --rebuild
python3 run_quant.py calc spec-vol --rebuild
```

也可以直接计算特质波动率因子：

```bash
python3 run_quant.py calc spec-vol --rebuild
```

生成的主要表：

| 表名 | 内容 |
| --- | --- |
| `pricing_factors` | MKT、SMB、HML、UMD 四个定价因子 |
| `stock_betas` | 单只股票对四因子的 beta 暴露 |
| `stock_resids` | 股票残差收益率 |
| `spec_vol` | 特质波动率因子，近 20 日残差波动率 |

### 6. 因子评估

```bash
python3 run_quant.py evaluate spec_vol --freq 日度
```

输出位置：

```text
factor_mining/spec_vol/output/summary.csv
```

并写入 DuckDB：

```text
spec_vol_daily_ls
spec_vol_ic_series
```

### 7. 模拟交易

特质波动率通常更适合反向使用，即买入低特质波动率股票：

```bash
python3 run_quant.py trade spec_vol --freq 月度 --ascending
```

测试不同调仓频率：

```bash
python3 run_quant.py trade spec_vol --freq 周度 --ascending
python3 run_quant.py trade spec_vol --freq 月度 --ascending
```

测试不同持仓数量：

```bash
python3 run_quant.py trade spec_vol --freq 月度 --ascending --n-top 10
python3 run_quant.py trade spec_vol --freq 月度 --ascending --n-top 20
python3 run_quant.py trade spec_vol --freq 月度 --ascending --n-top 50
```

输出位置：

```text
factor_mining/spec_vol/output/trade_holdings.csv
factor_mining/spec_vol/output/*_curve.png
```

### 8. 常用 SQL 查询

查看表行数：

```bash
python3 run_quant.py sql "SELECT COUNT(*) FROM stock_basic"
python3 run_quant.py sql "SELECT COUNT(*) FROM stock_bar"
python3 run_quant.py sql "SELECT COUNT(*) FROM daily_basic"
```

查看某只股票行情：

```bash
python3 run_quant.py sql "SELECT * FROM stock_bar WHERE ts_code = '000001.SZ' ORDER BY trade_date DESC LIMIT 20"
```

查看因子结果：

```bash
python3 run_quant.py sql "SELECT * FROM spec_vol ORDER BY trade_date DESC LIMIT 20"
```

### 9. DuckDB 使用提醒

DuckDB 是本地文件数据库，文件位置：

```text
Data/data.db
```

如果 DBeaver 正在连接 `Data/data.db`，命令行写库时可能出现文件锁冲突。执行下载、生成股票池、计算因子前，建议先断开 DBeaver 连接。

### 10. 推送到 GitHub

本项目会忽略本地数据和隐私配置：

```text
Data/
*.db
.venv/
config.toml
```

第一次推送到 GitHub，可以执行：

```bash
git init
git add .
git commit -m "Initialize quant research project"
git branch -M main
git remote add origin https://github.com/你的用户名/你的仓库名.git
git push -u origin main
```

如果已经有远程仓库，先查看：

```bash
git remote -v
```

如果远程地址需要修改：

```bash
git remote set-url origin https://github.com/你的用户名/你的仓库名.git
git push -u origin main
```

---

## 环境配置

**Python >= 3.12**，依赖见 `pyproject.toml`：

```
pandas / numpy / joblib / matplotlib / duckdb / tqdm / tushare / scipy / TA-Lib 
```

安装：

```bash
pip install -e .
```

配置 Tushare Token（需要2000积分及以上）：

```bash
TS_TOKEN=你的token
```
