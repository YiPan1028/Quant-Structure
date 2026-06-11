# -*- coding: utf-8 -*-
"""Data quality checks for market data and factor tables."""
from __future__ import annotations

import pandas as pd

from quant_infra import db_utils


def summarize_dataframe(
    df: pd.DataFrame,
    key_cols: list[str] | None = None,
    date_col: str = 'trade_date',
    return_col: str | None = None,
    abnormal_return_threshold: float = 35.0,
) -> dict:
    """Return a compact quality summary for a DataFrame."""
    summary = {
        'rows': int(len(df)),
        'columns': list(df.columns),
        'missing_by_column': df.isna().sum().astype(int).to_dict(),
    }

    if key_cols and set(key_cols).issubset(df.columns):
        summary['duplicate_key_rows'] = int(df.duplicated(subset=key_cols).sum())
    else:
        summary['duplicate_key_rows'] = None

    if date_col in df.columns and not df.empty:
        dates = df[date_col].astype(str)
        summary['start_date'] = dates.min()
        summary['end_date'] = dates.max()
        summary['unique_dates'] = int(dates.nunique())

    if return_col and return_col in df.columns:
        ret = pd.to_numeric(df[return_col], errors='coerce')
        summary['abnormal_return_rows'] = int((ret.abs() > abnormal_return_threshold).sum())

    if 'ts_code' in df.columns:
        summary['unique_symbols'] = int(df['ts_code'].nunique())

    return summary


def check_table(
    table_name: str,
    key_cols: list[str] | None = None,
    date_col: str = 'trade_date',
    return_col: str | None = None,
    abnormal_return_threshold: float = 35.0,
) -> dict:
    """Read a DuckDB table and return data quality summary."""
    df = db_utils.read_sql(f"SELECT * FROM {table_name}")
    return summarize_dataframe(
        df,
        key_cols=key_cols,
        date_col=date_col,
        return_col=return_col,
        abnormal_return_threshold=abnormal_return_threshold,
    )


def print_quality_report(summary: dict) -> None:
    """Pretty-print a quality summary for beginner-friendly inspection."""
    print("数据质量报告")
    print(f"- 行数: {summary.get('rows')}")
    if summary.get('unique_symbols') is not None:
        print(f"- 股票数量: {summary.get('unique_symbols')}")
    if summary.get('start_date') is not None:
        print(f"- 日期范围: {summary.get('start_date')} ~ {summary.get('end_date')}")
        print(f"- 交易日数量: {summary.get('unique_dates')}")
    if summary.get('duplicate_key_rows') is not None:
        print(f"- 主键重复行: {summary.get('duplicate_key_rows')}")
    if summary.get('abnormal_return_rows') is not None:
        print(f"- 异常收益行: {summary.get('abnormal_return_rows')}")

    missing = {k: v for k, v in summary.get('missing_by_column', {}).items() if v > 0}
    if missing:
        print(f"- 有缺失值的列: {missing}")
    else:
        print("- 缺失值: 未发现")
