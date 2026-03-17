# -*- coding: utf-8 -*-
"""
交易所封装层：动态多交易所 + Proxy 支持
通过 config / .env 的 EXCHANGE_ID 切换 binance / okx / bybit 等，所有 Key 从环境变量读取。
"""

import os
from typing import Any, Optional

# 使用 ccxt 统一接口（同步版便于与现有代码兼容；可后续改为 ccxt.pro 异步）
import ccxt


def _get_api_credentials(exchange_id: str) -> dict:
    """根据交易所 ID 从环境变量读取 API Key/Secret，永不硬编码。"""
    exchange_id = exchange_id.lower()
    if exchange_id == "binance":
        return {
            "apiKey": os.getenv("BINANCE_API_KEY", "").strip(),
            "secret": os.getenv("BINANCE_API_SECRET", "").strip(),
        }
    if exchange_id == "okx":
        return {
            "apiKey": os.getenv("OKX_API_KEY", "").strip(),
            "secret": os.getenv("OKX_API_SECRET", "").strip(),
            "password": os.getenv("OKX_PASSPHRASE", "").strip(),
        }
    # 其他 CCXT 支持的交易所：通用 KEY/SECRET 或后续按需扩展
    return {
        "apiKey": os.getenv("CCXT_API_KEY", "").strip(),
        "secret": os.getenv("CCXT_API_SECRET", "").strip(),
    }


def _get_proxy() -> Optional[str]:
    """从 .env 读取代理 URL（SOCKS5/HTTP），留空则直连。"""
    url = os.getenv("PROXY_URL", "").strip()
    return url if url else None


def get_exchange(
    exchange_id: Optional[str] = None,
    sandbox: bool = False,
) -> ccxt.Exchange:
    """
    根据 exchange_id 创建 CCXT 交易所实例，支持代理。
    exchange_id: binance / okx / bybit 等，默认从环境变量 EXCHANGE_ID 读取。
    """
    exchange_id = (exchange_id or os.getenv("EXCHANGE_ID", "binance")).strip().lower()
    credentials = _get_api_credentials(exchange_id)
    proxy = _get_proxy()

    # 动态创建交易所类
    if exchange_id not in ccxt.exchanges:
        raise ValueError(f"不支持的交易所: {exchange_id}，可选: {ccxt.exchanges}")

    exchange_class = getattr(ccxt, exchange_id)
    options: dict[str, Any] = {}
    if sandbox:
        options["sandbox"] = True

    config = {
        "apiKey": credentials.get("apiKey"),
        "secret": credentials.get("secret"),
        "options": options,
        "timeout": 30000,
        "enableRateLimit": True,
    }
    if exchange_id == "okx" and credentials.get("password"):
        config["password"] = credentials["password"]
    if proxy:
        config["proxies"] = {
            "http": proxy,
            "https": proxy,
        }

    return exchange_class(config)
