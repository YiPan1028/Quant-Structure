# -*- coding: utf-8 -*-
"""Runtime configuration helpers.

User-specific settings can be placed in ``config.toml`` at the repository root.
Secrets such as the Tushare token should still come from environment variables.
"""
from __future__ import annotations

import os
import tomllib
from functools import lru_cache
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = REPO_ROOT / "config.toml"
EXAMPLE_CONFIG_PATH = REPO_ROOT / "config.example.toml"

_DEFAULT_CONFIG: dict[str, Any] = {
    "data": {
        "start_date": "20160101",
        "db_path": "Data/data.db",
        "basic_info_path": "Data/Metadata",
        "fetch_log_path": "Data/Metadata/fetch_log.csv",
    },
    "tushare": {
        "token_env": "TS_TOKEN",
        "limit_sleep_seconds": 15,
    },
    "factor": {
        "min_ic_size": 10,
        "winsorize_n_sigmas": 3,
    },
    "refresh": {
        "financial_renew_days": 180,
        "basic_renew_days": 365,
        "industry_renew_days": 365,
    },
    "database": {
        "default_save_mode": "append_dedup",
    },
    "trade": {
        "commission_rate": 2.5,
        "slippage_rate": 0.1,
        "price_max": 100.0,
    },
}


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    result = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value
    return result


@lru_cache(maxsize=1)
def load_config() -> dict[str, Any]:
    """Load config.toml if present, merged over project defaults."""
    if not CONFIG_PATH.exists():
        return _DEFAULT_CONFIG

    with CONFIG_PATH.open("rb") as f:
        user_config = tomllib.load(f)
    return _deep_merge(_DEFAULT_CONFIG, user_config)


def get_setting(path: str, default: Any = None) -> Any:
    """Read a dotted config path, e.g. ``data.start_date``."""
    current: Any = load_config()
    for part in path.split("."):
        if not isinstance(current, dict) or part not in current:
            return default
        current = current[part]
    return current


def resolve_repo_path(path_value: str | Path) -> Path:
    """Resolve a config path relative to the repository root."""
    path = Path(path_value).expanduser()
    return path if path.is_absolute() else REPO_ROOT / path


def get_tushare_token(required: bool = True) -> str | None:
    """Return the Tushare token from the configured environment variable."""
    env_name = str(get_setting("tushare.token_env", "TS_TOKEN"))
    token = os.getenv(env_name)
    if required and not token:
        raise RuntimeError(
            f"未找到 Tushare Token。请先配置环境变量 {env_name}，例如：\n"
            f"export {env_name}=\"你的tushare_token\""
        )
    return token
