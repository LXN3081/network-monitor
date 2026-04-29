"""告警面板组件。

展示实时告警信息，支持告警确认和级别过滤。
"""

import logging
from datetime import datetime
from typing import List, Optional

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from src.data.models import Alert

logger = logging.getLogger(__name__)

ALERT_COLORS = {
    "info": QColor("#89b4fa"),
    "warning": QColor("#fab387"),
    "critical": QColor("#f38ba8"),
}


class AlertPanel(QWidget):
    """告警面板。

    Signals:
        alert_acknowledged: 用户确认告警时发出
    """

    alert_acknowledged = pyqtSignal(str)  # alert_id

    def __init__(self, parent=None):
        super().__init__(parent)

        layout = QVBoxLayout(self)

        # 工具栏
        toolbar = QHBoxLayout()
        toolbar.addWidget(QLabel("告警级别:"))

        self._level_filter = QComboBox()
        self._level_filter.addItems(["全部", "info", "warning", "critical"])
        self._level_filter.currentTextChanged.connect(self._on_filter_changed)
        toolbar.addWidget(self._level_filter)

        toolbar.addStretch()

        self._clear_btn = QPushButton("清空")
        self._clear_btn.clicked.connect(self._on_clear)
        toolbar.addWidget(self._clear_btn)

        layout.addLayout(toolbar)

        # 告警表格
        self._table = QTableWidget()
        self._table.setColumnCount(5)
        self._table.setHorizontalHeaderLabels(["时间", "级别", "规则", "消息", "操作"])
        self._table.horizontalHeader().setStretchLastSection(True)
        self._table.setSelectionBehavior(QTableWidget.SelectRows)
        self._table.setEditTriggers(QTableWidget.NoEditTriggers)
        self._table.setStyleSheet("""
            QTableWidget {
                background-color: #1e1e2e;
                color: #cdd6f4;
                gridline-color: #313244;
            }
            QHeaderView::section {
                background-color: #313244;
                color: #cdd6f4;
                padding: 4px;
                border: 1px solid #45475a;
            }
        """)

        header = self._table.horizontalHeader()
        header.resizeSection(0, 150)
        header.resizeSection(1, 80)
        header.resizeSection(2, 150)
        header.resizeSection(3, 300)
        header.resizeSection(4, 60)

        layout.addWidget(self._table)

        # 统计标签
        self._stats_label = QLabel("告警: 0")
        layout.addWidget(self._stats_label)

        self._alerts: List[Alert] = []
        self._current_filter = "全部"

    def add_alert(self, alert: Alert) -> None:
        """添加一条告警。"""
        self._alerts.append(alert)
        if self._current_filter == "全部" or self._current_filter == alert.level:
            self._add_alert_row(alert)
        self._update_stats()

    def clear_alerts(self) -> None:
        """清空所有告警。"""
        self._alerts.clear()
        self._table.setRowCount(0)
        self._update_stats()

    def _add_alert_row(self, alert: Alert) -> None:
        """在表格中添加告警行。"""
        row = self._table.rowCount()
        self._table.insertRow(row)

        # 时间
        time_str = datetime.fromtimestamp(alert.timestamp).strftime("%H:%M:%S")
        self._table.setItem(row, 0, self._create_item(time_str))

        # 级别
        level_item = self._create_item(alert.level.upper())
        level_item.setForeground(ALERT_COLORS.get(alert.level, QColor("#cdd6f4")))
        self._table.setItem(row, 1, level_item)

        # 规则名称
        self._table.setItem(row, 2, self._create_item(alert.rule_name))

        # 消息
        self._table.setItem(row, 3, self._create_item(alert.message))

        # 确认按钮
        ack_btn = QPushButton("确认")
        ack_btn.setFixedWidth(50)
        ack_btn.clicked.connect(lambda _, a=alert: self._on_acknowledge(a.id))
        self._table.setCellWidget(row, 4, ack_btn)

        self._table.scrollToBottom()

    def _create_item(self, text: str) -> QTableWidgetItem:
        item = QTableWidgetItem(text)
        item.setFlags(item.flags() & ~Qt.ItemIsEditable)
        return item

    def _on_acknowledge(self, alert_id: str) -> None:
        self.alert_acknowledged.emit(alert_id)

    def _on_filter_changed(self, level: str) -> None:
        self._current_filter = level
        self._refresh_table()

    def _on_clear(self) -> None:
        self.clear_alerts()

    def _refresh_table(self) -> None:
        self._table.setRowCount(0)
        for alert in self._alerts:
            if self._current_filter == "全部" or self._current_filter == alert.level:
                self._add_alert_row(alert)

    def _update_stats(self) -> None:
        counts = {"info": 0, "warning": 0, "critical": 0}
        for a in self._alerts:
            if a.level in counts:
                counts[a.level] += 1
        self._stats_label.setText(
            f"告警: {len(self._alerts)} "
            f"(info: {counts['info']}, warning: {counts['warning']}, critical: {counts['critical']})"
        )
