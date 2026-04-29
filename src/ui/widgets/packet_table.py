"""数据包详情列表组件。

基于 QTableWidget 实现的数据包列表，支持自动滚动和行数限制。
"""

import logging
from typing import Optional

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QColor, QFont
from PyQt5.QtWidgets import (
    QHeaderView,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from src.data.models import ParsedPacket

logger = logging.getLogger(__name__)

# 告警级别颜色
LEVEL_COLORS = {
    "info": QColor("#89b4fa"),
    "warning": QColor("#fab387"),
    "critical": QColor("#f38ba8"),
}

# 协议颜色
PROTO_COLORS = {
    "TCP": QColor("#a6e3a1"),
    "UDP": QColor("#89b4fa"),
    "ICMP": QColor("#fab387"),
    "DNS": QColor("#cba6f7"),
    "HTTP": QColor("#f38ba8"),
    "ARP": QColor("#94e2d5"),
}


class PacketTable(QWidget):
    """数据包详情列表。

    Signals:
        packet_selected: 用户选中某个数据包时发出
    """

    packet_selected = pyqtSignal(object)  # ParsedPacket

    COLUMNS = [
        ("时间", 120),
        ("源地址", 160),
        ("目的地址", 160),
        ("协议", 80),
        ("长度", 70),
        ("信息", 300),
    ]

    MAX_ROWS = 10000

    def __init__(self, parent=None):
        super().__init__(parent)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self._table = QTableWidget()
        self._table.setColumnCount(len(self.COLUMNS))
        self._table.setHorizontalHeaderLabels([c[0] for c in self.COLUMNS])
        self._table.horizontalHeader().setStretchLastSection(True)
        self._table.setSelectionBehavior(QTableWidget.SelectRows)
        self._table.setEditTriggers(QTableWidget.NoEditTriggers)
        self._table.setAlternatingRowColors(True)

        # 设置列宽
        header = self._table.horizontalHeader()
        for i, (_, width) in enumerate(self.COLUMNS):
            header.resizeSection(i, width)

        # 样式
        self._table.setStyleSheet("""
            QTableWidget {
                background-color: #1e1e2e;
                color: #cdd6f4;
                gridline-color: #313244;
                alternate-background-color: #181825;
                font-family: "Consolas", "Microsoft YaHei";
                font-size: 11px;
            }
            QTableWidget::item:selected {
                background-color: #45475a;
            }
            QHeaderView::section {
                background-color: #313244;
                color: #cdd6f4;
                padding: 4px;
                border: 1px solid #45475a;
                font-weight: bold;
            }
        """)

        self._table.currentCellChanged.connect(self._on_row_changed)

        layout.addWidget(self._table)

        self._packets: list = []
        self._auto_scroll = True

    def add_packet(self, packet: ParsedPacket) -> None:
        """追加一行数据包信息。"""
        row = self._table.rowCount()
        self._table.insertRow(row)

        # 时间
        from datetime import datetime

        time_str = datetime.fromtimestamp(packet.timestamp).strftime("%H:%M:%S.%f")[:-3]
        self._table.setItem(row, 0, self._create_item(time_str))

        # 源地址
        src = packet.src_ip
        if packet.src_port:
            src += f":{packet.src_port}"
        self._table.setItem(row, 1, self._create_item(src))

        # 目的地址
        dst = packet.dst_ip
        if packet.dst_port:
            dst += f":{packet.dst_port}"
        self._table.setItem(row, 2, self._create_item(dst))

        # 协议
        proto_item = self._create_item(packet.protocol_display)
        proto_color = PROTO_COLORS.get(packet.protocol_display)
        if proto_color:
            proto_item.setForeground(proto_color)
        self._table.setItem(row, 3, proto_item)

        # 长度
        self._table.setItem(row, 4, self._create_item(str(packet.length)))

        # 信息
        self._table.setItem(row, 5, self._create_item(packet.info_display))

        # 缓存数据包
        self._packets.append(packet)

        # 限制行数
        if self._table.rowCount() > self.MAX_ROWS:
            self._table.removeRow(0)
            self._packets.pop(0)

        # 自动滚动
        if self._auto_scroll:
            self._table.scrollToBottom()

    def clear_packets(self) -> None:
        """清空所有数据。"""
        self._table.setRowCount(0)
        self._packets.clear()

    def _create_item(self, text: str) -> QTableWidgetItem:
        """创建表格项。"""
        item = QTableWidgetItem(text)
        item.setFlags(item.flags() & ~Qt.ItemIsEditable)
        return item

    def _on_row_changed(self, row: int, col: int, prev_row: int, prev_col: int) -> None:
        """行选中变化。"""
        if 0 <= row < len(self._packets):
            self.packet_selected.emit(self._packets[row])
