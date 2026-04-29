# ADR-002: 抓包库选型 — scapy + dpkt 混合方案

## 状态

已采纳（2026-04-29）

## 背景

网络数据包捕获和解析是本系统的核心能力，需要选择合适的底层库。

| 方案 | 优点 | 缺点 |
|------|------|------|
| 纯 scapy | 功能全面、协议支持广、交互友好 | 解析速度较慢（约 1-2k pps） |
| 纯 dpkt | 解析速度快（约 50k+ pps）、轻量 | 协议支持范围有限 |
| scapy + dpkt 混合 | 兼得速度与覆盖面 | 架构复杂度增加 |
| raw socket | 极致性能 | 开发成本极高 |

## 决策

采用 **scapy + dpkt 混合方案**：scapy 负责数据包捕获和复杂协议解析，dpkt 负责高频简单协议的快速解析。

## 理由

1. scapy 的 `sniff()` 函数封装了 BPF 过滤和跨平台抓包，是捕获层的最优选择
2. dpkt 的二进制解析速度比 scapy 快 10-50 倍，满足 10k+ pps 的统计需求
3. 混合方案下：捕获用 scapy，TCP/UDP/IP 等高频协议快速解析用 dpkt，HTTP/DNS 等深度解析用 scapy

## 实现

```python
# 捕获层：scapy
from scapy.all import sniff

# 快速解析层：dpkt（用于统计计算）
import dpkt

# 深度解析层：scapy（用于详情展示）
from scapy.all import IP, TCP, DNS
```

## 影响

- 需维护两套解析逻辑的适配层
- 解析器接口需统一抽象，上层不感知底层库切换
