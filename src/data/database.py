"""数据库操作模块。

封装 SQLite 数据库的初始化、CRUD 操作、批量插入和归档策略。
"""

import json
import logging
import sqlite3
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from src.data.models import Alert, AlertRule, CaptureSession

logger = logging.getLogger(__name__)


class Database:
    """SQLite 数据库操作封装。"""

    def __init__(self, db_path: Optional[str] = None):
        """初始化数据库连接。

        Args:
            db_path: 数据库文件路径。None 则使用默认路径。
        """
        if db_path is None:
            db_path = str(Path.home() / ".network_monitor" / "monitor.db")

        self.db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)

        self._conn: Optional[sqlite3.Connection] = None
        self._connect()
        self._init_tables()

    def _connect(self) -> None:
        """建立数据库连接。"""
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        # 启用 WAL 模式提升并发读性能
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA synchronous=NORMAL")

    def _init_tables(self) -> None:
        """初始化数据库表结构。"""
        cursor = self._conn.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS packets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp REAL NOT NULL,
                src_ip TEXT DEFAULT '',
                dst_ip TEXT DEFAULT '',
                src_port INTEGER DEFAULT 0,
                dst_port INTEGER DEFAULT 0,
                protocol_l3 TEXT DEFAULT '',
                protocol_l4 TEXT DEFAULT '',
                length INTEGER DEFAULT 0,
                tcp_flags TEXT DEFAULT '',
                capture_session_id TEXT DEFAULT '',
                parse_depth TEXT DEFAULT 'fast'
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS alerts (
                id TEXT PRIMARY KEY,
                timestamp REAL NOT NULL,
                rule_id TEXT NOT NULL,
                rule_name TEXT NOT NULL,
                level TEXT NOT NULL,
                message TEXT DEFAULT '',
                details TEXT DEFAULT '{}',
                acknowledged INTEGER DEFAULT 0
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS alert_rules (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                description TEXT DEFAULT '',
                enabled INTEGER DEFAULT 1,
                field TEXT NOT NULL,
                operator TEXT NOT NULL,
                threshold TEXT NOT NULL,
                level TEXT DEFAULT 'warning',
                cooldown_seconds INTEGER DEFAULT 60,
                message_template TEXT DEFAULT ''
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS capture_sessions (
                id TEXT PRIMARY KEY,
                start_time REAL NOT NULL,
                end_time REAL,
                interface TEXT DEFAULT '',
                bpf_filter TEXT DEFAULT '',
                packet_count INTEGER DEFAULT 0
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS config (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL,
                description TEXT DEFAULT ''
            )
        """)

        # 创建索引
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_packets_timestamp ON packets(timestamp)"
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_alerts_timestamp ON alerts(timestamp)"
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_alerts_level ON alerts(level, timestamp)"
        )

        self._conn.commit()

    # ============================================================
    # 数据包操作
    # ============================================================

    def insert_packets_batch(self, packets: List[Dict[str, Any]]) -> None:
        """批量插入数据包元数据。

        Args:
            packets: 数据包字典列表
        """
        if not packets:
            return

        cursor = self._conn.cursor()
        cursor.executemany(
            """INSERT INTO packets
               (timestamp, src_ip, dst_ip, src_port, dst_port,
                protocol_l3, protocol_l4, length, tcp_flags,
                capture_session_id, parse_depth)
               VALUES (:timestamp, :src_ip, :dst_ip, :src_port, :dst_port,
                       :protocol_l3, :protocol_l4, :length, :tcp_flags,
                       :capture_session_id, :parse_depth)""",
            packets,
        )
        self._conn.commit()

    def query_packets(
        self,
        limit: int = 100,
        offset: int = 0,
        protocol: Optional[str] = None,
        src_ip: Optional[str] = None,
        dst_ip: Optional[str] = None,
        start_time: Optional[float] = None,
        end_time: Optional[float] = None,
    ) -> List[Dict[str, Any]]:
        """查询数据包元数据。

        Args:
            limit: 返回条数上限
            offset: 偏移量
            protocol: 按协议过滤
            src_ip: 按源 IP 过滤
            dst_ip: 按目的 IP 过滤
            start_time: 起始时间戳
            end_time: 结束时间戳

        Returns:
            数据包字典列表
        """
        conditions = []
        params: List[Any] = []

        if protocol:
            conditions.append("protocol_l4 = ?")
            params.append(protocol)
        if src_ip:
            conditions.append("src_ip = ?")
            params.append(src_ip)
        if dst_ip:
            conditions.append("dst_ip = ?")
            params.append(dst_ip)
        if start_time is not None:
            conditions.append("timestamp >= ?")
            params.append(start_time)
        if end_time is not None:
            conditions.append("timestamp <= ?")
            params.append(end_time)

        where = " AND ".join(conditions) if conditions else "1=1"
        params.extend([limit, offset])

        cursor = self._conn.cursor()
        cursor.execute(
            f"SELECT * FROM packets WHERE {where} ORDER BY timestamp DESC LIMIT ? OFFSET ?",
            params,
        )
        rows = cursor.fetchall()
        return [dict(row) for row in rows]

    def get_packet_count(self) -> int:
        """获取数据包总数。"""
        cursor = self._conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM packets")
        return cursor.fetchone()[0]

    # ============================================================
    # 告警规则操作
    # ============================================================

    def save_alert_rule(self, rule: AlertRule) -> None:
        """保存或更新告警规则。"""
        cursor = self._conn.cursor()
        cursor.execute(
            """INSERT OR REPLACE INTO alert_rules
               (id, name, description, enabled, field, operator, threshold,
                level, cooldown_seconds, message_template)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                rule.id,
                rule.name,
                rule.description,
                int(rule.enabled),
                rule.field,
                rule.operator,
                str(rule.threshold),
                rule.level,
                rule.cooldown_seconds,
                rule.message_template,
            ),
        )
        self._conn.commit()

    def delete_alert_rule(self, rule_id: str) -> bool:
        """删除告警规则。

        Returns:
            是否成功删除
        """
        cursor = self._conn.cursor()
        cursor.execute("DELETE FROM alert_rules WHERE id = ?", (rule_id,))
        self._conn.commit()
        return cursor.rowcount > 0

    def load_alert_rules(self) -> List[AlertRule]:
        """加载所有告警规则。"""
        cursor = self._conn.cursor()
        cursor.execute("SELECT * FROM alert_rules")
        rows = cursor.fetchall()
        rules = []
        for row in rows:
            rules.append(
                AlertRule(
                    id=row["id"],
                    name=row["name"],
                    description=row["description"],
                    enabled=bool(row["enabled"]),
                    field=row["field"],
                    operator=row["operator"],
                    threshold=row["threshold"],
                    level=row["level"],
                    cooldown_seconds=row["cooldown_seconds"],
                    message_template=row["message_template"],
                )
            )
        return rules

    # ============================================================
    # 告警记录操作
    # ============================================================

    def save_alert(self, alert: Alert) -> None:
        """保存告警记录。"""
        cursor = self._conn.cursor()
        cursor.execute(
            """INSERT OR REPLACE INTO alerts
               (id, timestamp, rule_id, rule_name, level, message, details, acknowledged)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                alert.id,
                alert.timestamp,
                alert.rule_id,
                alert.rule_name,
                alert.level,
                alert.message,
                json.dumps(alert.details, ensure_ascii=False),
                int(alert.acknowledged),
            ),
        )
        self._conn.commit()

    def query_alerts(
        self,
        level: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[Alert]:
        """查询告警历史。

        Args:
            level: 按告警级别过滤
            limit: 返回条数上限
            offset: 偏移量

        Returns:
            告警列表
        """
        conditions = []
        params: List[Any] = []

        if level:
            conditions.append("level = ?")
            params.append(level)

        where = " AND ".join(conditions) if conditions else "1=1"
        params.extend([limit, offset])

        cursor = self._conn.cursor()
        cursor.execute(
            f"SELECT * FROM alerts WHERE {where} ORDER BY timestamp DESC LIMIT ? OFFSET ?",
            params,
        )
        rows = cursor.fetchall()
        alerts = []
        for row in rows:
            details = {}
            try:
                details = json.loads(row["details"])
            except (json.JSONDecodeError, TypeError):
                pass

            alerts.append(
                Alert(
                    id=row["id"],
                    timestamp=row["timestamp"],
                    rule_id=row["rule_id"],
                    rule_name=row["rule_name"],
                    level=row["level"],
                    message=row["message"],
                    details=details,
                    acknowledged=bool(row["acknowledged"]),
                )
            )
        return alerts

    # ============================================================
    # 捕获会话操作
    # ============================================================

    def save_capture_session(self, session: CaptureSession) -> None:
        """保存捕获会话。"""
        cursor = self._conn.cursor()
        cursor.execute(
            """INSERT OR REPLACE INTO capture_sessions
               (id, start_time, end_time, interface, bpf_filter, packet_count)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (
                session.id,
                session.start_time,
                session.end_time,
                session.interface,
                session.bpf_filter,
                session.packet_count,
            ),
        )
        self._conn.commit()

    # ============================================================
    # 配置操作
    # ============================================================

    def get_config(self, key: str, default: Any = None) -> Any:
        """获取配置项。"""
        cursor = self._conn.cursor()
        cursor.execute("SELECT value FROM config WHERE key = ?", (key,))
        row = cursor.fetchone()
        if row is None:
            return default
        try:
            return json.loads(row["value"])
        except (json.JSONDecodeError, TypeError):
            return row["value"]

    def set_config(self, key: str, value: Any, description: str = "") -> None:
        """设置配置项。"""
        cursor = self._conn.cursor()
        cursor.execute(
            """INSERT OR REPLACE INTO config (key, value, description)
               VALUES (?, ?, ?)""",
            (key, json.dumps(value, ensure_ascii=False), description),
        )
        self._conn.commit()

    # ============================================================
    # 归档与维护
    # ============================================================

    def archive_old_packets(self, days: int = 7) -> int:
        """归档超过指定天数的数据包。

        Args:
            days: 保留天数

        Returns:
            归档的记录数
        """
        cutoff = time.time() - days * 86400
        cursor = self._conn.cursor()
        cursor.execute("DELETE FROM packets WHERE timestamp < ?", (cutoff,))
        deleted = cursor.rowcount
        self._conn.commit()
        if deleted > 0:
            logger.info("Archived %d packets older than %d days", deleted, days)
        return deleted

    def vacuum(self) -> None:
        """压缩数据库文件。"""
        logger.info("Vacuuming database...")
        self._conn.execute("VACUUM")
        logger.info("Database vacuumed successfully")

    def close(self) -> None:
        """关闭数据库连接。"""
        if self._conn:
            self._conn.close()
            self._conn = None

    def __del__(self) -> None:
        self.close()
