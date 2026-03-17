# -*- coding: utf-8 -*-
"""
监控层：Prometheus 指标、延迟监控、错误计数、Kill Switch 状态。
"""

import os
import time
from typing import Optional

try:
    from prometheus_client import Counter, Gauge, start_http_server
    PROMETHEUS_AVAILABLE = True
except ImportError:
    PROMETHEUS_AVAILABLE = False

# 指标
_signals_total: Optional[Counter] = None
_orders_total: Optional[Counter] = None
_latency_ms: Optional[Gauge] = None
_errors_total: Optional[Counter] = None
_circuit_open: Optional[Gauge] = None
_http_started = False


def _ensure_metrics() -> None:
    global _signals_total, _orders_total, _latency_ms, _errors_total, _circuit_open
    if not PROMETHEUS_AVAILABLE or _signals_total is not None:
        return
    _signals_total = Counter("cqeb_signals_total", "Total signals", ["side"])
    _orders_total = Counter("cqeb_orders_total", "Total orders", ["side", "paper"])
    _latency_ms = Gauge("cqeb_latency_ms", "API latency ms")
    _errors_total = Counter("cqeb_errors_total", "Total errors")
    _circuit_open = Gauge("cqeb_circuit_breaker_open", "Circuit breaker open (1=open)")


class MonitoringLayer:
    """监控层：启动 Prometheus HTTP、记录延迟与错误。"""

    def __init__(self):
        self._port = int(os.getenv("PROMETHEUS_PORT", "9090"))
        self._started = False

    def start(self) -> None:
        """启动 Prometheus HTTP 服务（仅内网）。"""
        global _http_started
        _ensure_metrics()
        if not PROMETHEUS_AVAILABLE or _http_started:
            return
        try:
            start_http_server(self._port)
            _http_started = True
        except Exception:
            pass

    def stop(self) -> None:
        """可在此关闭 HTTP（prometheus_client 无显式 stop）。"""
        pass

    def record_signal(self, side: str) -> None:
        """记录一次信号。"""
        _ensure_metrics()
        if _signals_total:
            _signals_total.labels(side=side).inc()

    def record_order(self, side: str, paper: bool) -> None:
        """记录一次下单。"""
        _ensure_metrics()
        if _orders_total:
            _orders_total.labels(side=side, paper=str(paper)).inc()

    def record_latency_ms(self, ms: float) -> None:
        """记录 API 延迟（毫秒）。"""
        _ensure_metrics()
        if _latency_ms is not None:
            _latency_ms.set(ms)

    def record_error(self, message: str = "") -> None:
        """记录错误。"""
        _ensure_metrics()
        if _errors_total:
            _errors_total.inc()

    def set_circuit_open(self, open: bool) -> None:
        """设置熔断器状态。"""
        _ensure_metrics()
        if _circuit_open is not None:
            _circuit_open.set(1 if open else 0)
