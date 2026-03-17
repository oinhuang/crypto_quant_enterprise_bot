# -*- coding: utf-8 -*-
"""
Streamlit 控制台工具：加载配置、获取交易所与各层实例。
"""

import os
from pathlib import Path
from typing import Any, Optional

import yaml


def load_config() -> dict:
    """加载项目根目录 config.yaml。"""
    root = Path(__file__).resolve().parent.parent.parent
    path = root / "config.yaml"
    if not path.exists():
        return {}
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def get_exchange_id() -> str:
    """当前交易所 ID。"""
    return os.getenv("EXCHANGE_ID", "binance").strip().lower()


def get_exchange(exchange_id: Optional[str] = None):
    """获取 CCXT 交易所实例（供控制台用）。"""
    from src.exchange_wrapper import get_exchange as _get
    return _get(exchange_id)


def get_data_layer(exchange: Any):
    """获取数据层实例。"""
    from src.data_layer import DataLayer
    return DataLayer(exchange, load_config())


def get_persistence():
    """获取持久化层实例。"""
    from src.persistence_layer import PersistenceLayer
    return PersistenceLayer()
