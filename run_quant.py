#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Beginner-friendly command entry for open_quant.

Examples:
    python3 run_quant.py check-token
    python3 run_quant.py download stock
    python3 run_quant.py quality stock_bar
    python3 run_quant.py calc spec-vol
    python3 run_quant.py evaluate spec_vol --freq 日度
    python3 run_quant.py trade spec_vol --freq 月度
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parent
VENV_PYTHON = REPO_ROOT / ".venv" / "bin" / "python"
if (
    VENV_PYTHON.exists()
    and Path(sys.executable).resolve() != VENV_PYTHON.resolve()
    and os.getenv("OPEN_QUANT_VENV_REEXEC") != "1"
):
    os.environ["OPEN_QUANT_VENV_REEXEC"] = "1"
    os.execv(str(VENV_PYTHON), [str(VENV_PYTHON), *sys.argv])

SRC_PATH = REPO_ROOT / "src"
if str(SRC_PATH) not in sys.path:
    sys.path.insert(0, str(SRC_PATH))

from quant_infra.config import get_tushare_token  # noqa: E402


def cmd_check_token(_args: argparse.Namespace) -> None:
    token = get_tushare_token(required=False)
    if token:
        print("Tushare Token 已配置。")
    else:
        print("Tushare Token 未配置。请先设置 TS_TOKEN 环境变量。")
        raise SystemExit(1)


def cmd_download(args: argparse.Namespace) -> None:
    from quant_infra import get_data

    if args.target == "stock":
        get_data.get_stock_data_by_date()
    elif args.target == "daily-basic":
        get_data.get_daily_basic()
    elif args.target == "basic":
        get_data.get_basic()
    elif args.target == "financial":
        get_data.get_financial(
            batch_size=args.financial_batch_size,
            sleep_seconds=args.financial_sleep,
            force=args.force,
        )
    elif args.target == "industry":
        get_data.get_industry()
    elif args.target == "index":
        get_data.get_index_data(args.index_code)
    elif args.target == "all-daily":
        get_data.get_basic()
        get_data.get_stock_data_by_date()
        get_data.get_daily_basic()
        get_data.get_index_data(args.index_code)
    else:
        raise ValueError(f"未知下载目标: {args.target}")


def cmd_quality(args: argparse.Namespace) -> None:
    from quant_infra import data_quality

    key_cols = args.keys.split(",") if args.keys else None
    summary = data_quality.check_table(
        args.table,
        key_cols=key_cols,
        date_col=args.date_col,
        return_col=args.return_col,
        abnormal_return_threshold=args.abnormal_return_threshold,
    )
    data_quality.print_quality_report(summary)


def cmd_universe(args: argparse.Namespace) -> None:
    from quant_infra import stock_filter

    universe = stock_filter.build_stock_universe(write_to_db=True)
    if args.show_excluded:
        excluded = universe[~universe["is_tradable"]]
        print(excluded.head(args.limit).to_string(index=False))


def cmd_calc(args: argparse.Namespace) -> None:
    from quant_infra import factor_calc

    if args.target == "pricing":
        factor_calc.compute_pricing_factors(rebuild=args.rebuild)
    elif args.target == "resid":
        if args.rebuild:
            from quant_infra import db_utils
            db_utils.execute_sql('DROP TABLE IF EXISTS stock_betas')
            db_utils.execute_sql('DROP TABLE IF EXISTS stock_resids')
            print('已删除旧 stock_betas/stock_resids，准备重算。')
        factor_calc.calc_resid()
    elif args.target == "spec-vol":
        if args.rebuild:
            from quant_infra import db_utils
            db_utils.execute_sql('DROP TABLE IF EXISTS spec_vol')
            db_utils.execute_sql('DROP TABLE IF EXISTS stock_betas')
            db_utils.execute_sql('DROP TABLE IF EXISTS stock_resids')
            print('已删除旧 spec_vol/stock_betas/stock_resids，准备重算。')
        factor_calc.calc_resid()
        factor_calc.calc_spec_vol()
    else:
        raise ValueError(f"未知计算目标: {args.target}")


def cmd_evaluate(args: argparse.Namespace) -> None:
    from quant_infra import factor_analyze

    factor_analyze.evaluate_factor(
        factor_table=args.factor_table,
        fac_freq=args.freq,
        bench_index=args.bench_index,
        other_name=args.other_name,
        samples=args.sample,
        n_groups=args.n_groups,
    )


def cmd_trade(args: argparse.Namespace) -> None:
    from quant_infra import trade

    trade.simulate_trade(
        factor_table=args.factor_table,
        trade_freq=args.freq,
        bench_index=args.bench_index,
        other_name=args.other_name,
        sample=args.sample,
        n_top=args.n_top,
        is_ascending=args.ascending,
        commission_rate=args.commission_rate,
        slippage_rate=args.slippage_rate,
        price_max=args.price_max,
    )


def cmd_sql(args: argparse.Namespace) -> None:
    from quant_infra import db_utils

    df = db_utils.read_sql(args.query)
    print(df.head(args.limit).to_string(index=False))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="open_quant 一键入口")
    subparsers = parser.add_subparsers(dest="command", required=True)

    p = subparsers.add_parser("check-token", help="检查 TS_TOKEN 是否已配置")
    p.set_defaults(func=cmd_check_token)

    p = subparsers.add_parser("download", help="下载 Tushare 数据")
    p.add_argument(
        "target",
        choices=["stock", "daily-basic", "basic", "financial", "industry", "index", "all-daily"],
        help="下载目标。初学者建议先跑 basic，再跑 stock 和 daily-basic。",
    )
    p.add_argument("--index-code", default="000002.SH", help="指数代码，默认 000002.SH")
    p.add_argument("--financial-sleep", type=float, default=0.4, help="financial 下载时每只股票请求后的等待秒数")
    p.add_argument("--financial-batch-size", type=int, default=50, help="financial 下载时每多少只股票写库一次")
    p.add_argument("--force", action="store_true", help="忽略更新时间日志，强制继续检查下载")
    p.set_defaults(func=cmd_download)

    p = subparsers.add_parser("quality", help="检查 DuckDB 表数据质量")
    p.add_argument("table", help="表名，例如 stock_bar")
    p.add_argument("--keys", default="ts_code,trade_date", help="主键列，逗号分隔；为空则不查重复")
    p.add_argument("--date-col", default="trade_date", help="日期列名")
    p.add_argument("--return-col", default=None, help="收益列名，例如 pct_chg")
    p.add_argument("--abnormal-return-threshold", type=float, default=35.0, help="异常收益阈值")
    p.set_defaults(func=cmd_quality)

    p = subparsers.add_parser("universe", help="生成股票池，剔除 ST 和连续三年亏损股票")
    p.add_argument("--show-excluded", action="store_true", help="打印被剔除股票样例")
    p.add_argument("--limit", type=int, default=30, help="打印行数")
    p.set_defaults(func=cmd_universe)

    p = subparsers.add_parser("calc", help="计算因子")
    p.add_argument("target", choices=["pricing", "resid", "spec-vol"], help="计算目标")
    p.add_argument("--rebuild", action="store_true", help="删除对应旧结果并按当前股票池重算")
    p.set_defaults(func=cmd_calc)

    p = subparsers.add_parser("evaluate", help="评估因子")
    p.add_argument("factor_table", help="因子表名，例如 spec_vol")
    p.add_argument("--freq", default="日度", choices=["日度", "周度", "月度"], help="因子频率")
    p.add_argument("--bench-index", default="000002.SH", help="基准指数代码")
    p.add_argument("--other-name", default=None, help="因子列不是 factor 时传入原列名")
    p.add_argument("--sample", default=None, help="样本，例如 全市场/中证800/中证1000")
    p.add_argument("--n-groups", type=int, default=10, help="分组数量")
    p.set_defaults(func=cmd_evaluate)

    p = subparsers.add_parser("trade", help="模拟交易")
    p.add_argument("factor_table", help="因子表名，例如 spec_vol")
    p.add_argument("--freq", default="月度", choices=["日度", "周度", "月度"], help="调仓频率")
    p.add_argument("--bench-index", default="000002.SH", help="基准指数代码")
    p.add_argument("--other-name", default=None, help="因子列不是 factor 时传入原列名")
    p.add_argument("--sample", default="全市场", help="样本，例如 全市场/中证800/中证1000")
    p.add_argument("--n-top", type=int, default=5, help="每期持仓股票数")
    p.add_argument("--ascending", action="store_true", help="因子越小越好时开启")
    p.add_argument("--commission-rate", type=float, default=2.5, help="单边手续费，万分比")
    p.add_argument("--slippage-rate", type=float, default=0.1, help="单边滑点，百分比")
    p.add_argument("--price-max", type=float, default=100.0, help="股价过滤上限")
    p.set_defaults(func=cmd_trade)

    p = subparsers.add_parser("sql", help="执行只读 SQL 并打印前几行")
    p.add_argument("query", help="SQL 查询语句")
    p.add_argument("--limit", type=int, default=20, help="打印行数")
    p.set_defaults(func=cmd_sql)

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
