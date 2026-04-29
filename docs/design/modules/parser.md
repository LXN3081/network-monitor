# 协议解析模块设计

## 模块概述

负责将原始网络数据包解析为结构化的协议信息，是连接捕获模块与统计/告警模块的核心桥梁。

## 接口定义

```python
class IParser(ABC):
    """协议解析器抽象接口"""

    @abstractmethod
    def parse(self, packet: PacketWrapper) -> Optional[ParsedPacket]:
        """解析单个数据包，返回结构化结果"""

    @abstractmethod
    def supports(self, protocol: str) -> bool:
        """判断是否支持指定协议的解析"""


class IParserRegistry(ABC):
    """解析器注册表接口"""

    @abstractmethod
    def register(self, protocol: str, parser: IParser) -> None:
        """注册协议解析器"""

    @abstractmethod
    def get_parser(self, protocol: str) -> Optional[IParser]:
        """获取指定协议的解析器"""

    @abstractmethod
    def list_protocols(self) -> List[str]:
        """列出所有已注册的协议"""
```

## 核心类

### `ParserEngine`

解析引擎，管理所有协议解析器，协调快速解析和深度解析。

| 属性 | 类型 | 说明 |
|------|------|------|
| `registry` | `ParserRegistry` | 解析器注册表 |
| `fast_parser` | `FastParser` | 基于 dpkt 的快速解析器 |
| `deep_parser` | `DeepParser` | 基于 scapy 的深度解析器 |

| 方法 | 说明 |
|------|------|
| `parse(packet)` | 两阶段解析：先快速、再深度 |
| `register_parser(protocol, parser)` | 注册自定义解析器 |

### 解析策略

```
PacketWrapper
     │
     ▼
  ┌─────────────────────────────────┐
  │   阶段一：快速解析 (dpkt)        │
  │   提取: src_ip, dst_ip,         │
  │         src_port, dst_port,     │
  │         protocol (L3/L4)        │
  │   耗时: ~5μs/包                 │
  └──────────┬──────────────────────┘
             │
             ▼
  ┌─────────────────────────────────┐
  │   阶段二：深度解析 (scapy)       │
  │   提取: DNS 查询内容,            │
  │         HTTP 头部, ARP 映射等    │
  │   耗时: ~50μs/包                │
  └──────────┬──────────────────────┘
             │
             ▼
       ParsedPacket
```

> **注意**：阶段二仅对需要深度解析的协议触发（DNS、HTTP、ARP），TCP/UDP 等常见协议阶段一即可完成。

## 数据结构

### `ParsedPacket`

```python
@dataclass
class ParsedPacket:
    # 基础信息（阶段一填充）
    timestamp: float
    length: int

    # L2 信息
    src_mac: str
    dst_mac: str
    ethertype: int

    # L3 信息
    src_ip: str
    dst_ip: str
    ip_version: int          # 4 or 6
    ttl: int
    protocol_l3: str         # "IPv4" / "IPv6"

    # L4 信息
    protocol_l4: str         # "TCP" / "UDP" / "ICMP"
    src_port: int
    dst_port: int
    tcp_flags: str           # 仅 TCP, 如 "S", "SA", "PA"

    # L7 信息（阶段二按需填充）
    application_layer: Optional[ApplicationLayer] = None

    # 元信息
    parse_time_us: int       # 解析耗时（微秒）
    parse_depth: str         # "fast" or "deep"
```

### `ApplicationLayer`

```python
@dataclass
class ApplicationLayer:
    protocol: str            # "HTTP" / "DNS" / "ARP" 等
    details: Dict[str, Any]  # 协议特定字段

# DNS 示例
# {
#     "protocol": "DNS",
#     "details": {
#         "qr": 0,                    # 0=查询, 1=响应
#         "opcode": "QUERY",
#         "qname": "www.example.com",
#         "qtype": "A",
#         "answers": ["93.184.216.34"]
#     }
# }

# HTTP 示例
# {
#     "protocol": "HTTP",
#     "details": {
#         "method": "GET",
#         "uri": "/api/data",
#         "host": "example.com",
#         "status_code": 200,
#         "content_type": "application/json"
#     }
# }
```

## 支持的协议

| 协议 | 解析阶段 | 解析库 | 输出字段 |
|------|----------|--------|----------|
| Ethernet | 阶段一 | dpkt | src_mac, dst_mac, ethertype |
| IPv4/IPv6 | 阶段一 | dpkt | src_ip, dst_ip, ttl |
| TCP | 阶段一 | dpkt | src_port, dst_port, flags |
| UDP | 阶段一 | dpkt | src_port, dst_port |
| ICMP | 阶段一 | dpkt | type, code |
| ARP | 阶段二 | scapy | hw_src, hw_dst, op |
| DNS | 阶段二 | scapy | qname, qtype, answers |
| HTTP | 阶段二 | scapy | method, uri, host, status_code |

## 错误处理

| 场景 | 处理方式 |
|------|----------|
| 数据包截断 | 阶段一尽可能提取可用字段，标记 `truncated=True` |
| 未知协议 | 填充 `protocol_l4="UNKNOWN"`, 保留原始字节 |
| 解析异常 | 捕获异常，返回 `ParsedPacket`（部分填充），日志记录 |
| 校验和错误 | 记录但不禁用，由配置决定是否标记 |

## 扩展新协议

```python
class CustomParser(IParser):
    """自定义协议解析器示例"""

    def parse(self, packet: PacketWrapper) -> Optional[ParsedPacket]:
        # 解析逻辑
        pass

    def supports(self, protocol: str) -> bool:
        return protocol == "CUSTOM_PROTO"

# 注册
engine.register_parser("CUSTOM_PROTO", CustomParser())
```

---

> **模块负责人**：[待定] | **最后更新**：2026-04-29
