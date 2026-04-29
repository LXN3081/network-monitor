"""数据包捕获模块。

负责网络数据包的实时捕获、过滤和预处理，是系统的数据入口。
采用双线程架构：CaptureThread 抓包 + 主线程消费。
"""

import logging
import queue
import threading
import time
import uuid
from abc import ABC, abstractmethod
from typing import Callable, List, Optional

from src.data.models import CaptureSession, NetworkInterface, PacketWrapper
from src.utils.exceptions import CaptureError, FilterSyntaxError, InterfaceNotFoundError

logger = logging.getLogger(__name__)


class ICapture(ABC):
    """捕获模块抽象接口。"""

    @abstractmethod
    def start(self, interface: str, bpf_filter: str = "") -> None:
        """启动捕获。"""

    @abstractmethod
    def stop(self) -> None:
        """停止捕获。"""

    @abstractmethod
    def pause(self) -> None:
        """暂停捕获。"""

    @abstractmethod
    def resume(self) -> None:
        """恢复捕获。"""

    @abstractmethod
    def get_interfaces(self) -> List[NetworkInterface]:
        """获取可用网络接口列表。"""

    @abstractmethod
    def export_pcap(self, filepath: str) -> bool:
        """导出捕获数据为 PCAP 格式。"""


class CaptureThread(threading.Thread):
    """抓包线程，运行 scapy.sniff()。"""

    def __init__(
        self,
        interface: str,
        bpf_filter: str,
        packet_queue: queue.Queue,
        stop_event: threading.Event,
        pause_event: threading.Event,
        on_error: Optional[Callable[[Exception], None]] = None,
    ):
        super().__init__(daemon=True)
        self.interface = interface
        self.bpf_filter = bpf_filter
        self.packet_queue = packet_queue
        self.stop_event = stop_event
        self.pause_event = pause_event
        self.on_error = on_error
        self.packet_count = 0
        self._raw_packets = []  # 缓存原始包用于 PCAP 导出

    def run(self) -> None:
        """线程主循环。"""
        try:
            import os
            if os.name == "nt":
                os.environ.setdefault("ProgramFiles", r"C:\Program Files")
                os.environ.setdefault("ProgramFiles(x86)", r"C:\Program Files (x86)")

            from scapy.all import sniff

            logger.info(
                "Capture started on %s (filter: %s)",
                self.interface,
                self.bpf_filter or "none",
            )

            sniff(
                iface=self.interface,
                filter=self.bpf_filter if self.bpf_filter else "",
                prn=self._on_packet,
                stop_filter=lambda _: self.stop_event.is_set(),
                store=False,
            )
        except ImportError:
            if self.on_error:
                self.on_error(CaptureError("scapy is not installed"))
        except Exception as e:
            error_msg = str(e)
            if "filter" in error_msg.lower() or "syntax" in error_msg.lower():
                if self.on_error:
                    self.on_error(FilterSyntaxError(self.bpf_filter, error_msg))
            else:
                if self.on_error:
                    self.on_error(CaptureError(f"Capture failed: {error_msg}"))
        finally:
            logger.info("Capture thread stopped. Total packets: %d", self.packet_count)

    def _on_packet(self, pkt) -> None:
        """scapy sniff 回调，将数据包入队。"""
        if self.stop_event.is_set():
            return

        self.packet_count += 1

        # 缓存原始包用于 PCAP 导出
        self._raw_packets.append(pkt)
        if len(self._raw_packets) > 50000:
            self._raw_packets = self._raw_packets[-25000:]

        # 包装为 PacketWrapper 入队
        wrapper = PacketWrapper(
            timestamp=time.time(),
            raw_data=bytes(pkt),
            length=len(pkt),
            interface=self.interface,
        )

        try:
            self.packet_queue.put_nowait(wrapper)
        except queue.Full:
            # 队列满时丢弃最旧的数据包
            try:
                self.packet_queue.get_nowait()
            except queue.Empty:
                pass
            try:
                self.packet_queue.put_nowait(wrapper)
            except queue.Full:
                pass


class CaptureManager(ICapture):
    """捕获管理器，管理抓包生命周期。"""

    def __init__(self, queue_size: int = 10000):
        """初始化捕获管理器。

        Args:
            queue_size: 数据包队列最大容量
        """
        self._queue: queue.Queue = queue.Queue(maxsize=queue_size)
        self._stop_event = threading.Event()
        self._pause_event = threading.Event()
        self._capture_thread: Optional[CaptureThread] = None
        self._is_running = False
        self._is_paused = False
        self._interface = ""
        self._bpf_filter = ""
        self._packet_count = 0
        self._start_time: Optional[float] = None
        self._session_id = ""
        self._error: Optional[Exception] = None

    @property
    def is_running(self) -> bool:
        return self._is_running

    @property
    def is_paused(self) -> bool:
        return self._is_paused

    @property
    def interface(self) -> str:
        return self._interface

    @property
    def packet_count(self) -> int:
        return self._packet_count

    @property
    def start_time(self) -> Optional[float]:
        return self._start_time

    @property
    def packet_queue(self) -> queue.Queue:
        return self._queue

    @property
    def last_error(self) -> Optional[Exception]:
        return self._error

    def start(self, interface: str, bpf_filter: str = "") -> None:
        """启动捕获。

        Args:
            interface: 网络接口名称
            bpf_filter: BPF 过滤器表达式

        Raises:
            InterfaceNotFoundError: 接口不存在
            FilterSyntaxError: 过滤器语法错误
            CaptureError: 捕获已启动
        """
        if self._is_running:
            raise CaptureError("Capture is already running")

        # 验证接口
        available = self.get_interfaces()
        iface_names = [iface.name for iface in available]
        if interface and interface not in iface_names:
            raise InterfaceNotFoundError(interface)

        self._interface = interface
        self._bpf_filter = bpf_filter
        self._stop_event.clear()
        self._pause_event.clear()
        self._error = None
        self._packet_count = 0
        self._start_time = time.time()
        self._session_id = str(uuid.uuid4())

        # 创建并启动抓包线程
        self._capture_thread = CaptureThread(
            interface=interface,
            bpf_filter=bpf_filter,
            packet_queue=self._queue,
            stop_event=self._stop_event,
            pause_event=self._pause_event,
            on_error=self._on_capture_error,
        )
        self._capture_thread.start()
        self._is_running = True

        logger.info("CaptureManager started on %s", interface)

    def stop(self) -> None:
        """停止捕获。"""
        if not self._is_running:
            return

        self._stop_event.set()

        if self._capture_thread and self._capture_thread.is_alive():
            self._capture_thread.join(timeout=5)
            if self._capture_thread.is_alive():
                logger.warning("Capture thread did not stop in time")

        if self._capture_thread:
            self._packet_count = self._capture_thread.packet_count

        self._is_running = False
        self._is_paused = False
        logger.info("CaptureManager stopped. Total packets: %d", self._packet_count)

    def pause(self) -> None:
        """暂停捕获（数据包仍入队但暂停消费）。"""
        if not self._is_running or self._is_paused:
            return
        self._pause_event.set()
        self._is_paused = True
        logger.info("Capture paused")

    def resume(self) -> None:
        """恢复捕获。"""
        if not self._is_running or not self._is_paused:
            return
        self._pause_event.clear()
        self._is_paused = False
        logger.info("Capture resumed")

    def get_interfaces(self) -> List[NetworkInterface]:
        """获取可用网络接口列表。"""
        try:
            import os
            # 确保 scapy 在 Windows 下需要的环境变量存在
            if os.name == "nt":
                os.environ.setdefault("ProgramFiles", r"C:\Program Files")
                os.environ.setdefault("ProgramFiles(x86)", r"C:\Program Files (x86)")

            from scapy.all import get_if_addr, get_if_hwaddr, get_if_list

            interfaces = []
            for iface_name in get_if_list():
                try:
                    ip = get_if_addr(iface_name)
                    mac = get_if_hwaddr(iface_name)
                except Exception:
                    ip = ""
                    mac = ""

                interfaces.append(
                    NetworkInterface(
                        name=iface_name,
                        display_name=iface_name,
                        ip_address=ip,
                        mac_address=mac,
                    )
                )
            return interfaces
        except ImportError:
            logger.error("scapy is not installed")
            return []

    def export_pcap(self, filepath: str) -> bool:
        """导出捕获数据为 PCAP 格式。

        Args:
            filepath: 导出文件路径

        Returns:
            是否导出成功
        """
        if not self._capture_thread or not self._capture_thread._raw_packets:
            logger.warning("No captured data to export")
            return False

        try:
            from scapy.all import wrpcap

            wrpcap(filepath, self._capture_thread._raw_packets)
            logger.info("Exported PCAP to %s", filepath)
            return True
        except Exception as e:
            logger.error("Failed to export PCAP: %s", e)
            return False

    def get_session(self) -> CaptureSession:
        """获取当前捕获会话信息。"""
        return CaptureSession(
            id=self._session_id,
            start_time=self._start_time or 0,
            interface=self._interface,
            bpf_filter=self._bpf_filter,
            packet_count=self._packet_count,
        )

    def _on_capture_error(self, error: Exception) -> None:
        """抓包线程错误回调。"""
        self._error = error
        self._is_running = False
        logger.error("Capture error: %s", error)
