# -*- coding: utf-8 -*-
"""Stock universe filters.

Plan 1.5:
1. Exclude ST / *ST stocks by stock_basic.name.
2. Exclude stocks with losses in the latest three annual reports.

Raw data is kept intact. The module builds a ``stock_universe`` table that
marks whether each stock is tradable and why it was excluded.
"""
from __future__ import annotations

import pandas as pd

from quant_infra import db_utils


PROFIT_COLUMN_CANDIDATES = [
    "profit_dedt",      # 扣非净利润，Tushare fina_indicator 常见字段
    "dt_netprofit",     # 扣非净利润的其他常见命名
    "net_profit",
    "netprofit",
    "parent_netprofit",
    "n_income_attr_p",
]


def _table_exists(table_name: str) -> bool:
    try:
        df = db_utils.read_sql(
            "SELECT COUNT(*) AS n "
            "FROM information_schema.tables "
            f"WHERE table_name = '{table_name}'"
        )
        return int(df.iloc[0]["n"]) > 0
    except Exception:
        return False


def _read_table_or_empty(table_name: str) -> pd.DataFrame:
    if not _table_exists(table_name):
        return pd.DataFrame()
    return db_utils.read_sql(f"SELECT * FROM {table_name}")


def _find_profit_column(df: pd.DataFrame) -> str | None:
    lower_to_original = {col.lower(): col for col in df.columns}
    for candidate in PROFIT_COLUMN_CANDIDATES:
        if candidate.lower() in lower_to_original:
            return lower_to_original[candidate.lower()]
    return None


def get_st_codes(stock_basic: pd.DataFrame | None = None) -> set[str]:
    """Return stocks whose name contains ST or *ST."""
    if stock_basic is None:
        stock_basic = _read_table_or_empty("stock_basic")
    if stock_basic.empty or "name" not in stock_basic.columns:
        return set()

    names = stock_basic["name"].astype(str).str.upper()
    mask = names.str.contains("ST", na=False)
    return set(stock_basic.loc[mask, "ts_code"].astype(str))


def get_three_year_loss_codes(fina_indicator: pd.DataFrame | None = None) -> set[str]:
    """Return stocks with losses in the latest three annual reports.

    This needs the ``fina_indicator`` table. The function is intentionally
    conservative: if no usable profit column is found, it returns an empty set
    rather than guessing from unrelated fields.
    """
    if fina_indicator is None:
        fina_indicator = _read_table_or_empty("fina_indicator")
    if fina_indicator.empty:
        print("提示：未找到 fina_indicator 表，暂时无法过滤连续三年亏损股票。")
        return set()

    required = {"ts_code", "end_date"}
    if not required.issubset(fina_indicator.columns):
        print("提示：fina_indicator 缺少 ts_code/end_date，暂时无法过滤连续三年亏损股票。")
        return set()

    profit_col = _find_profit_column(fina_indicator)
    if profit_col is None:
        print(
            "提示：fina_indicator 未找到可用于判断亏损的利润列，"
            f"候选列为 {PROFIT_COLUMN_CANDIDATES}。"
        )
        return set()

    df = fina_indicator[["ts_code", "end_date", profit_col]].copy()
    df["ts_code"] = df["ts_code"].astype(str)
    df["end_date"] = df["end_date"].astype(str)
    df[profit_col] = pd.to_numeric(df[profit_col], errors="coerce")

    # 只用年报。季度报亏损不等于全年亏损。
    df = df[df["end_date"].str.endswith("1231")]
    df = df.dropna(subset=[profit_col])
    if df.empty:
        return set()

    df["report_year"] = df["end_date"].str[:4].astype(int)
    df = df.sort_values(["ts_code", "report_year", "end_date"])
    annual = df.drop_duplicates(subset=["ts_code", "report_year"], keep="last")

    loss_codes: set[str] = set()
    for ts_code, group in annual.groupby("ts_code"):
        latest_three = group.sort_values("report_year").tail(3)
        if len(latest_three) == 3 and (latest_three[profit_col] < 0).all():
            loss_codes.add(str(ts_code))
    return loss_codes


def build_stock_universe(write_to_db: bool = True) -> pd.DataFrame:
    """Build stock universe and optionally save it to DuckDB."""
    stock_basic = _read_table_or_empty("stock_basic")
    if stock_basic.empty:
        raise RuntimeError("未找到 stock_basic 表，请先运行: python3 run_quant.py download basic")

    universe = stock_basic[["ts_code", "name"]].copy()
    universe["ts_code"] = universe["ts_code"].astype(str)
    universe["name"] = universe["name"].astype(str)

    st_codes = get_st_codes(stock_basic)
    loss_codes = get_three_year_loss_codes()

    universe["is_st"] = universe["ts_code"].isin(st_codes)
    universe["is_three_year_loss"] = universe["ts_code"].isin(loss_codes)
    universe["is_tradable"] = ~(universe["is_st"] | universe["is_three_year_loss"])

    reasons = []
    for _, row in universe.iterrows():
        row_reasons = []
        if row["is_st"]:
            row_reasons.append("ST")
        if row["is_three_year_loss"]:
            row_reasons.append("连续三年亏损")
        reasons.append(",".join(row_reasons))
    universe["exclude_reason"] = reasons

    if write_to_db:
        db_utils.write_to_db(universe, "stock_universe", save_mode="replace")
        print(
            "股票池已更新："
            f"总数 {len(universe)}，"
            f"ST {int(universe['is_st'].sum())}，"
            f"连续三年亏损 {int(universe['is_three_year_loss'].sum())}，"
            f"可交易 {int(universe['is_tradable'].sum())}"
        )

    return universe


def get_tradable_codes() -> set[str]:
    """Return tradable stock codes, building stock_universe if needed."""
    universe = _read_table_or_empty("stock_universe")
    if universe.empty:
        universe = build_stock_universe(write_to_db=True)
    if "is_tradable" not in universe.columns:
        universe = build_stock_universe(write_to_db=True)
    return set(universe.loc[universe["is_tradable"], "ts_code"].astype(str))


def filter_tradable_df(df: pd.DataFrame, label: str = "数据") -> pd.DataFrame:
    """Filter a DataFrame by tradable stocks if it has ts_code."""
    if df.empty or "ts_code" not in df.columns:
        return df

    before = len(df)
    tradable_codes = get_tradable_codes()
    result = df[df["ts_code"].astype(str).isin(tradable_codes)].copy()
    removed = before - len(result)
    if removed:
        print(f"{label}已过滤不可交易股票记录：{removed} 行")
    return result
