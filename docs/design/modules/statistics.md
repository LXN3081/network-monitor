# 流量统计模块设计

## 模块概述

基于解析后的数据包进行实时流量统计计算，为可视化模块和告警模块提供数据支撑。

## 接口定义

```python
class IStatistics(ABC):
    """统计模块抽象接口"""

    @abstractmethod
    def update(self, packet: ParsedPacket) -> None:
        """接收新数据包，更新统计"""

    @abstractmethod
    def get_snapshot(self) -> StatisticsSnapshot:
        """获取当前统计数据快照"""

    @abstractmethod
    def reset(self) -> None:
        """重置所有统计数据"""

    @abstractmethod
    def get_top_n(self, field: str, n: int = 10) -> List[Tuple[str, int]]:
        """获取指定字段的 Top N 排行"""
```

## 核心类

### `StatisticsModule`

| 属性 | 类型 | 说明 |
|------|------|------|
| `total_packets` | `int` | 总包数 |
| `total_bytes` | `int` | 总字节数 |
| `start_time` | `float` | 统计起始时间 |
| `protocol_counter` | `Counter` | 按协议分类计数 |
| `ip_counter` | `Counter` | 按 IP 地址计数 |
| `port_counter` | `Counter` | 按端口号计数 |
| `rate_tracker` | `RateTracker` | 速率追踪器 |
| `_lock` | `threading.Lock` | 线程安全锁 |

| 方法 | 说明 |
|------|------|
| `update(packet)` | 接收 ParsedPacket，更新各维度计数器 |
| `get_snapshot()` | 返回当前时刻的统计快照（线程安全拷贝） |
| `reset()` | 清零所有计数器 |
| `get_top_n(field, n)` | 获取协议/IP/端口 Top N |

### `RateTracker`

实时速率计算器，维护滑动窗口。

```python
class RateTracker:
    """基于滑动窗口的速率追踪"""

    def __init__(self, window_seconds: int = 5):
        self.window = window_seconds
        self._samples: deque = deque()  # (timestamp, bytes, packets)

    def add_sample(self, timestamp: float, bytes_count: int, packet_count: int):
        """添加采样点"""

    def get_rate(self) -> Tuple[float, float]:
        """返回 (bytes_per_second, packets_per_second)"""

    def _evict_old(self, current_time: float):
        """清除窗口外的旧数据"""
```

## 数据结构

### `StatisticsSnapshot`

```python
@dataclass
class StatisticsSnapshot:
    timestamp: float                          # 快照时间
    duration: float                           # 统计时长（秒）

    # 总量统计
    total_packets: int
    total_bytes: int

    # 实时速率
    bytes_per_second: float
    packets_per_second: float

    # 协议分布
    protocol_distribution: Dict[str, int]     # {"TCP": 5000, "UDP": 3000, ...}

    # IP 排行
    top_src_ips: List[Tuple[str, int]]        # [("192.168.1.1", 2000), ...]
    top_dst_ips: List[Tuple[str, int]]

    # 端口排行
    top_src_ports: List[Tuple[int, int]]      # [(443, 1500), (80, 800), ...]
    top_dst_ports: List[Tuple[int, int]]

    # 速率历史（用于折线图）
    rate_history: List[Tuple[float, float]]   # [(timestamp, bps), ...]
```

## 统计维度

| 维度 | 分类键 | 用途 |
|------|--------|------|
| 协议 | `protocol_l4` / `protocol_l3` | 饼图展示协议分布 |
| 源 IP | `src_ip` | 柱状图 Top N |
| 目的 IP | `dst_ip` | 柱状图 Top N |
| 源端口 | `src_port` | 排行榜 |
| 目的端口 | `dst_port` | 排行榜 |
| 时间 | 1 秒粒度 | 流量趋势折线图 |

## 更新流程

```
ParsedPacket 到达
     │
     ├── total_packets += 1
     ├── total_bytes += packet.length
     ├── protocol_counter[protocol_l4] += 1
     ├── ip_counter[src_ip] += packet.length
     ├── ip_counter[dst_ip] += packet.length
     ├── port_counter[src_port] += 1
     ├── port_counter[dst_port] += 1
     └── rate_tracker.add_sample(now, packet.length, 1)
```

## 与 UI 的数据同步

- UI 每 100ms 调用一次 `get_snapshot()`（通过 QTimer）
- `get_snapshot()` 返回深拷贝，不持有锁超过 1ms
- 速率历史保留最近 300 个采样点（5 分钟 @ 1Hz）

## 性能考量

- 使用 `collections.Counter` 替代 `defaultdict`，原生支持 `most_common()`
- IP/端口计数器不限制条目数，极端情况下需定期清理低频条目
- `get_snapshot()` 拷贝开销约 0.1ms（典型 100 键规模），满足 < 1ms 要求

---

> **模块负责人**：[待定] | **最后更新**：2026-04-29
