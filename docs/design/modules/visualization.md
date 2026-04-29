# 可视化展示模块设计

## 模块概述

负责将统计数据渲染为实时图表和交互式列表，提供直观的网络流量可视化。

## 接口定义

```python
class IVisualizer(ABC):
    """可视化模块抽象接口"""

    @abstractmethod
    def update(self, snapshot: StatisticsSnapshot) -> None:
        """接收统计数据快照，更新图表"""

    @abstractmethod
    def clear(self) -> None:
        """清空所有图表数据"""


class IChartWidget(ABC):
    """图表组件抽象接口"""

    @abstractmethod
    def set_data(self, data: Any) -> None:
        """设置图表数据"""

    @abstractmethod
    def refresh(self) -> None:
        """刷新渲染"""
```

## 图表组件清单

| 组件 | 类型 | 数据源 | 刷新频率 |
|------|------|--------|----------|
| `TrafficLineChart` | 实时折线图 | `rate_history` | 1s |
| `ProtocolPieChart` | 饼图 | `protocol_distribution` | 2s |
| `IPBarChart` | 柱状图 | `top_src_ips` / `top_dst_ips` | 2s |
| `PacketTable` | 数据列表 | 实时数据包流 | 滚动追加 |

## 组件详细设计

### `TrafficLineChart`

```python
class TrafficLineChart(pg.PlotWidget, IChartWidget):
    """流量趋势折线图 - 基于 pyqtgraph"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("流量趋势")
        self.setYLabel("速率 (Kbps)")
        self.setXLabel("时间")
        self._curve = self.plot(pen=pg.mkPen(color='#2196F3', width=2))
        self._max_points = 300  # 5分钟 @ 1Hz

    def set_data(self, rate_history: List[Tuple[float, float]]):
        """更新折线数据"""
        timestamps, rates = zip(*rate_history) if rate_history else ([], [])
        rates_kbps = [r / 1000 for r in rates]  # 转 Kbps
        self._curve.setData(timestamps, rates_kbps)
```

### `ProtocolPieChart`

```python
class ProtocolPieChart(QWidget, IChartWidget):
    """协议分布饼图"""

    COLORS = {
        'TCP': '#4CAF50',
        'UDP': '#2196F3',
        'ICMP': '#FF9800',
        'DNS': '#9C27B0',
        'HTTP': '#F44336',
        'OTHER': '#9E9E9E',
    }

    def set_data(self, distribution: Dict[str, int]):
        """更新饼图数据"""
        # 使用 QPainter 自绘饼图扇区
        pass
```

### `IPBarChart`

```python
class IPBarChart(pg.BarGraphItem, IChartWidget):
    """IP 流量排行柱状图"""

    def set_data(self, top_ips: List[Tuple[str, int]], label: str = "源 IP"):
        """更新柱状图数据"""
        ips, counts = zip(*top_ips) if top_ips else ([], [])
        self.setOpts(x=range(len(ips)), height=counts)
        # 设置 X 轴标签为 IP 地址
```

### `PacketTable`

```python
class PacketTable(QTableWidget, IChartWidget):
    """数据包详情列表"""

    COLUMNS = [
        ("时间", 120),
        ("源地址", 150),
        ("目的地址", 150),
        ("协议", 80),
        ("长度", 80),
        ("信息", 300),
    ]

    MAX_ROWS = 10000  # 超出时移除最旧行

    def add_packet(self, packet: ParsedPacket):
        """追加一行数据包信息"""
        pass

    def auto_scroll(self):
        """自动滚动到最新行（用户未手动滚动时）"""
        pass
```

## 主窗口布局

```
┌─────────────────────────────────────────────────────────┐
│  菜单栏: 文件 | 捕获 | 分析 | 设置 | 帮助               │
├──────────┬──────────────────────────────────────────────┤
│          │  ┌────────────────────────────────────────┐  │
│  接口    │  │        流量趋势折线图                    │  │
│  选择    │  │        (TrafficLineChart)               │  │
│  面板    │  └────────────────────────────────────────┘  │
│          │  ┌───────────────┐ ┌───────────────────────┐ │
│  过滤器  │  │  协议分布饼图  │ │   IP 排行柱状图       │ │
│  输入框  │  │  (PieChart)   │ │   (BarChart)          │ │
│          │  └───────────────┘ └───────────────────────┘ │
│  捕获    │  ┌────────────────────────────────────────┐  │
│  控制    │  │        数据包列表                        │  │
│  按钮    │  │        (PacketTable)                    │  │
│          │  │                                        │  │
│  状态栏  │  └────────────────────────────────────────┘  │
├──────────┴──────────────────────────────────────────────┤
│  状态栏: 捕获状态 | 包数 | 速率 | 过滤器               │
└─────────────────────────────────────────────────────────┘
```

## 数据刷新策略

| 组件 | 更新方式 | 触发条件 |
|------|----------|----------|
| 折线图 | `setData()` 全量替换 | QTimer 1s |
| 饼图 | 重绘扇区 | QTimer 2s |
| 柱状图 | `setOpts()` 更新 | QTimer 2s |
| 数据包列表 | 追加行 | Signal 接收 ParsedPacket |

## 性能考量

- pyqtgraph 基于 Qt C++ 绘图引擎，支持百万级数据点实时渲染
- `PacketTable` 限制最大 10000 行，超出后移除最旧行并调用 `setUpdatesEnabled(False)` 批量更新
- 饼图在协议种类 > 8 时合并低占比协议为"其他"
- 所有图表更新在主线程中完成，数据通过 `StatisticsSnapshot` 深拷贝传入

---

> **模块负责人**：[待定] | **最后更新**：2026-04-29
