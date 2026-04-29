# 数据包捕获模块设计

## 模块概述

负责网络数据包的实时捕获、过滤和预处理，是系统的数据入口。

## 接口定义

```python
class ICapture(ABC):
    """捕获模块抽象接口"""

    @abstractmethod
    def start(self, interface: str, bpf_filter: str = "") -> None:
        """启动捕获"""

    @abstractmethod
    def stop(self) -> None:
        """停止捕获"""

    @abstractmethod
    def pause(self) -> None:
        """暂停捕获"""

    @abstractmethod
    def resume(self) -> None:
        """恢复捕获"""

    @abstractmethod
    def get_interfaces(self) -> List[NetworkInterface]:
        """获取可用网络接口列表"""

    @abstractmethod
    def export_pcap(self, filepath: str) -> bool:
        """导出捕获数据为 PCAP 格式"""
```

## 核心类

### `CaptureManager`

继承 `ICapture`，管理抓包生命周期。

| 属性 | 类型 | 说明 |
|------|------|------|
| `is_running` | `bool` | 当前是否在捕获 |
| `is_paused` | `bool` | 当前是否暂停 |
| `interface` | `str` | 当前捕获的网络接口 |
| `packet_count` | `int` | 已捕获数据包计数 |
| `start_time` | `datetime` | 本次捕获开始时间 |

| 方法 | 说明 |
|------|------|
| `start(interface, bpf_filter)` | 创建抓包线程，启动 scapy.sniff |
| `stop()` | 设置停止事件，等待线程退出 |
| `pause()` | 设置暂停标志，暂停数据包出队 |
| `resume()` | 清除暂停标志，恢复出队 |
| `get_interfaces()` | 调用 scapy.get_if_list() 获取接口 |
| `export_pcap(filepath)` | 调用 scapy.wrpcap() 导出 |

### `NetworkInterface`

```python
@dataclass
class NetworkInterface:
    name: str          # 接口标识 (如 eth0, \Device\NPF_...)
    display_name: str  # 显示名称
    ip_address: str    # 绑定的 IP 地址
    mac_address: str   # MAC 地址
    is_up: bool        # 是否启用
```

## 数据结构

### `PacketWrapper`

捕获的原始包经过轻量包装后进入队列：

```python
@dataclass
class PacketWrapper:
    timestamp: float       # 捕获时间戳
    raw_data: bytes        # 原始字节数据
    length: int            # 数据包长度
    interface: str         # 捕获接口
```

## 关键流程

### 启动捕获

```
start(interface, filter)
  │
  ├── 校验接口有效性
  ├── 校验 BPF 过滤器语法
  ├── 创建 stop_event / pause_event
  ├── 创建 packet_queue (maxsize=10000)
  ├── 启动 CaptureThread
  │     └── scapy.sniff(iface=interface, filter=filter,
  │                     prn=callback, stop_filter=check_stop)
  │           └── callback: PacketWrapper → packet_queue.put()
  │
  └── 启动 DequeueThread（取出数据包分发给分析模块）
        └── while not stop_event.is_set():
              packet = packet_queue.get(timeout=0.1)
              if not pause_event.is_set():
                  emit packet_ready(packet)
```

### 导出 PCAP

```
export_pcap(filepath)
  │
  ├── 检查文件路径可写
  ├── 从缓存中取出原始包列表
  ├── scapy.wrpcap(filepath, cached_packets)
  └── 返回导出结果
```

## 错误处理

| 场景 | 处理方式 |
|------|----------|
| 接口不存在 | 抛出 `InterfaceNotFoundError`，UI 提示用户 |
| BPF 语法错误 | 抛出 `FilterSyntaxError`，UI 高亮错误位置 |
| 权限不足 | 抛出 `PermissionError`，提示以管理员身份运行 |
| 队列满 | 丢弃最旧数据包，计数器 +1，日志记录 |
| scapy 异常 | 捕获异常，停止抓包线程，通知 UI 层 |

## 性能考量

- `packet_queue` 上限 10000，防止 OOM
- `PacketWrapper` 仅保存原始字节和元信息，不在此阶段做协议解析
- 回调函数 `prn` 中不做耗时操作，仅 `put()` 入队
- 捕获速率监控：每秒统计一次 packet_count 增量

---

> **模块负责人**：[待定] | **最后更新**：2026-04-29
