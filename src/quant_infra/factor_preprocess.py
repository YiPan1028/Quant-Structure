# -*- coding: utf-8 -*-
"""Factor preprocessing helpers used before factor analysis."""
from __future__ import annotations

import numpy as np
import pandas as pd


def winsorize_series(series: pd.Series, n_sigmas: float = 3.0) -> pd.Series:
    """Clip one series to mean +/- n standard deviations."""
    mean = series.mean(skipna=True)
    std = series.std(skipna=True)
    if pd.isna(std) or std == 0:
        return series
    return series.clip(mean - n_sigmas * std, mean + n_sigmas * std)


def zscore_series(series: pd.Series) -> pd.Series:
    """Standardize one series to mean 0 and standard deviation 1."""
    mean = series.mean(skipna=True)
    std = series.std(skipna=True)
    if pd.isna(std) or std == 0:
        return series * np.nan
    return (series - mean) / std


def preprocess_factor(
    df: pd.DataFrame,
    factor_col: str = 'factor',
    group_col: str = 'trade_date',
    n_sigmas: float = 3.0,
    fill_method: str | None = None,
    standardize: bool = True,
) -> pd.DataFrame:
    """Apply cross-sectional factor preprocessing.

    Steps by default:
    1. Convert factor to numeric.
    2. Drop missing factor values.
    3. Winsorize within each trade_date.
    4. Z-score standardize within each trade_date.

    Args:
        df: Factor DataFrame containing factor_col and group_col.
        factor_col: Factor value column.
        group_col: Cross-section grouping column, usually trade_date.
        n_sigmas: Winsorization range.
        fill_method: None or 'median'. Median fill is applied within group_col before clipping.
        standardize: Whether to z-score after winsorization.
    """
    required = {factor_col, group_col}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"因子预处理缺少必要列: {missing}")

    result = df.copy()
    result[factor_col] = pd.to_numeric(result[factor_col], errors='coerce')

    if fill_method == 'median':
        result[factor_col] = result.groupby(group_col)[factor_col].transform(
            lambda x: x.fillna(x.median())
        )
    elif fill_method is not None:
        raise ValueError("fill_method 仅支持 None 或 'median'")

    result = result.dropna(subset=[factor_col])
    result[factor_col] = result.groupby(group_col)[factor_col].transform(
        lambda x: winsorize_series(x, n_sigmas=n_sigmas)
    )

    if standardize:
        result[factor_col] = result.groupby(group_col)[factor_col].transform(zscore_series)
        result = result.dropna(subset=[factor_col])

    return result.reset_index(drop=True)
