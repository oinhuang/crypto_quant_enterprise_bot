# -*- coding: utf-8 -*-
"""
策略层：基于 K 线做简单技术分析，产出买卖信号（可替换为更复杂策略）。
"""

from typing import Any, List, Optional


class StrategyLayer:
    """策略层：输入 K 线，输出信号 dict（symbol, side, reason, 等）。"""

    def analyze(
        self,
        symbol: str,
        ohlcv: List[list],
        timeframe: str,
    ) -> Optional[dict]:
        """
        分析 K 线，若产生信号则返回 dict，否则返回 None。
        ohlcv: [(ts, o, h, l, c, v), ...]，按时间升序。
        """
        if not ohlcv or len(ohlcv) < 20:
            return None
        try:
            import pandas as pd
            df = pd.DataFrame(
                ohlcv,
                columns=["timestamp", "open", "high", "low", "close", "volume"],
            )
            df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms")
            df = df.set_index("timestamp")

            # 简单均线：短期上穿长期做多，下穿做空（示例逻辑）
            fast = 9
            slow = 21
            if len(df) < slow:
                return None
            df["ema_fast"] = df["close"].ewm(span=fast, adjust=False).mean()
            df["ema_slow"] = df["close"].ewm(span=slow, adjust=False).mean()
            last = df.iloc[-1]
            prev = df.iloc[-2]
            ema_fast_last, ema_slow_last = last["ema_fast"], last["ema_slow"]
            ema_fast_prev, ema_slow_prev = prev["ema_fast"], prev["ema_slow"]

            # 金叉
            if ema_fast_prev <= ema_slow_prev and ema_fast_last > ema_slow_last:
                return {
                    "symbol": symbol,
                    "side": "buy",
                    "reason": f"EMA{fast}/EMA{slow} 金叉",
                    "timeframe": timeframe,
                    "price": float(last["close"]),
                }
            # 死叉
            if ema_fast_prev >= ema_slow_prev and ema_fast_last < ema_slow_last:
                return {
                    "symbol": symbol,
                    "side": "sell",
                    "reason": f"EMA{fast}/EMA{slow} 死叉",
                    "timeframe": timeframe,
                    "price": float(last["close"]),
                }
            return None
        except Exception:
            return None
