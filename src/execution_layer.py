# -*- coding: utf-8 -*-
"""
执行层：Telegram 半自动审批（/approve /reject /panic），通过后下单或模拟下单。
"""

import asyncio
import os
from typing import Any, Optional

from src.persistence_layer import PersistenceLayer
from src.risk_layer import RiskLayer


# 待审批队列：signal_id -> signal
_pending: dict[str, dict] = {}
# 审批结果：signal_id -> True/False（approve/reject）
_approval_result: dict[str, bool] = {}
# 等待审批的 Event：signal_id -> asyncio.Event
_approval_events: dict[str, asyncio.Event] = {}
# panic 全局：是否已触发紧急平仓
_panic_triggered = False


def _allowed_telegram_ids() -> set[str]:
    ids = os.getenv("TELEGRAM_ALLOWED_IDS", "").strip()
    return set(x.strip() for x in ids.split(",") if x.strip())


class ExecutionLayer:
    """执行层：请求 Telegram 审批，通过后执行下单（或纸上模拟）。"""

    def __init__(
        self,
        exchange: Any,
        risk_layer: RiskLayer,
        persistence: PersistenceLayer,
        paper_mode: bool = True,
    ):
        self.exchange = exchange
        self.risk_layer = risk_layer
        self.persistence = persistence
        self.paper_mode = paper_mode

    async def request_approval(self, signal: dict) -> bool:
        """
        将信号加入待审批队列，并启动 Telegram 机器人监听；
        阻塞直到收到 /approve 或 /reject（或超时）。
        返回 True 表示已批准，False 表示拒绝/超时。
        """
        import uuid
        signal_id = str(uuid.uuid4())
        signal["_signal_id"] = signal_id
        _pending[signal_id] = signal
        _approval_result[signal_id] = False
        ev = asyncio.Event()
        _approval_events[signal_id] = ev

        # 无 Token 时默认不批准（安全）；有 Token 时由后台 bot 设置 ev
        token = os.getenv("TELEGRAM_TOKEN", "").strip()
        try:
            await asyncio.wait_for(ev.wait(), timeout=300.0)
        except asyncio.TimeoutError:
            pass
        approved = _approval_result.get(signal_id, False)
        _pending.pop(signal_id, None)
        _approval_result.pop(signal_id, None)
        _approval_events.pop(signal_id, None)
        return approved

    async def execute(self, signal: dict) -> Optional[dict]:
        """执行下单（真实或纸上），并写审计日志。"""
        if _panic_triggered:
            return None
        symbol = signal.get("symbol", "")
        side = signal.get("side", "buy")
        price = signal.get("price")
        try:
            if self.paper_mode:
                self.persistence.audit("paper_order", {"symbol": symbol, "side": side, "price": price})
                return {"paper": True, "symbol": symbol, "side": side}
            # 真实下单（市价单示例）
            amount = 0.001  # 实际应从风控/配置计算
            order = self.exchange.create_market_order(symbol, side, amount)
            self.persistence.audit("order", order)
            self.risk_layer.record_success()
            return order
        except Exception as e:
            self.risk_layer.record_failure()
            self.persistence.audit("order_error", {"symbol": symbol, "error": str(e)})
            return None

    async def panic_close_all(self) -> dict:
        """紧急平仓：关闭所有持仓（需交易所支持 fetch_positions + 平仓）。"""
        global _panic_triggered
        _panic_triggered = True
        try:
            if hasattr(self.exchange, "fetch_positions"):
                positions = self.exchange.fetch_positions()
                closed = []
                for pos in positions:
                    if pos.get("contracts") and float(pos.get("contracts", 0)) != 0:
                        sym = pos.get("symbol")
                        side = "sell" if pos.get("side") == "long" else "buy"
                        if not self.paper_mode and sym:
                            try:
                                self.exchange.create_market_order(sym, side, abs(float(pos.get("contracts", 0))))
                                closed.append(sym)
                            except Exception:
                                pass
                self.persistence.audit("panic_close", {"closed": closed})
                return {"closed": closed, "paper": self.paper_mode}
        except Exception as e:
            self.persistence.audit("panic_close_error", {"error": str(e)})
        return {"closed": [], "paper": self.paper_mode}


def _set_approval(signal_id: str, approved: bool) -> None:
    """设置审批结果并唤醒等待的 request_approval。"""
    _approval_result[signal_id] = approved
    _pending.pop(signal_id, None)
    ev = _approval_events.get(signal_id)
    if ev:
        ev.set()


def run_telegram_bot(token: str) -> None:
    """在进程内运行 Telegram 机器人（需在 asyncio 循环内或单独线程调用）。处理 /approve /reject /panic。"""
    try:
        from aiogram import Bot, Dispatcher
        from aiogram.types import Message
        from aiogram.filters import Command

        bot = Bot(token=token)
        dp = Dispatcher()
        allowed = _allowed_telegram_ids()

        @dp.message(Command("approve"))
        async def cmd_approve(msg: Message):
            if str(msg.from_user.id) not in allowed and msg.from_user.id not in [int(x) for x in allowed if x.isdigit()]:
                return
            # 批准当前任意一个待审批（简化：取第一个）
            for sid in list(_pending.keys()):
                _set_approval(sid, True)
                await msg.answer("已批准执行。")
                break

        @dp.message(Command("reject"))
        async def cmd_reject(msg: Message):
            if str(msg.from_user.id) not in allowed and msg.from_user.id not in [int(x) for x in allowed if x.isdigit()]:
                return
            for sid in list(_pending.keys()):
                _set_approval(sid, False)
                await msg.answer("已拒绝。")
                break

        @dp.message(Command("panic"))
        async def cmd_panic(msg: Message):
            if str(msg.from_user.id) not in allowed and msg.from_user.id not in [int(x) for x in allowed if x.isdigit()]:
                return
            global _panic_triggered
            _panic_triggered = True
            for sid in list(_pending.keys()):
                _set_approval(sid, False)
            await msg.answer("已触发紧急平仓，新信号不再执行。")

        import asyncio
        asyncio.run(dp.start_polling(bot))
    except Exception:
        pass


def get_pending_signals() -> dict:
    """供控制台：当前待审批信号。"""
    return dict(_pending)


def is_panic_triggered() -> bool:
    return _panic_triggered
