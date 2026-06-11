# -*- coding: utf-8 -*-
"""
DuckDB数据库工具模块 - 替代大CSV文件的读写操作
"""
import os
import re
from pathlib import Path

import duckdb
import pandas as pd

from quant_infra.const import *

_IDENTIFIER_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")

# 常见表的去重主键。append_dedup 会优先使用这里的配置。
DEFAULT_UNIQUE_KEYS = {
    'stock_bar': ['ts_code', 'trade_date'],
    'daily_basic': ['ts_code', 'trade_date'],
    'index_data': ['ts_code', 'trade_date'],
    'pricing_factors': ['trade_date'],
    'stock_resids': ['ts_code', 'trade_date'],
    'spec_vol': ['ts_code', 'trade_date'],
    'stock_basic': ['ts_code'],
    'stock_betas': ['ts_code'],
    'fina_indicator': ['ts_code', 'end_date'],
}


def _safe_identifier(name):
    """Validate SQL identifiers used in generated SQL."""
    if not _IDENTIFIER_RE.match(str(name)):
        raise ValueError(f"非法SQL标识符: {name}")
    return str(name)


def _table_exists(conn, table_name):
    table_name = _safe_identifier(table_name)
    query = "SELECT COUNT(*) FROM information_schema.tables WHERE table_name = ?"
    return conn.execute(query, [table_name]).fetchone()[0] > 0


def _infer_unique_keys(df, table_name, unique_keys=None):
    if unique_keys is not None:
        keys = list(unique_keys)
    elif table_name in DEFAULT_UNIQUE_KEYS:
        keys = DEFAULT_UNIQUE_KEYS[table_name]
    elif {'ts_code', 'trade_date'}.issubset(df.columns):
        keys = ['ts_code', 'trade_date']
    elif {'trade_date'}.issubset(df.columns):
        keys = ['trade_date']
    else:
        raise ValueError(
            f"append_dedup 需要指定 unique_keys，或表 {table_name} 包含可推断的主键列"
        )

    missing = [col for col in keys if col not in df.columns]
    if missing:
        raise ValueError(f"去重主键列不存在: {missing}")
    return keys


def init_db():
    """初始化数据库连接。如果数据库文件不存在，会自动创建。"""
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    try:
        return duckdb.connect(DB_PATH)
    except duckdb.IOException as e:
        wrong_message = str(e)
        if any(keyword in wrong_message for keyword in ('Could not set lock', 'already open', '另一个程序', 'resource temporarily unavailable')):
            raise RuntimeError(
                f"数据库文件 '{DB_PATH}' 正被其他程序占用，请先关闭后重试。\n({wrong_message.splitlines()[0]})"
            ) from None
        raise


def read_sql(query):
    """
    执行SQL查询并返回DataFrame

    Args:
        query: SQL查询语句

    Returns:
        DataFrame
    """
    conn = init_db()
    try:
        result = conn.execute(query).fetch_df()
        return result
    finally:
        conn.close()


def execute_sql(query):
    """执行不需要返回 DataFrame 的 SQL，例如 DROP TABLE。"""
    conn = init_db()
    try:
        conn.execute(query)
    finally:
        conn.close()


def write_to_db(df, table_name, save_mode='replace', unique_keys=None):
    """
    将DataFrame写入数据库

    Args:
        df: DataFrame
        table_name: 目标表名
        save_mode: 'replace'|'append'|'append_dedup'
        unique_keys: append_dedup 的去重主键，如 ['ts_code', 'trade_date']
    """
    if df is None or df.empty:
        print(f"{table_name}无新增数据")
        return 0

    table_name = _safe_identifier(table_name)
    conn = init_db()
    inserted_rows = len(df)
    try:
        conn.register('temp_df', df)
        table_exists = _table_exists(conn, table_name)

        if not table_exists:
            conn.execute(f"CREATE TABLE {table_name} AS SELECT * FROM temp_df")
        elif save_mode == 'replace':
            conn.execute(f"DROP TABLE IF EXISTS {table_name}")
            conn.execute(f"CREATE TABLE {table_name} AS SELECT * FROM temp_df")
        elif save_mode == 'append':
            conn.execute(f"INSERT INTO {table_name} SELECT * FROM temp_df")
        elif save_mode == 'append_dedup':
            keys = _infer_unique_keys(df, table_name, unique_keys)
            join_clause = ' AND '.join([f"t.{_safe_identifier(k)} = d.{_safe_identifier(k)}" for k in keys])
            insert_sql = f"""
                INSERT INTO {table_name}
                SELECT d.*
                FROM temp_df d
                ANTI JOIN {table_name} t
                ON {join_clause}
            """
            before_count = conn.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()[0]
            conn.execute(insert_sql)
            after_count = conn.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()[0]
            inserted_rows = after_count - before_count
        else:
            raise ValueError("save_mode 仅支持 'replace'、'append'、'append_dedup'")

        print(f"{table_name}新增数据：{inserted_rows} 行")
        return inserted_rows
    finally:
        conn.close()


def _normalize_imported_factor_df(df, factor_column='factor'):
    # 1. 校验列名
    required = ['ts_code', 'trade_date', factor_column]
    if not set(required).issubset(df.columns):
        missing = set(required) - set(df.columns)
        raise ValueError(f'因子文件缺少必要列: {missing}')

    # 2. 链式清洗逻辑
    return (df[list(required)]
            .rename(columns={factor_column: 'factor'})
            .assign(
                # 统一转为字符串并去空格
                ts_code=lambda x: x['ts_code'].astype(str).str.strip(),
                # 统一日期格式
                trade_date=lambda x: pd.to_datetime(x['trade_date'].astype(str)).dt.strftime('%Y%m%d'),
                # 强制转数值
                factor=lambda x: pd.to_numeric(x['factor'], errors='coerce')
            )
            .dropna(subset=['ts_code', 'trade_date', 'factor'])
            .query("ts_code != ''")
            .drop_duplicates(subset=['ts_code', 'trade_date'], keep='last')
            .sort_values(['trade_date', 'ts_code'])
            .reset_index(drop=True))


def import_factor_table(file_path, table_name, factor_column='factor', save_mode='append_dedup'):
    """通用导入函数，支持自动识别格式。"""
    if not os.path.exists(file_path):
        raise FileNotFoundError(f'文件不存在: {file_path}')

    # 1. 自动识别读取逻辑
    ext = os.path.splitext(file_path)[1].lower()
    read_map = {'.csv': pd.read_csv, '.parquet': pd.read_parquet, '.pq': pd.read_parquet}

    if ext not in read_map:
        raise ValueError(f'不支持的格式: {ext}')

    # 2. 读取并标准化
    raw_df = read_map[ext](file_path)
    result = _normalize_imported_factor_df(raw_df, factor_column)

    if result.empty:
        return result

    write_to_db(result, table_name, save_mode=save_mode, unique_keys=['ts_code', 'trade_date'])
    print(f"导入成功: {table_name} | 行数: {len(result)} | 时间范围: {result['trade_date'].min()}~{result['trade_date'].max()}")
    return result
