# -*- coding: utf-8 -*-
"""
持久化层：审计日志、信号与订单记录落库（SQLAlchemy + SQLite/可选其他）。
"""

import os
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from sqlalchemy import create_engine, text
from sqlalchemy.orm import declarative_base, sessionmaker

Base = declarative_base()

# 默认 SQLite 路径（与 config 一致）
DEFAULT_DB_URL = os.getenv("DATABASE_URL", "sqlite:///./data/audit.db")


def _ensure_data_dir(url: str) -> str:
    """若为 SQLite，确保 data 目录存在。"""
    if url.startswith("sqlite"):
        path = url.replace("sqlite:///", "").split("?")[0]
        dir_path = Path(path).parent
        dir_path.mkdir(parents=True, exist_ok=True)
    return url


class PersistenceLayer:
    """持久化层：审计表、信号表、订单表（简化版单表审计）。"""

    def __init__(self, database_url: Optional[str] = None):
        url = database_url or DEFAULT_DB_URL
        url = _ensure_data_dir(url)
        self.engine = create_engine(url, echo=False)
        self.Session = sessionmaker(bind=self.engine, autoflush=True)
        self._init_schema()

    def _init_schema(self) -> None:
        """创建审计表（若不存在）。"""
        with self.engine.begin() as conn:
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS audit_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts TEXT NOT NULL,
                    action TEXT NOT NULL,
                    payload TEXT,
                    extra TEXT
                )
            """))

    def audit(self, action: str, payload: Any = None, extra: Optional[str] = None) -> None:
        """写入审计日志。"""
        session = self.Session()
        try:
            import json
            session.execute(
                text(
                    "INSERT INTO audit_log (ts, action, payload, extra) VALUES (:ts, :action, :payload, :extra)"
                ),
                {
                    "ts": datetime.utcnow().isoformat(),
                    "action": action,
                    "payload": json.dumps(payload, ensure_ascii=False) if payload is not None else None,
                    "extra": extra,
                },
            )
            session.commit()
        finally:
            session.close()

    def get_recent_audit(self, limit: int = 100) -> list:
        """供控制台：最近审计记录。"""
        session = self.Session()
        try:
            r = session.execute(
                text("SELECT ts, action, payload, extra FROM audit_log ORDER BY id DESC LIMIT :n"),
                {"n": limit},
            )
            return [{"ts": row[0], "action": row[1], "payload": row[2], "extra": row[3]} for row in r]
        finally:
            session.close()
