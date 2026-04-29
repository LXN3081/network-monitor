# 告警模块设计

## 模块概述

基于用户配置的告警规则，对实时流量数据进行规则匹配，触发分级告警通知并记录告警日志。

## 接口定义

```python
class IAlertManager(ABC):
    """告警管理器抽象接口"""

    @abstractmethod
    def check(self, packet: ParsedPacket, stats: StatisticsSnapshot) -> Optional[Alert]:
        """检查数据包/统计数据是否触发告警"""

    @abstractmethod
    def add_rule(self, rule: AlertRule) -> str:
        """添加告警规则，返回规则 ID"""

    @abstractmethod
    def remove_rule(self, rule_id: str) -> bool:
        """移除告警规则"""

    @abstractmethod
    def list_rules(self) -> List[AlertRule]:
        """列出所有告警规则"""

    @abstractmethod
    def get_alerts(self, level: Optional[str] = None, limit: int = 100) -> List[Alert]:
        """查询告警历史"""


class IAlertNotifier(ABC):
    """告警通知器抽象接口"""

    @abstractmethod
    def notify(self, alert: Alert) -> None:
        """发送告警通知"""
```

## 核心类

### `AlertManager`

| 属性 | 类型 | 说明 |
|------|------|------|
| `rules` | `Dict[str, AlertRule]` | 规则注册表 |
| `notifiers` | `List[IAlertNotifier]` | 通知器列表 |
| `alert_log` | `List[Alert]` | 告警历史（内存缓存） |
| `cooldown_map` | `Dict[str, float]` | 规则冷却映射（防重复告警） |

| 方法 | 说明 |
|------|------|
| `check(packet, stats)` | 遍历活跃规则，执行匹配 |
| `add_rule(rule)` | 注册规则，持久化到数据库 |
| `remove_rule(rule_id)` | 移除规则，同步数据库 |
| `list_rules()` | 返回所有规则 |
| `get_alerts(level, limit)` | 查询告警历史 |

### `RuleEvaluator`

规则求值引擎，支持多种匹配操作符：

| 操作符 | 说明 | 示例 |
|--------|------|------|
| `gt` | 大于 | 流量速率 > 100 Mbps |
| `lt` | 小于 | TTL < 10 |
| `eq` | 等于 | 协议 == "ICMP" |
| `contains` | 包含 | DNS 查询包含 "malware" |
| `regex` | 正则匹配 | URI 匹配 `/admin.*` |

## 数据结构

### `AlertRule`

```python
@dataclass
class AlertRule:
    id: str                         # 唯一标识 (UUID)
    name: str                       # 规则名称
    description: str                # 规则描述
    enabled: bool = True            # 是否启用

    # 匹配条件
    field: str                      # 检查字段 (如 "rate_bps", "dst_port", "protocol")
    operator: str                   # 操作符 (gt/lt/eq/contains/regex)
    threshold: Any                  # 阈值

    # 告警配置
    level: str = "warning"          # info / warning / critical
    cooldown_seconds: int = 60      # 同一规则两次告警的最小间隔
    message_template: str = ""      # 告警消息模板
```

### `Alert`

```python
@dataclass
class Alert:
    id: str                         # 告警唯一标识
    timestamp: float                # 告警时间
    rule_id: str                    # 触发的规则 ID
    rule_name: str                  # 规则名称
    level: str                      # info / warning / critical
    message: str                    # 告警消息
    details: Dict[str, Any]         # 上下文详情
    acknowledged: bool = False      # 是否已确认
```

## 内置告警规则模板

| 规则 | 字段 | 操作符 | 阈值 | 级别 |
|------|------|--------|------|------|
| 高流量告警 | `rate_bps` | `gt` | 100,000,000 | warning |
| 端口扫描检测 | `dst_port` | `eq` | 可疑端口列表 | critical |
| DNS 隧道检测 | `dns_query_length` | `gt` | 100 | warning |
| 异常 ICMP | `protocol` | `eq` | "ICMP" | info |
| 连接数激增 | `connection_rate` | `gt` | 1000/s | critical |

## 告警流程

```
ParsedPacket + StatisticsSnapshot
     │
     ▼
  AlertManager.check()
     │
     ├── 遍历 enabled 规则
     │     │
     │     ├── RuleEvaluator.evaluate(rule, packet, stats)
     │     │     └── 返回 True/False
     │     │
     │     └── 检查冷却期 (cooldown_map)
     │           ├── 在冷却期内 → 跳过
     │           └── 不在冷却期 → 触发告警
     │
     ├── 创建 Alert 对象
     ├── 存入 alert_log（内存）
     ├── 持久化到 SQLite
     ├── 更新 cooldown_map
     │
     └── 分发通知
          ├── UINotifier → 状态栏/弹窗
          ├── SoundNotifier → 提示音 (critical级别)
          └── LogNotifier → 日志文件
```

## 告警级别与通知方式

| 级别 | 图标 | 通知方式 | 说明 |
|------|------|----------|------|
| `info` | ℹ️ 蓝色 | 状态栏消息 | 信息性通知，无需立即处理 |
| `warning` | ⚠️ 橙色 | 状态栏 + 弹窗提示 | 需要关注但不紧急 |
| `critical` | 🔴 红色 | 弹窗 + 提示音 + 日志 | 需要立即处理 |

## 数据库存储

```sql
CREATE TABLE alert_rules (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT,
    enabled INTEGER DEFAULT 1,
    field TEXT NOT NULL,
    operator TEXT NOT NULL,
    threshold TEXT NOT NULL,
    level TEXT DEFAULT 'warning',
    cooldown_seconds INTEGER DEFAULT 60,
    message_template TEXT
);

CREATE TABLE alerts (
    id TEXT PRIMARY KEY,
    timestamp REAL NOT NULL,
    rule_id TEXT NOT NULL,
    rule_name TEXT NOT NULL,
    level TEXT NOT NULL,
    message TEXT,
    details TEXT,  -- JSON
    acknowledged INTEGER DEFAULT 0,
    FOREIGN KEY (rule_id) REFERENCES alert_rules(id)
);

CREATE INDEX idx_alerts_timestamp ON alerts(timestamp);
CREATE INDEX idx_alerts_level ON alerts(level, timestamp);
```

## 冷却机制

防止同一规则短时间内重复触发告警：

```python
def _is_in_cooldown(self, rule_id: str) -> bool:
    last_trigger = self.cooldown_map.get(rule_id, 0)
    rule = self.rules[rule_id]
    return (time.time() - last_trigger) < rule.cooldown_seconds
```

## 性能考量

- 规则评估在分析线程中同步执行，单条规则耗时 < 0.01ms
- 规则数量超过 100 条时，考虑按字段建立规则索引
- `alert_log` 内存缓存上限 1000 条，超出后移除最旧记录
- 数据库 INSERT 批量提交（每 10 条告警或每 5 秒）

---

> **模块负责人**：[待定] | **最后更新**：2026-04-29
