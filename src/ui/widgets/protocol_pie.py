"""协议分布饼图组件。

使用 QPainter 自绘饼图，展示各协议流量占比。
"""

import logging
import math
from typing import Dict, List, Tuple

from PyQt5.QtCore import Qt, QRectF
from PyQt5.QtGui import QColor, QFont, QPainter, QPen, QBrush
from PyQt5.QtWidgets import QWidget, QSizePolicy

logger = logging.getLogger(__name__)

# Catppuccin Mocha 调色板
CHART_COLORS = [
    QColor("#a6e3a1"),  # Green - TCP
    QColor("#89b4fa"),  # Blue - UDP
    QColor("#fab387"),  # Peach - ICMP
    QColor("#cba6f7"),  # Mauve - DNS
    QColor("#f38ba8"),  # Red - HTTP
    QColor("#94e2d5"),  # Teal - ARP
    QColor("#f9e2af"),  # Yellow
    QColor("#6c7086"),  # Overlay - Others
]


class ProtocolPieChart(QWidget):
    """协议分布饼图。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(200, 200)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        self._data: List[Tuple[str, int]] = []
        self._max_slices = 8

    def update_data(self, distribution: Dict[str, int]) -> None:
        """更新饼图数据。

        Args:
            distribution: {"TCP": 5000, "UDP": 3000, ...}
        """
        # 按计数降序排列
        sorted_data = sorted(distribution.items(), key=lambda x: x[1], reverse=True)

        # 合并低占比项
        if len(sorted_data) > self._max_slices:
            top = sorted_data[: self._max_slices - 1]
            others_count = sum(c for _, c in sorted_data[self._max_slices - 1 :])
            top.append(("其他", others_count))
            self._data = top
        else:
            self._data = sorted_data

        self.update()

    def paintEvent(self, event) -> None:
        """绘制饼图。"""
        if not self._data:
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        total = sum(c for _, c in self._data)
        if total == 0:
            painter.end()
            return

        # 计算绘制区域
        side = min(self.width(), self.height()) - 40
        rect = QRectF(
            (self.width() - side) / 2,
            20,
            side,
            side,
        )

        # 绘制饼图扇区
        start_angle = 0
        for i, (name, count) in enumerate(self._data):
            span = int(count / total * 360 * 16)  # Qt 用 1/16 度
            color = CHART_COLORS[i % len(CHART_COLORS)]

            painter.setBrush(QBrush(color))
            painter.setPen(QPen(QColor("#1e1e2e"), 2))
            painter.drawPie(rect, start_angle, span)

            start_angle += span

        # 绘制图例
        legend_y = self.height() - len(self._data) * 18 - 5
        legend_x = 10
        font = QFont("Microsoft YaHei", 8)
        painter.setFont(font)

        for i, (name, count) in enumerate(self._data):
            color = CHART_COLORS[i % len(CHART_COLORS)]
            percent = count / total * 100

            # 色块
            painter.setBrush(QBrush(color))
            painter.setPen(Qt.NoPen)
            painter.drawRect(legend_x, legend_y + i * 18, 12, 12)

            # 文字
            painter.setPen(QColor("#cdd6f4"))
            painter.drawText(
                legend_x + 18,
                legend_y + i * 18 + 11,
                f"{name} ({percent:.1f}%)",
            )

        painter.end()
