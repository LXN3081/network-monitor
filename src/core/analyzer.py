"""流量分析模块。

基于解析后的数据包进行实时流量统计计算，
为可视化模块和告警模块提供数据支撑。
"""

import logging
import threading
import time
from abc import ABC, abstractmethod
from collections import Counter, deque
from typing import Dict, List, Optional, Tuple

from src.data.models import ParsedPacket, StatisticsSnapshot

logger = logging.getLogger(__name__)


class IStatistics(ABC):
    """统计模块抽象接口。"""

    @abstractmethod
    def update(self, packet: ParsedPacket) -> None:
        """接收新数据包，更新统计。"""

    @abstractmethod
    def get_snapshot(self) -> StatisticsSnapshot:
        """获取当前统计数据快照。"""

    @abstractmethod
    def reset(self) -> None:
        """重置所有统计数据。"""

    @abstractmethod
    def get_top_n(self, field: str, n: int = 10) -> List[Tuple[str, int]]:
        """获取指定字段的 Top N 排行。"""


class RateTracker:
    """基于滑动窗口的速率追踪器。"""

    def __init__(self, window_seconds: int = 5):
        """初始化速率追踪器。

        Args:
            window_seconds: 滑动窗口大小（秒）
        """
        self.window = window_seconds
        self._samples: deque = deque()

    def add_sample(self, timestamp: float, bytes_count: int, packet_count: int) -> None:
        """添加采样点。"""
        self._samples.append((timestamp, bytes_count, packet_count))
        self._evict_old(timestamp)

    def get_rate(self) -> Tuple[float, float]:
        """计算当前速率。

        Returns:
            (bytes_per_second, packets_per_second)
        """
        if len(self._samples) < 2:
            return 0.0, 0.0

        total_bytes = sum(s[1] for s in self._samples)
        total_packets = sum(s[2] for s in self._samples)
        duration = self._samples[-1][0] - self._samples[0][0]

        if duration <= 0:
            return 0.0, 0.0

        return total_bytes / duration, total_packets / duration

    def _evict_old(self, current_time: float) -> None:
        """清除窗口外的旧数据。"""
        cutoff = current_time - self.window
        while self._samples and self._samples[0][0] < cutoff:
            self._samples.popleft()


class StatisticsModule(IStatistics):
    """流量统计模块。

    维护多维度计数器，支持实时速率计算和 Top N 排行。
    线程安全：所有写操作通过 Lock 保护。
    """

    def __init__(
        self,
        rate_window: int = 5,
        rate_history_length: int = 300,
        top_n: int = 10,
    ):
        """初始化统计模块。

        Args:
            rate_window: 速率计算滑动窗口（秒）
            rate_history_length: 速率历史采样点数
            top_n: Top N 排行数量
        """
        self._lock = threading.Lock()
        self._start_time: Optional[float] = None

        # 总量
        self._total_packets = 0
        self._total_bytes = 0

        # 多维度计数器
        self._protocol_counter: Counter = Counter()
        self._src_ip_counter: Counter = Counter()
        self._dst_ip_counter: Counter = Counter()
        self._src_port_counter: Counter = Counter()
        self._dst_port_counter: Counter = Counter()

        # 速率追踪
        self._rate_tracker = RateTracker(window_seconds=rate_window)
        self._rate_history: deque = deque(maxlen=rate_history_length)
        self._last_rate_sample_time: float = 0
        self._last_rate_sample_bytes: int = 0
        self._last_rate_sample_packets: int = 0

        self._top_n = top_n

    def update(self, packet: ParsedPacket) -> None:
        """接收解析后的数据包，更新各维度统计。"""
        with self._lock:
            if self._start_time is None:
                self._start_time = packet.timestamp

            self._total_packets += 1
            self._total_bytes += packet.length

            # 协议分布
            proto = packet.protocol_display
            self._protocol_counter[proto] += 1

            # IP 排行（按字节数）
            if packet.src_ip:
                self._src_ip_counter[packet.src_ip] += packet.length
            if packet.dst_ip:
                self._dst_ip_counter[packet.dst_ip] += packet.length

            # 端口排行
            if packet.src_port:
                self._src_port_counter[packet.src_port] += 1
            if packet.dst_port:
                self._dst_port_counter[packet.dst_port] += 1

            # 速率采样（每秒一次）
            now = time.time()
            if now - self._last_rate_sample_time >= 1.0:
                delta_bytes = self._total_bytes - self._last_rate_sample_bytes
                delta_packets = self._total_packets - self._last_rate_sample_packets
                self._rate_tracker.add_sample(now, delta_bytes, delta_packets)

                bps, pps = self._rate_tracker.get_rate()
                self._rate_history.append((now, bps))

                self._last_rate_sample_time = now
                self._last_rate_sample_bytes = self._total_bytes
                self._last_rate_sample_packets = self._total_packets

    def get_snapshot(self) -> StatisticsSnapshot:
        """获取统计数据快照（线程安全深拷贝）。"""
        with self._lock:
            bps, pps = self._rate_tracker.get_rate()

            return StatisticsSnapshot(
                timestamp=time.time(),
                duration=(time.time() - self._start_time) if self._start_time else 0,
                total_packets=self._total_packets,
                total_bytes=self._total_bytes,
                bytes_per_second=bps,
                packets_per_second=pps,
                protocol_distribution=dict(self._protocol_counter.most_common()),
                top_src_ips=self._src_ip_counter.most_common(self._top_n),
                top_dst_ips=self._dst_ip_counter.most_common(self._top_n),
                top_src_ports=self._src_port_counter.most_common(self._top_n),
                top_dst_ports=self._dst_port_counter.most_common(self._top_n),
                rate_history=list(self._rate_history),
            )

    def reset(self) -> None:
        """重置所有统计数据。"""
        with self._lock:
            self._start_time = None
            self._total_packets = 0
            self._total_bytes = 0
            self._protocol_counter.clear()
            self._src_ip_counter.clear()
            self._dst_ip_counter.clear()
            self._src_port_counter.clear()
            self._dst_port_counter.clear()
            self._rate_tracker = RateTracker()
            self._rate_history.clear()
            self._last_rate_sample_time = 0
            self._last_rate_sample_bytes = 0
            self._last_rate_sample_packets = 0

    def get_top_n(self, field: str, n: int = 10) -> List[Tuple[str, int]]:
        """获取指定字段的 Top N 排行。

        Args:
            field: 统计字段，支持 protocol/src_ip/dst_ip/src_port/dst_port
            n: Top 数量

        Returns:
            按计数值降序排列的 (键, 计数) 列表

        Raises:
            ValueError: field 不在支持的字段列表中
        """
        counter_map = {
            "protocol": self._protocol_counter,
            "src_ip": self._src_ip_counter,
            "dst_ip": self._dst_ip_counter,
            "src_port": self._src_port_counter,
            "dst_port": self._dst_port_counter,
        }

        if field not in counter_map:
            raise ValueError(f"Unsupported field: {field}. Supported: {list(counter_map.keys())}")

        with self._lock:
            return counter_map[field].most_common(n)
