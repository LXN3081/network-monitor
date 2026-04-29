"""IP 流量排行柱状图组件。

基于 pyqtgraph 实现水平柱状图，展示 Top N IP 流量排行。
"""

import logging
from typing import List, Tuple

from PyQt5.QtGui import QColor
import pyqtgraph as pg

logger = logging.getLogger(__name__)


class IPBarChart(pg.PlotWidget):
    """IP 流量排行柱状图。"""

    def __init__(self, title: str = "IP 流量排行", parent=None):
        super().__init__(parent)

        self.setBackground("#1e1e2e")
        self.setTitle(title, color="#cdd6f4", size="11pt")
        self.setLabel("left", "", color="#a6adc8")
        self.setLabel("bottom", "流量 (KB)", color="#a6adc8")
        self.showGrid(x=True, y=False, alpha=0.3)

        self._bar_item = None

    def update_data(self, top_ips: List[Tuple[str, int]], label: str = "IP") -> None:
        """更新柱状图数据。

        Args:
            top_ips: [("192.168.1.1", 2000), ...] 按 (IP, 字节数) 降序
            label: Y 轴标签前缀
        """
        if not top_ips:
            return

        # 清除旧图
        self.clear()

        ips, counts = zip(*top_ips)
        counts_kb = [c / 1024 for c in counts]  # 转 KB

        # 绘制水平柱状图
        y = list(range(len(ips)))
        heights = counts_kb

        bar_colors = [
            QColor("#89b4fa"),
            QColor("#a6e3a1"),
            QColor("#fab387"),
            QColor("#cba6f7"),
            QColor("#f38ba8"),
            QColor("#94e2d5"),
            QColor("#f9e2af"),
            QColor("#74c7ec"),
            QColor("#eba0ac"),
            QColor("#b4befe"),
        ]

        for i in range(len(ips)):
            brush = bar_colors[i % len(bar_colors)]
            bg = pg.BarGraphItem(
                x=[0],
                height=[1],
                width=[heights[i]],
                brushes=[brush],
                y=[i],
            )
            self.addItem(bg)

        # 设置 Y 轴标签为 IP
        yticks = dict(enumerate(ips))
        ax = self.getAxis("left")
        ax.setTicks([list(yticks.items())])

        self.setYRange(-0.5, len(ips) - 0.5)
        self.invertY(True)
