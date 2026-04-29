# 编码规范

本规范适用于项目所有 Python 代码，确保代码风格统一、可读性强、易于维护。

## 1. 基本约定

- **遵循 PEP 8**：以 Python 官方风格指南为基底
- **Python 版本**：最低兼容 3.8，可使用 `walrus operator`、`f-string` 等特性
- **行宽限制**：最大 120 字符
- **缩进**：4 个空格，禁止 Tab

## 2. 命名规范

| 类型 | 风格 | 示例 |
|------|------|------|
| 模块/包 | `snake_case` | `capture_manager.py` |
| 类 | `PascalCase` | `CaptureManager` |
| 函数/方法 | `snake_case` | `start_capture()` |
| 变量 | `snake_case` | `packet_count` |
| 常量 | `UPPER_SNAKE` | `MAX_QUEUE_SIZE` |
| 私有成员 | `_` 前缀 | `_internal_state` |
| 接口类 | `I` 前缀 | `ICapture` |
| 数据类 | 无特殊前缀 | `ParsedPacket` |

## 3. 类型注解

所有公开函数和方法**必须**包含类型注解：

```python
# ✅ 正确
def parse(self, packet: PacketWrapper) -> Optional[ParsedPacket]:
    ...

# ❌ 错误
def parse(self, packet):
    ...
```

使用 `typing` 模块：
- `Optional[X]` 表示可为 None
- `List[X]`, `Dict[str, X]` 明确集合类型
- `Any` 仅在确实无法确定时使用

## 4. 文档字符串

### 格式：Google Style

```python
def get_top_n(self, field: str, n: int = 10) -> List[Tuple[str, int]]:
    """获取指定字段的 Top N 排行。

    Args:
        field: 统计字段名，支持 "protocol", "src_ip", "dst_ip", "src_port", "dst_port"
        n: 返回的 Top 数量，默认 10

    Returns:
        按计数值降序排列的 (键, 计数) 列表

    Raises:
        ValueError: field 不在支持的字段列表中
    """
```

### 要求

| 范围 | 要求 |
|------|------|
| 公开类 | 类文档 + 所有公开方法文档 |
| 公开函数 | 必须有文档字符串 |
| 私有方法 | 建议有，简单方法可省略 |
| 模块 | 文件顶部一行说明 |

## 5. 导入顺序

按以下分组，组间空一行，组内按字母序：

```python
# 1. 标准库
import os
import threading
from typing import Optional, List

# 2. 第三方库
import scapy
from PyQt5.QtCore import QTimer

# 3. 项目内部
from src.core.capture import CaptureManager
from src.data.models import ParsedPacket
```

## 6. 异常处理

### 自定义异常层级

```python
class NetworkMonitorError(Exception):
    """项目基础异常"""

class InterfaceNotFoundError(NetworkMonitorError):
    """网络接口不存在"""

class FilterSyntaxError(NetworkMonitorError):
    """BPF 过滤器语法错误"""

class ParseError(NetworkMonitorError):
    """协议解析异常"""
```

### 规则

- **不要使用裸 `except`**：至少 `except Exception`
- **不要静默吞异常**：必须日志记录或重新抛出
- **尽量捕获具体异常**：`except ValueError` 而非 `except Exception`
- **资源释放用 `finally`** 或上下文管理器

```python
# ✅ 正确
try:
    result = self.parse(packet)
except ParseError as e:
    logger.warning(f"Parse failed: {e}")
    return None

# ❌ 错误
try:
    result = self.parse(packet)
except:
    pass
```

## 7. 线程安全

- UI 操作**必须在主线程**中执行，使用 `Signal/Slot` 跨线程通信
- 共享数据必须加锁，优先使用 `threading.Lock`
- 队列使用 `queue.Queue`，不使用 `list` + 手动锁

```python
# ✅ 正确：通过 Signal 更新 UI
self.packet_ready.emit(parsed_packet)

# ❌ 错误：直接在子线程操作 UI
self.table_widget.addRow(parsed_packet)
```

## 8. 日志规范

```python
import logging

logger = logging.getLogger(__name__)

# 级别使用指南
logger.debug("Packet queue size: %d", queue.qsize())     # 开发调试
logger.info("Capture started on %s", interface)            # 关键流程
logger.warning("Queue nearly full: %d/10000", size)       # 需要关注
logger.error("Database write failed: %s", exc)            # 功能异常
```

- 使用 `%s` 占位符，不用 f-string（避免不必要的字符串格式化开销）
- 每个模块使用 `__name__` 作为 logger 名称

## 9. 测试要求

- 公开函数必须有对应的单元测试
- 测试文件命名：`test_<module_name>.py`
- 测试类命名：`Test<ClassName>`
- 使用 `pytest` + `pytest-mock`
- 覆盖率目标：核心模块 > 80%

## 10. 工具配置

### 推荐开发工具

| 工具 | 用途 | 配置文件 |
|------|------|----------|
| `black` | 代码格式化 | `pyproject.toml` |
| `isort` | 导入排序 | `pyproject.toml` |
| `flake8` | 代码检查 | `.flake8` |
| `mypy` | 类型检查 | `mypy.ini` |
| `pytest` | 测试框架 | `pytest.ini` |

### pre-commit 配置

建议启用 `pre-commit` 在提交前自动检查：

```yaml
# .pre-commit-config.yaml
repos:
  - repo: https://github.com/psf/black
    rev: 23.12.0
    hooks:
      - id: black
  - repo: https://github.com/pycqa/isort
    rev: 5.13.0
    hooks:
      - id: isort
  - repo: https://github.com/pycqa/flake8
    rev: 7.0.0
    hooks:
      - id: flake8
```

---

> **最后更新**：2026-04-29 | 如有疑问请提出 Issue 讨论
