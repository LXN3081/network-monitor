"""流量趋势折线图组件。

基于 pyqtgraph 实现高性能实时流量趋势展示。
"""

import logging
from typing import List, Tuple

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor
import pyqtgraph as pg

logger = logging.getLogger(__name__)


class TrafficLineChart(pg.PlotWidget):
    """流量趋势折线图。

    展示最近 5 分钟的流量速率变化趋势。
    """

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setBackground("#1e1e2e")
        self.setTitle("流量趋势", color="#cdd6f4", size="12pt")
        self.setLabel("left", "速率", units="Kbps", color="#a6adc8")
        self.setLabel("bottom", "时间", color="#a6adc8")
        self.showGrid(x=True, y=True, alpha=0.3)
        self.setYRange(0, 100)

        # 上传/下载双曲线
        self._curve = self.plot(
            pen=pg.mkPen(color=QColor("#89b4fa"), width=2),
            name="流量速率",
        )

        self._max_points = 300

    def update_data(self, rate_history: List[Tuple[float, float]]) -> None:
        """更新折线数据。

        Args:
            rate_history: [(timestamp, bps), ...] 速率历史
        """
        if not rate_history:
            return

        timestamps, rates = zip(*rate_history[-self._max_points:])
        rates_kbps = [r / 1000 for r in rates]  # 转 Kbps

        self._curve.setData(list(timestamps), rates_kbps)

        # 自适应 Y 轴
        max_rate = max(rates_kbps) if rates_kbps else 100
        self.setYRange(0, max(max_rate * 1.2, 10))
