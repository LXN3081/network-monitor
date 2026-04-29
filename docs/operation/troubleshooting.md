# 故障排查指南

本文档收集常见问题及排查方法。

## 1. 启动问题

### 1.1 程序无法启动

| 症状 | 可能原因 | 排查方法 |
|------|----------|----------|
| 双击无反应 | 缺少运行时依赖 | 命令行运行查看报错信息 |
| 闪退 | 配置文件损坏 | 删除 `%APPDATA%/NetworkMonitor/config.json` 后重试 |
| 提示缺少 DLL | Visual C++ 运行时缺失 | 安装 [VC Redist](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist) |
| ImportError | Python 依赖不完整 | `pip install -r requirements.txt --force-reinstall` |

### 1.2 权限错误

```
PermissionError: [Errno 1] Operation not permitted
```

**解决**：以管理员/root 权限运行程序。详见[部署指南 - 权限配置](./deployment.md#4-权限配置)。

## 2. 抓包问题

### 2.1 网络接口列表为空

**排查步骤**：

1. 检查 Npcap 是否安装（Windows）
   ```
   # 查看安装的程序
   控制面板 → 程序和功能 → 查找 "Npcap"
   ```

2. 检查 scapy 能否检测到接口
   ```python
   from scapy.all import get_if_list
   print(get_if_list())
   ```

3. 尝试重新安装 Npcap，确保勾选 "WinPcap 兼容模式"

### 2.2 抓不到数据包

| 场景 | 原因 | 解决 |
|------|------|------|
| 选了错误的接口 | 多网卡环境选了虚拟网卡 | 选择物理网卡接口 |
| BPF 过滤器太严格 | 过滤条件匹配不到流量 | 临时去掉过滤器验证 |
| 虚拟机环境 | 混杂模式未启用 | 启用网卡的混杂模式 |
| 交换机环境 | 端口未镜像 | 配置交换机端口镜像 |

### 2.3 抓包丢包严重

**排查**：

1. 查看丢包计数器
   ```python
   # 在程序日志中搜索
   "Queue overflow: dropped packets"
   ```

2. 减少分析负担
   - 启用 BPF 过滤器减少无关流量
   - 关闭不需要的深度协议解析

3. 检查系统资源
   ```bash
   # CPU 使用率
   top -p $(pgrep -f main.py)

   # 内存使用
   ps aux | grep main.py
   ```

## 3. 性能问题

### 3.1 界面卡顿

| 症状 | 原因 | 解决 |
|------|------|------|
| 图表更新卡 | 流量过大，刷新频率过高 | 降低图表刷新频率 |
| 列表滚动慢 | PacketTable 行数过多 | 自动清理超过 10000 行的旧数据 |
| 操作延迟 > 500ms | 主线程被阻塞 | 检查是否有耗时操作在主线程执行 |

### 3.2 内存持续增长

**排查**：

1. 检查数据包缓存是否清理
   - 正常：缓存上限 10000 条
   - 异常：缓存无限增长 → 检查 `PacketTable` 清理逻辑

2. 检查数据库大小
   ```bash
   ls -lh monitor.db
   ```

3. 使用内存分析
   ```python
   import tracemalloc
   tracemalloc.start()
   # ... 运行一段时间 ...
   snapshot = tracemalloc.take_snapshot()
   for stat in snapshot.statistics('lineno')[:10]:
       print(stat)
   ```

### 3.3 数据库查询慢

```sql
-- 检查表大小
SELECT COUNT(*) FROM packets;

-- 检查索引
SELECT name FROM sqlite_master WHERE type='index';

-- 如查询慢，手动归档
DELETE FROM packets WHERE timestamp < strftime('%s', 'now', '-7 days') * 1000;
VACUUM;
```

## 4. 告警问题

### 4.1 告警未触发

**检查清单**：

- [ ] 规则是否启用（`enabled = True`）
- [ ] 冷却期是否未过（检查 `cooldown_map`）
- [ ] 阈值是否设置合理（对比当前统计数据）
- [ ] 操作符是否正确（`gt` vs `lt`）

### 4.2 告警过多

- 增大 `cooldown_seconds`（默认 60 秒）
- 调整阈值到合理水平
- 考虑使用更精确的匹配条件

## 5. 日志查看

### 日志位置

| 平台 | 路径 |
|------|------|
| Windows | `%APPDATA%\NetworkMonitor\logs\` |
| Linux | `~/.local/share/network-monitor/logs/` |
| macOS | `~/Library/Logs/NetworkMonitor/` |

### 日志级别

调整日志级别获取更详细的信息：

```python
# 在 main.py 中临时修改
logging.basicConfig(level=logging.DEBUG)  # 最详细
logging.basicConfig(level=logging.INFO)   # 默认
logging.basicConfig(level=logging.WARNING) # 仅警告和错误
```

### 关键日志关键词

| 关键词 | 含义 |
|--------|------|
| `Capture started` | 抓包已启动 |
| `Queue overflow` | 数据包队列溢出 |
| `Parse error` | 协议解析失败 |
| `Alert triggered` | 告警已触发 |
| `Database error` | 数据库操作异常 |

## 6. 获取支持

如果以上方法无法解决你的问题：

1. 搜索 [GitHub Issues](https://github.com/<org>/network-monitor/issues) 是否有类似问题
2. 提交新的 Issue，附上：
   - 系统环境信息
   - 问题复现步骤
   - 相关日志（移除敏感信息）
   - 截图（如适用）

---

> **最后更新**：2026-04-29
