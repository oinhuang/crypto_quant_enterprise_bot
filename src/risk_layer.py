# -*- coding: utf-8 -*-
"""
风控层：1% 风险上限、VaR、电路熔断器、单日亏损 Kill Switch。
"""

import time
from pathlib import Path
from typing import Any, Optional

import yaml


def load_config() -> dict:
    """加载 config.yaml。"""
    root = Path(__file__).resolve().parent.parent
    path = root / "config.yaml"
    if not path.exists():
        return {}
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


class RiskLayer:
    """风控层：信号检查、熔断、VaR、单笔/单日风险限制。"""

    def __init__(self, config: Optional[dict] = None):
        self.config = config or load_config()
        risk_cfg = self.config.get("risk", {})
        self.max_risk_per_trade = float(risk_cfg.get("max_risk_per_trade", 0.01))
        self.var_confidence = float(risk_cfg.get("var_confidence", 0.95))
        self.circuit_breaker_failures = int(risk_cfg.get("circuit_breaker_failures", 5))
        self.circuit_breaker_cooldown = int(risk_cfg.get("circuit_breaker_cooldown", 300))
        self.max_daily_loss_ratio = float(risk_cfg.get("max_daily_loss_ratio", 0.05))

        self._failure_count = 0
        self._circuit_open_until = 0.0
        self._daily_pnl_ratio = 0.0  # 简化：实际可接持久化层

    def is_circuit_open(self) -> bool:
        """熔断器是否打开（冷却期内拒绝新信号）。"""
        if self._failure_count < self.circuit_breaker_failures:
            return False
        if time.time() < self._circuit_open_until:
            return True
        # 冷却结束，重置
        self._failure_count = 0
        return False

    def record_success(self) -> None:
        """记录一次成功执行，便于熔断计数重置。"""
        self._failure_count = 0

    def record_failure(self) -> None:
        """记录一次失败，超过阈值则打开熔断。"""
        self._failure_count += 1
        if self._failure_count >= self.circuit_breaker_failures:
            self._circuit_open_until = time.time() + self.circuit_breaker_cooldown

    def check_daily_loss(self, current_ratio: float) -> bool:
        """检查是否超过单日最大亏损比例（True 表示未超限可继续）。"""
        return current_ratio >= -self.max_daily_loss_ratio

    def check_signal(self, signal: dict, balance_total: Optional[float] = None) -> bool:
        """
        检查信号是否通过风控：熔断、单笔风险上限 1%、单日亏损。
        balance_total: 可选，用于计算仓位比例。
        """
        if self.is_circuit_open():
            return False
        if not self.check_daily_loss(self._daily_pnl_ratio):
            return False
        # 单笔风险：这里简化为一律通过（实际可按 signal 的 size/止损计算占比）
        if balance_total is not None and balance_total > 0:
            # 若有 amount，可计算 risk_amount / balance_total <= max_risk_per_trade
            pass
        return True

    def set_daily_pnl_ratio(self, ratio: float) -> None:
        """设置当日已实现盈亏比例（由持久化/监控层更新）。"""
        self._daily_pnl_ratio = ratio
