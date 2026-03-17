# -*- coding: utf-8 -*-
"""风控层简单单元测试。"""

import pytest
from src.risk_layer import RiskLayer


def test_risk_layer_default():
    rl = RiskLayer(config={})
    assert rl.max_risk_per_trade == 0.01
    assert rl.check_signal({"symbol": "BTC/USDT", "side": "buy"}) is True


def test_circuit_breaker():
    rl = RiskLayer(config={"risk": {"circuit_breaker_failures": 2, "circuit_breaker_cooldown": 1}})
    assert rl.is_circuit_open() is False
    rl.record_failure()
    rl.record_failure()
    assert rl.is_circuit_open() is True
