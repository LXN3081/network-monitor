"""主窗口模块。

协调各模块的信号连接，管理主窗口布局和用户交互。
"""

import logging
import queue
import threading
import time
from typing import Optional

from PyQt5.QtCore import Qt, QTimer, pyqtSignal, QObject
from PyQt5.QtGui import QFont, QIcon
from PyQt5.QtWidgets import (
    QAction,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenuBar,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QSplitter,
    QStatusBar,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from src.core.alert import AlertManager, UINotifier, LogNotifier, SoundNotifier
from src.core.capture import CaptureManager
from src.core.parser import ParserEngine
from src.core.analyzer import StatisticsModule
from src.data.models import Alert, ParsedPacket, StatisticsSnapshot
from src.ui.widgets.traffic_chart import TrafficLineChart
from src.ui.widgets.protocol_pie import ProtocolPieChart
from src.ui.widgets.ip_bar_chart import IPBarChart
from src.ui.widgets.packet_table import PacketTable
from src.ui.widgets.alert_panel import AlertPanel
from src.utils.config import ConfigManager
from src.utils.exceptions import (
    CaptureError,
    FilterSyntaxError,
    InterfaceNotFoundError,
)

logger = logging.getLogger(__name__)


class SignalBridge(QObject):
    """跨线程信号桥接。

    将工作线程的数据安全传递到主线程。
    """

    packet_ready = pyqtSignal(object)     # ParsedPacket
    stats_ready = pyqtSignal(object)      # StatisticsSnapshot
    alert_triggered = pyqtSignal(object)  # Alert
    capture_error = pyqtSignal(str)       # error message
    status_message = pyqtSignal(str)      # status bar message


class MainWindow(QMainWindow):
    """应用主窗口。"""

    def __init__(self, config: Optional[ConfigManager] = None):
        super().__init__()

        self._config = config or ConfigManager()
        self._signal_bridge = SignalBridge()

        # 初始化核心模块
        self._capture = CaptureManager(
            queue_size=self._config.get("capture.queue_size", 10000)
        )
        self._parser = ParserEngine(
            deep_protocols=self._config.get("parse.deep_parse_protocols", ["DNS", "HTTP", "ARP"])
        )
        self._stats = StatisticsModule(
            rate_window=self._config.get("stats.rate_window_seconds", 5),
            rate_history_length=self._config.get("stats.rate_history_length", 300),
            top_n=self._config.get("stats.top_n_count", 10),
        )
        self._alert_mgr = AlertManager(
            default_cooldown=self._config.get("alert.default_cooldown", 60),
            max_entries=self._config.get("alert.log_max_entries", 1000),
        )

        # 配置告警通知器
        self._ui_notifier = UINotifier()
        self._alert_mgr.add_notifier(self._ui_notifier)
        self._alert_mgr.add_notifier(LogNotifier())
        if self._config.get("alert.sound_critical", True):
            self._alert_mgr.add_notifier(SoundNotifier())
        self._alert_mgr.load_default_rules()

        # 分析线程控制
        self._analysis_running = False
        self._analysis_thread: Optional[threading.Thread] = None
        self._analysis_stop = threading.Event()

        # 初始化 UI
        self._init_ui()
        self._connect_signals()
        self._start_timers()

        # 刷新接口列表
        self._refresh_interfaces()

        self.setWindowTitle("网络流量监控与分析工具")
        self.setMinimumSize(1200, 800)
        self.resize(1400, 900)

    def _init_ui(self) -> None:
        """初始化 UI 布局。"""
        # 主题样式
        self.setStyleSheet("""
            QMainWindow {
                background-color: #1e1e2e;
            }
            QWidget {
                color: #cdd6f4;
                font-family: "Microsoft YaHei", "Segoe UI";
            }
            QPushButton {
                background-color: #313244;
                color: #cdd6f4;
                border: 1px solid #45475a;
                padding: 6px 16px;
                border-radius: 4px;
                font-size: 12px;
            }
            QPushButton:hover {
                background-color: #45475a;
            }
            QPushButton:pressed {
                background-color: #585b70;
            }
            QPushButton:disabled {
                background-color: #313244;
                color: #6c7086;
            }
            QComboBox {
                background-color: #313244;
                color: #cdd6f4;
                border: 1px solid #45475a;
                padding: 4px 8px;
                border-radius: 4px;
            }
            QComboBox::drop-down {
                border: none;
            }
            QLineEdit {
                background-color: #313244;
                color: #cdd6f4;
                border: 1px solid #45475a;
                padding: 4px 8px;
                border-radius: 4px;
            }
            QLabel {
                color: #cdd6f4;
                font-size: 12px;
            }
            QSplitter::handle {
                background-color: #313244;
            }
            QStatusBar {
                background-color: #181825;
                color: #a6adc8;
                font-size: 11px;
            }
            QMenuBar {
                background-color: #181825;
                color: #cdd6f4;
            }
            QMenuBar::item:selected {
                background-color: #313244;
            }
            QMenu {
                background-color: #1e1e2e;
                color: #cdd6f4;
                border: 1px solid #45475a;
            }
            QMenu::item:selected {
                background-color: #313244;
            }
        """)

        # ---- 菜单栏 ----
        menubar = self.menuBar()

        file_menu = menubar.addMenu("文件")
        export_action = QAction("导出 PCAP...", self)
        export_action.triggered.connect(self._on_export_pcap)
        file_menu.addAction(export_action)

        capture_menu = menubar.addMenu("捕获")
        self._start_action = QAction("开始捕获", self)
        self._start_action.triggered.connect(self._on_start_capture)
        capture_menu.addAction(self._start_action)

        self._stop_action = QAction("停止捕获", self)
        self._stop_action.triggered.connect(self._on_stop_capture)
        self._stop_action.setEnabled(False)
        capture_menu.addAction(self._stop_action)

        self._pause_action = QAction("暂停", self)
        self._pause_action.triggered.connect(self._on_pause_capture)
        self._pause_action.setEnabled(False)
        capture_menu.addAction(self._pause_action)

        # ---- 工具栏 ----
        toolbar = QToolBar()
        toolbar.setMovable(False)
        toolbar.setStyleSheet("QToolBar { background-color: #181825; border: none; padding: 4px; }")

        toolbar.addWidget(QLabel("  接口: "))
        self._iface_combo = QComboBox()
        self._iface_combo.setMinimumWidth(200)
        toolbar.addWidget(self._iface_combo)

        toolbar.addWidget(QLabel("  过滤器: "))
        self._filter_input = QLineEdit()
        self._filter_input.setPlaceholderText("BPF 过滤器 (如: port 80)")
        self._filter_input.setMinimumWidth(200)
        toolbar.addWidget(self._filter_input)

        self._start_btn = QPushButton("▶ 开始")
        self._start_btn.clicked.connect(self._on_start_capture)
        toolbar.addWidget(self._start_btn)

        self._stop_btn = QPushButton("■ 停止")
        self._stop_btn.clicked.connect(self._on_stop_capture)
        self._stop_btn.setEnabled(False)
        toolbar.addWidget(self._stop_btn)

        self._pause_btn = QPushButton("⏸ 暂停")
        self._pause_btn.clicked.connect(self._on_pause_capture)
        self._pause_btn.setEnabled(False)
        toolbar.addWidget(self._pause_btn)

        self.addToolBar(toolbar)

        # ---- 主布局 ----
        central = QWidget()
        self.setCentralWidget(central)

        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(8, 4, 8, 4)

        # 上半部分：图表区
        chart_splitter = QSplitter(Qt.Horizontal)

        self._traffic_chart = TrafficLineChart()
        self._traffic_chart.setMinimumHeight(200)
        chart_splitter.addWidget(self._traffic_chart)

        self._proto_pie = ProtocolPieChart()
        self._proto_pie.setMinimumWidth(250)
        chart_splitter.addWidget(self._proto_pie)

        self._ip_chart = IPBarChart("IP 流量排行")
        self._ip_chart.setMinimumWidth(250)
        chart_splitter.addWidget(self._ip_chart)

        chart_splitter.setSizes([500, 250, 250])

        # 下半部分：数据包列表 + 告警面板
        bottom_splitter = QSplitter(Qt.Horizontal)

        self._packet_table = PacketTable()
        bottom_splitter.addWidget(self._packet_table)

        self._alert_panel = AlertPanel()
        self._alert_panel.setMinimumWidth(350)
        self._alert_panel.setMaximumWidth(500)
        bottom_splitter.addWidget(self._alert_panel)

        bottom_splitter.setSizes([900, 400])

        # 总分割
        total_splitter = QSplitter(Qt.Vertical)
        total_splitter.addWidget(chart_splitter)
        total_splitter.addWidget(bottom_splitter)
        total_splitter.setSizes([350, 450])

        main_layout.addWidget(total_splitter)

        # ---- 状态栏 ----
        self._statusbar = self.statusBar()
        self._status_label = QLabel("就绪")
        self._pkt_count_label = QLabel("数据包: 0")
        self._rate_label = QLabel("速率: 0 bps")
        self._statusbar.addWidget(self._status_label, 1)
        self._statusbar.addPermanentWidget(self._pkt_count_label)
        self._statusbar.addPermanentWidget(self._rate_label)

    def _connect_signals(self) -> None:
        """连接信号与槽。"""
        self._signal_bridge.packet_ready.connect(self._on_packet_received)
        self._signal_bridge.alert_triggered.connect(self._on_alert_received)
        self._signal_bridge.capture_error.connect(self._on_capture_error_msg)
        self._signal_bridge.status_message.connect(self._status_label.setText)

        self._ui_notifier.set_callback(
            lambda alert: self._signal_bridge.alert_triggered.emit(alert)
        )

    def _start_timers(self) -> None:
        """启动定时刷新。"""
        # 统计快照刷新
        self._stats_timer = QTimer()
        self._stats_timer.timeout.connect(self._refresh_charts)
        self._stats_timer.start(self._config.get("ui.chart_refresh_ms", 1000))

    # ================================================================
    # 捕获控制
    # ================================================================

    def _refresh_interfaces(self) -> None:
        """刷新网络接口列表。"""
        self._iface_combo.clear()
        interfaces = self._capture.get_interfaces()
        for iface in interfaces:
            self._iface_combo.addItem(str(iface), iface.name)
        if not interfaces:
            self._iface_combo.addItem("未检测到接口", "")

    def _on_start_capture(self) -> None:
        """开始捕获。"""
        iface_name = self._iface_combo.currentData()
        if not iface_name:
            QMessageBox.warning(self, "错误", "请选择有效的网络接口")
            return

        bpf_filter = self._filter_input.text().strip()

        try:
            self._capture.start(iface_name, bpf_filter)
        except InterfaceNotFoundError as e:
            QMessageBox.critical(self, "接口错误", str(e))
            return
        except FilterSyntaxError as e:
            QMessageBox.critical(self, "过滤器错误", str(e))
            return
        except CaptureError as e:
            QMessageBox.critical(self, "捕获错误", str(e))
            return

        # 重置统计
        self._stats.reset()

        # 启动分析线程
        self._analysis_stop.clear()
        self._analysis_running = True
        self._analysis_thread = threading.Thread(
            target=self._analysis_loop, daemon=True
        )
        self._analysis_thread.start()

        # 更新 UI 状态
        self._start_btn.setEnabled(False)
        self._start_action.setEnabled(False)
        self._stop_btn.setEnabled(True)
        self._stop_action.setEnabled(True)
        self._pause_btn.setEnabled(True)
        self._pause_action.setEnabled(True)
        self._iface_combo.setEnabled(False)
        self._filter_input.setEnabled(False)
        self._status_label.setText(f"正在捕获: {iface_name}")

    def _on_stop_capture(self) -> None:
        """停止捕获。"""
        self._capture.stop()
        self._analysis_stop.set()
        self._analysis_running = False

        if self._analysis_thread and self._analysis_thread.is_alive():
            self._analysis_thread.join(timeout=3)

        self._start_btn.setEnabled(True)
        self._start_action.setEnabled(True)
        self._stop_btn.setEnabled(False)
        self._stop_action.setEnabled(False)
        self._pause_btn.setEnabled(False)
        self._pause_action.setEnabled(False)
        self._pause_btn.setText("⏸ 暂停")
        self._iface_combo.setEnabled(True)
        self._filter_input.setEnabled(True)
        self._status_label.setText("已停止")
        self._pkt_count_label.setText(f"数据包: {self._capture.packet_count}")

    def _on_pause_capture(self) -> None:
        """暂停/恢复捕获。"""
        if self._capture.is_paused:
            self._capture.resume()
            self._pause_btn.setText("⏸ 暂停")
        else:
            self._capture.pause()
            self._pause_btn.setText("▶ 恢复")

    def _on_export_pcap(self) -> None:
        """导出 PCAP 文件。"""
        filepath, _ = QFileDialog.getSaveFileName(
            self, "导出 PCAP", "", "PCAP 文件 (*.pcap);;所有文件 (*)"
        )
        if filepath:
            if self._capture.export_pcap(filepath):
                self._status_label.setText(f"已导出: {filepath}")
            else:
                QMessageBox.warning(self, "导出失败", "无法导出 PCAP 文件")

    # ================================================================
    # 分析线程
    # ================================================================

    def _analysis_loop(self) -> None:
        """分析线程主循环：从队列取包 → 解析 → 统计 → 告警。"""
        while not self._analysis_stop.is_set():
            try:
                wrapper = self._capture.packet_queue.get(timeout=0.1)
            except queue.Empty:
                continue

            # 解析
            parsed = self._parser.parse(wrapper)

            # 更新统计
            self._stats.update(parsed)

            # 告警检查
            snapshot = self._stats.get_snapshot()
            self._alert_mgr.check(parsed, snapshot)

            # 发送到 UI
            self._signal_bridge.packet_ready.emit(parsed)

    # ================================================================
    # UI 更新
    # ================================================================

    def _on_packet_received(self, packet: ParsedPacket) -> None:
        """主线程：接收解析后的数据包，更新列表。"""
        self._packet_table.add_packet(packet)

    def _on_alert_received(self, alert: Alert) -> None:
        """主线程：接收告警，更新告警面板。"""
        self._alert_panel.add_alert(alert)

    def _on_capture_error_msg(self, msg: str) -> None:
        """主线程：捕获错误消息。"""
        QMessageBox.critical(self, "捕获错误", msg)
        self._on_stop_capture()

    def _refresh_charts(self) -> None:
        """定时刷新图表（主线程）。"""
        if not self._capture.is_running:
            return

        snapshot = self._stats.get_snapshot()

        # 更新折线图
        if snapshot.rate_history:
            self._traffic_chart.update_data(snapshot.rate_history)

        # 更新饼图
        if snapshot.protocol_distribution:
            self._proto_pie.update_data(snapshot.protocol_distribution)

        # 更新 IP 柱状图
        if snapshot.top_src_ips:
            self._ip_chart.update_data(snapshot.top_src_ips)

        # 更新状态栏
        self._pkt_count_label.setText(f"数据包: {snapshot.total_packets}")
        bps = snapshot.bytes_per_second
        if bps > 1_000_000:
            rate_str = f"{bps / 1_000_000:.1f} Mbps"
        elif bps > 1_000:
            rate_str = f"{bps / 1_000:.1f} Kbps"
        else:
            rate_str = f"{bps:.0f} bps"
        self._rate_label.setText(f"速率: {rate_str}")

    def closeEvent(self, event) -> None:
        """窗口关闭时停止捕获。"""
        if self._capture.is_running:
            self._capture.stop()
            self._analysis_stop.set()
        event.accept()
