# -*- coding: utf-8 -*-
"""
Streamlit 控制台：实时余额、仓位、信号、K 线图、一键切换交易所、紧急平仓、纸上/真实模式、日志查看。
"""

import os
from pathlib import Path

import streamlit as st

# 项目根加入 path
import sys
_root = str(Path(__file__).resolve().parent.parent.parent)
if _root not in sys.path:
    sys.path.insert(0, _root)

from src.console.utils import load_config, get_exchange_id, get_exchange, get_data_layer, get_persistence
from src.execution_layer import get_pending_signals, is_panic_triggered

st.set_page_config(page_title="量化交易控制台", layout="wide")

st.title("crypto_quant_enterprise_bot 控制台")
config = load_config()
exchange_id = get_exchange_id()

# 侧边栏：交易所切换、纸上/真实、紧急平仓
with st.sidebar:
    st.subheader("运行模式")
    paper_mode = st.toggle("纸上交易（不真实下单）", value=os.getenv("PAPER_MODE", "true").strip().lower() in ("1", "true", "yes"))
    st.caption("修改需在 .env 中设置 PAPER_MODE 后重启生效")

    st.subheader("交易所")
    ex_choice = st.selectbox("当前交易所", ["binance", "okx", "bybit"], index=["binance", "okx", "bybit"].index(exchange_id) if exchange_id in ["binance", "okx", "bybit"] else 0)
    st.caption("切换需在 .env 中设置 EXCHANGE_ID 后重启生效")

    st.divider()
    if is_panic_triggered():
        st.error("已触发紧急平仓，新信号不执行")
    else:
        if st.button("紧急平仓 (Kill Switch)", type="primary"):
            try:
                from src.execution_layer import ExecutionLayer
                from src.risk_layer import RiskLayer
                from src.persistence_layer import PersistenceLayer
                ex = get_exchange()
                rl = RiskLayer(config=config)
                pl = PersistenceLayer()
                el = ExecutionLayer(ex, rl, pl, paper_mode=True)
                import asyncio
                result = asyncio.run(el.panic_close_all())
                st.success(f"已执行: {result}")
            except Exception as e:
                st.exception(e)

# 主区域：余额、仓位、K 线、信号、日志
try:
    exchange = get_exchange()
    data = get_data_layer(exchange)
except Exception as e:
    st.error(f"交易所初始化失败（请检查 .env 中 API Key）: {e}")
    st.stop()

col1, col2, col3 = st.columns(3)
with col1:
    st.subheader("余额摘要")
    bal = data.get_balance_summary()
    if bal:
        for k, v in list(bal.items())[:10]:
            st.metric(k, f"{float(v):.4f}")
    else:
        st.info("无法获取或为空")

with col2:
    st.subheader("持仓摘要")
    pos = data.get_positions_summary()
    if pos:
        for p in pos[:10]:
            st.json(p) if isinstance(p, dict) else st.write(p)
    else:
        st.info("无持仓或交易所不支持")

with col3:
    st.subheader("待审批信号")
    pending = get_pending_signals()
    if pending:
        for sid, sig in pending.items():
            st.json(sig)
    else:
        st.info("暂无待审批")

st.subheader("K 线（最近 100 根）")
symbols = config.get("trading", {}).get("symbols", ["BTC/USDT"])
sym = st.selectbox("选择交易对", symbols, key="kline_sym")
ohlcv = data.fetch_ohlcv(sym, 100)
if ohlcv:
    import pandas as pd
    df = pd.DataFrame(ohlcv, columns=["timestamp", "open", "high", "low", "close", "volume"])
    df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms")
    st.line_chart(df.set_index("timestamp")[["open", "high", "low", "close"]])
else:
    st.warning("暂无 K 线数据")

st.subheader("最近审计日志")
persistence = get_persistence()
logs = persistence.get_recent_audit(50)
if logs:
    for log in logs:
        st.text(f"{log.get('ts')} | {log.get('action')} | {log.get('payload') or ''}")
else:
    st.info("暂无审计记录")
