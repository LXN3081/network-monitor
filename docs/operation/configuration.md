# 配置参考

本文档列出应用所有可配置项及其说明。

## 1. 配置文件位置

| 平台 | 路径 |
|------|------|
| Windows | `%APPDATA%\NetworkMonitor\config.json` |
| Linux | `~/.config/network-monitor/config.json` |
| macOS | `~/Library/Preferences/NetworkMonitor/config.json` |

## 2. 配置项一览

### 2.1 捕获配置

| 键 | 类型 | 默认值 | 说明 |
|----|------|--------|------|
| `capture.default_interface` | `string` | `""` | 默认捕获接口，空则自动选择 |
| `capture.default_filter` | `string` | `""` | 默认 BPF 过滤器 |
| `capture.queue_size` | `int` | `10000` | 数据包队列最大容量 |
| `capture.snapshot_length` | `int` | `65535` | 每个包的最大捕获字节数 |
| `capture.buffer_timeout` | `int` | `100` | 队列取超时（毫秒） |

### 2.2 解析配置

| 键 | 类型 | 默认值 | 说明 |
|----|------|--------|------|
| `parse.deep_parse_protocols` | `list` | `["DNS", "HTTP", "ARP"]` | 启用深度解析的协议列表 |
| `parse.max_parse_time_us` | `int` | `500` | 单包最大解析时间（微秒） |
| `parse.truncated_threshold` | `int` | `64` | 小于此长度的包标记为截断 |

### 2.3 统计配置

| 键 | 类型 | 默认值 | 说明 |
|----|------|--------|------|
| `stats.rate_window_seconds` | `int` | `5` | 速率计算滑动窗口（秒） |
| `stats.rate_history_length` | `int` | `300` | 速率历史采样点数 |
| `stats.top_n_count` | `int` | `10` | Top N 排行榜数量 |
| `stats.low_freq_threshold` | `int` | `5` | 清理低于此计数的老条目 |

### 2.4 可视化配置

| 键 | 类型 | 默认值 | 说明 |
|----|------|--------|------|
| `ui.refresh_interval_ms` | `int` | `100` | 图表刷新间隔（毫秒） |
| `ui.chart_refresh_ms` | `int` | `1000` | 折线图数据刷新间隔 |
| `ui.table_max_rows` | `int` | `10000` | 数据包列表最大行数 |
| `ui.theme` | `string` | `"light"` | 界面主题：`light` / `dark` |
| `ui.pie_max_slices` | `int` | `8` | 饼图最大扇区数 |

### 2.5 告警配置

| 键 | 类型 | 默认值 | 说明 |
|----|------|--------|------|
| `alert.enabled` | `bool` | `true` | 全局启用/禁用告警 |
| `alert.default_cooldown` | `int` | `60` | 默认冷却时间（秒） |
| `alert.sound_critical` | `bool` | `true` | critical 级别是否播放提示音 |
| `alert.log_max_entries` | `int` | `1000` | 内存中保留的最大告警条数 |
| `alert.persist_batch_size` | `int` | `10` | 数据库批量写入大小 |

### 2.6 数据库配置

| 键 | 类型 | 默认值 | 说明 |
|----|------|--------|------|
| `db.path` | `string` | 平台默认 | 数据库文件路径 |
| `db.archive_days` | `int` | `7` | 热数据保留天数 |
| `db.purge_archive_days` | `int` | `30` | 归档数据删除天数 |
| `db.batch_insert_size` | `int` | `100` | 批量 INSERT 大小 |
| `db.wal_mode` | `bool` | `true` | 是否启用 WAL 模式 |

### 2.7 日志配置

| 键 | 类型 | 默认值 | 说明 |
|----|------|--------|------|
| `logging.level` | `string` | `"INFO"` | 全局日志级别 |
| `logging.max_file_size_mb` | `int` | `10` | 单个日志文件最大大小 |
| `logging.backup_count` | `int` | `5` | 日志文件轮转备份数 |
| `logging.capture_packets` | `bool` | `false` | 是否记录每个数据包详情 |

## 3. 配置示例

```json
{
    "capture": {
        "default_interface": "eth0",
        "default_filter": "port 80 or port 443",
        "queue_size": 20000
    },
    "parse": {
        "deep_parse_protocols": ["DNS", "HTTP", "ARP", "SMTP"]
    },
    "ui": {
        "theme": "dark",
        "chart_refresh_ms": 2000
    },
    "alert": {
        "enabled": true,
        "default_cooldown": 120
    },
    "db": {
        "archive_days": 3,
        "wal_mode": true
    },
    "logging": {
        "level": "DEBUG",
        "capture_packets": true
    }
}
```

## 4. 环境变量覆盖

部分配置可通过环境变量覆盖，优先级高于配置文件：

| 环境变量 | 对应配置键 |
|----------|-----------|
| `NM_CAPTURE_INTERFACE` | `capture.default_interface` |
| `NM_DB_PATH` | `db.path` |
| `NM_LOG_LEVEL` | `logging.level` |
| `NM_CONFIG_PATH` | 配置文件路径 |

---

> **最后更新**：2026-04-29
