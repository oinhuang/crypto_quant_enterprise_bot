#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
crypto_quant_enterprise_bot - 主入口
7 层架构协调：数据层 → 策略层 → 风控层 → 执行层（含 Telegram 审批）→ 持久化 → 监控
可在 Ubuntu 24.04 VPS 上直接运行或通过 Docker 启动。
"""

import asyncio
import os
import sys
from pathlib import Path

# 确保项目根在 path 中
sys.path.insert(0, str(Path(__file__).resolve().parent))

from dotenv import load_dotenv
load_dotenv()


async def run_bot():
    """异步主循环：加载配置、初始化各层、运行策略与执行流程。"""
    from src.exchange_wrapper import get_exchange
    from src.data_layer import DataLayer
    from src.strategy_layer import StrategyLayer
    from src.risk_layer import RiskLayer
    from src.execution_layer import ExecutionLayer, run_telegram_bot
    from src.persistence_layer import PersistenceLayer
    from src.monitoring_layer import MonitoringLayer

    exchange_id = os.getenv("EXCHANGE_ID", "binance").strip().lower()
    paper = os.getenv("PAPER_MODE", "true").strip().lower() in ("1", "true", "yes")

    # 后台启动 Telegram 机器人（半自动审批）
    token = os.getenv("TELEGRAM_TOKEN", "").strip()
    if token:
        import threading
        t = threading.Thread(target=lambda: run_telegram_bot(token), daemon=True)
        t.start()

    # 初始化各层
    exchange = get_exchange(exchange_id)
    data_layer = DataLayer(exchange)
    strategy_layer = StrategyLayer()
    risk_layer = RiskLayer()
    persistence = PersistenceLayer()
    monitoring = MonitoringLayer()

    execution = ExecutionLayer(
        exchange=exchange,
        risk_layer=risk_layer,
        persistence=persistence,
        paper_mode=paper,
    )

    # 启动监控
    monitoring.start()

    try:
        # 拉取 K 线 → 策略信号 → 风控 → 等待 Telegram 审批 → 执行
        while True:
            try:
                signals = await data_layer.fetch_and_analyze()
                for sig in signals:
                    if risk_layer.check_signal(sig):
                        approved = await execution.request_approval(sig)
                        if approved:
                            await execution.execute(sig)
                await asyncio.sleep(60)
            except Exception as e:
                monitoring.record_error(str(e))
                await asyncio.sleep(30)
    finally:
        monitoring.stop()


def main():
    """同步入口，启动 asyncio 主循环。"""
    asyncio.run(run_bot())


if __name__ == "__main__":
    main()
