"""自定义异常层级。

提供清晰的异常分类，便于上层精确捕获和处理。
"""


class NetworkMonitorError(Exception):
    """项目基础异常。"""

    pass


class InterfaceNotFoundError(NetworkMonitorError):
    """网络接口不存在。"""

    def __init__(self, interface: str = ""):
        self.interface = interface
        super().__init__(f"Network interface not found: {interface}")


class FilterSyntaxError(NetworkMonitorError):
    """BPF 过滤器语法错误。"""

    def __init__(self, filter_expr: str = "", detail: str = ""):
        self.filter_expr = filter_expr
        self.detail = detail
        msg = f"BPF filter syntax error: {filter_expr}"
        if detail:
            msg += f" ({detail})"
        super().__init__(msg)


class CaptureError(NetworkMonitorError):
    """数据包捕获异常。"""

    pass


class ParseError(NetworkMonitorError):
    """协议解析异常。"""

    def __init__(self, protocol: str = "", detail: str = ""):
        self.protocol = protocol
        self.detail = detail
        msg = f"Parse error"
        if protocol:
            msg += f" [{protocol}]"
        if detail:
            msg += f": {detail}"
        super().__init__(msg)


class DatabaseError(NetworkMonitorError):
    """数据库操作异常。"""

    pass


class AlertRuleError(NetworkMonitorError):
    """告警规则相关异常。"""

    pass


class ConfigError(NetworkMonitorError):
    """配置相关异常。"""

    pass
