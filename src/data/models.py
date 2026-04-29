"""数据模型定义模块。

包含系统中所有核心数据结构：网络接口、数据包包装、解析结果、
告警规则/记录、统计快照等。
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple
from enum import Enum


# ============================================================
# 枚举类型
# ============================================================

class AlertLevel(Enum):
    """告警级别"""

    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


class CaptureState(Enum):
    """捕获状态"""

    IDLE = "idle"
    RUNNING = "running"
    PAUSED = "paused"


# ============================================================
# 网络接口
# ============================================================

@dataclass
class NetworkInterface:
    """网络接口信息。"""

    name: str
    display_name: str
    ip_address: str = ""
    mac_address: str = ""
    is_up: bool = True

    def __str__(self) -> str:
        label = self.display_name or self.name
        if self.ip_address:
            label += f" ({self.ip_address})"
        return label


# ============================================================
# 数据包相关
# ============================================================

@dataclass
class PacketWrapper:
    """捕获的原始数据包轻量包装，用于线程间传递。"""

    timestamp: float
    raw_data: bytes
    length: int
    interface: str


@dataclass
class ApplicationLayer:
    """应用层协议解析结果。"""

    protocol: str
    details: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ParsedPacket:
    """解析后的结构化数据包。"""

    # 基础信息
    timestamp: float = 0.0
    length: int = 0

    # L2 信息
    src_mac: str = ""
    dst_mac: str = ""
    ethertype: int = 0

    # L3 信息
    src_ip: str = ""
    dst_ip: str = ""
    ip_version: int = 4
    ttl: int = 0
    protocol_l3: str = ""

    # L4 信息
    protocol_l4: str = ""
    src_port: int = 0
    dst_port: int = 0
    tcp_flags: str = ""

    # L7 信息（按需填充）
    application_layer: Optional[ApplicationLayer] = None

    # 元信息
    parse_time_us: int = 0
    parse_depth: str = "fast"
    truncated: bool = False

    @property
    def protocol_display(self) -> str:
        """用于 UI 显示的协议名称。"""
        if self.application_layer:
            return self.application_layer.protocol
        if self.protocol_l4:
            return self.protocol_l4
        if self.protocol_l3:
            return self.protocol_l3
        return "UNKNOWN"

    @property
    def info_display(self) -> str:
        """用于 UI 数据包列表的信息列。"""
        if self.application_layer:
            details = self.application_layer.details
            proto = self.application_layer.protocol
            if proto == "DNS":
                qname = details.get("qname", "")
                return f"DNS Query: {qname}" if details.get("qr") == 0 else f"DNS Response: {qname}"
            if proto == "HTTP":
                method = details.get("method", "")
                uri = details.get("uri", "")
                status = details.get("status_code", "")
                if method:
                    return f"HTTP {method} {uri}"
                if status:
                    return f"HTTP {status} {uri}"
            if proto == "ARP":
                op = details.get("op", "")
                return f"ARP {op}"
        if self.protocol_l4 == "TCP":
            flags = self.tcp_flags
            return f"{self.src_port} → {self.dst_port} [{flags}]"
        if self.protocol_l4 == "UDP":
            return f"{self.src_port} → {self.dst_port}"
        return ""


# ============================================================
# 告警相关
# ============================================================

@dataclass
class AlertRule:
    """告警规则定义。"""

    id: str = ""
    name: str = ""
    description: str = ""
    enabled: bool = True

    # 匹配条件
    field: str = ""
    operator: str = "gt"
    threshold: Any = None

    # 告警配置
    level: str = "warning"
    cooldown_seconds: int = 60
    message_template: str = ""

    def format_message(self, context: Optional[Dict[str, Any]] = None) -> str:
        """格式化告警消息。"""
        if self.message_template:
            try:
                return self.message_template.format(**(context or {}))
            except (KeyError, IndexError):
                pass
        return f"[{self.level.upper()}] {self.name}: {self.field} {self.operator} {self.threshold}"


@dataclass
class Alert:
    """告警记录。"""

    id: str = ""
    timestamp: float = 0.0
    rule_id: str = ""
    rule_name: str = ""
    level: str = "warning"
    message: str = ""
    details: Dict[str, Any] = field(default_factory=dict)
    acknowledged: bool = False


# ============================================================
# 统计相关
# ============================================================

@dataclass
class StatisticsSnapshot:
    """统计数据快照，用于 UI 渲染。"""

    timestamp: float = 0.0
    duration: float = 0.0

    # 总量统计
    total_packets: int = 0
    total_bytes: int = 0

    # 实时速率
    bytes_per_second: float = 0.0
    packets_per_second: float = 0.0

    # 协议分布
    protocol_distribution: Dict[str, int] = field(default_factory=dict)

    # IP 排行
    top_src_ips: List[Tuple[str, int]] = field(default_factory=list)
    top_dst_ips: List[Tuple[str, int]] = field(default_factory=list)

    # 端口排行
    top_src_ports: List[Tuple[int, int]] = field(default_factory=list)
    top_dst_ports: List[Tuple[int, int]] = field(default_factory=list)

    # 速率历史
    rate_history: List[Tuple[float, float]] = field(default_factory=list)


# ============================================================
# 捕获会话
# ============================================================

@dataclass
class CaptureSession:
    """一次捕获会话的元数据。"""

    id: str = ""
    start_time: float = 0.0
    end_time: Optional[float] = None
    interface: str = ""
    bpf_filter: str = ""
    packet_count: int = 0
