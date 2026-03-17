# -*- coding: utf-8 -*-
"""
数据层：从交易所拉取 K 线、余额、仓位，并调用策略层做简单信号生成。
"""

import os
from pathlib import Path
from typing import Any, List, Optional

import yaml

# 策略层在下方引用，避免循环依赖
from src.strategy_layer import StrategyLayer


def load_config() -> dict:
    """加载 config.yaml（项目根目录）。"""
    root = Path(__file__).resolve().parent.parent
    path = root / "config.yaml"
    if not path.exists():
        return {}
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


class DataLayer:
    """数据层：拉取行情与账户数据，并产出策略信号。"""

    def __init__(self, exchange: Any, config: Optional[dict] = None):
        self.exchange = exchange
        self.config = config or load_config()
        self.trading = self.config.get("trading", {})
        self.symbols = self.trading.get("symbols", ["BTC/USDT"])
        self.timeframe = self.trading.get("timeframe", "1h")
        self._strategy = StrategyLayer()

    def fetch_ohlcv(self, symbol: str, limit: int = 100) -> List[list]:
        """拉取 K 线 [(timestamp, open, high, low, close, volume), ...]。"""
        try:
            ohlcv = self.exchange.fetch_ohlcv(symbol, self.timeframe, limit=limit)
            return ohlcv or []
        except Exception:
            return []

    def fetch_balance(self) -> dict:
        """拉取账户余额。"""
        try:
            return self.exchange.fetch_balance()
        except Exception:
            return {}

    def fetch_positions(self) -> list:
        """拉取持仓（若交易所支持）。"""
        try:
            if hasattr(self.exchange, "fetch_positions"):
                return self.exchange.fetch_positions() or []
            return []
        except Exception:
            return []

    async def fetch_and_analyze(self) -> List[dict]:
        """
        异步：拉取各交易对 K 线，经策略层分析后返回信号列表。
        每个信号为 dict，至少包含 symbol, side, reason 等。
        """
        signals = []
        for symbol in self.symbols:
            ohlcv = self.fetch_ohlcv(symbol)
            if not ohlcv:
                continue
            sig = self._strategy.analyze(symbol, ohlcv, self.timeframe)
            if sig:
                signals.append(sig)
        return signals

    def get_balance_summary(self) -> dict:
        """供控制台展示：余额摘要（USDT 等）。"""
        bal = self.fetch_balance()
        total = bal.get("total") or {}
        return {k: v for k, v in total.items() if v and float(v) > 0}

    def get_positions_summary(self) -> list:
        """供控制台展示：持仓摘要。"""
        return self.fetch_positions()
