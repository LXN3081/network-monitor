"""告警模块。

基于用户配置的告警规则，对实时流量数据进行规则匹配，
触发分级告警通知并记录告警日志。
"""

import logging
import re
import time
import uuid
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

from src.data.models import Alert, AlertLevel, AlertRule, ParsedPacket, StatisticsSnapshot

logger = logging.getLogger(__name__)


class IAlertManager(ABC):
    """告警管理器抽象接口。"""

    @abstractmethod
    def check(self, packet: ParsedPacket, stats: StatisticsSnapshot) -> Optional[Alert]:
        """检查数据包/统计数据是否触发告警。"""

    @abstractmethod
    def add_rule(self, rule: AlertRule) -> str:
        """添加告警规则，返回规则 ID。"""

    @abstractmethod
    def remove_rule(self, rule_id: str) -> bool:
        """移除告警规则。"""

    @abstractmethod
    def list_rules(self) -> List[AlertRule]:
        """列出所有告警规则。"""

    @abstractmethod
    def get_alerts(self, level: Optional[str] = None, limit: int = 100) -> List[Alert]:
        """查询告警历史。"""


class IAlertNotifier(ABC):
    """告警通知器抽象接口。"""

    @abstractmethod
    def notify(self, alert: Alert) -> None:
        """发送告警通知。"""


class RuleEvaluator:
    """规则求值引擎，支持多种匹配操作符。"""

    OPERATORS = {"gt", "lt", "eq", "contains", "regex"}

    @classmethod
    def evaluate(cls, rule: AlertRule, context: Dict[str, Any]) -> bool:
        """评估规则是否匹配。

        Args:
            rule: 告警规则
            context: 包含字段值的上下文字典

        Returns:
            规则是否匹配
        """
        field_value = context.get(rule.field)
        if field_value is None:
            return False

        threshold = rule.threshold

        # 类型转换
        try:
            if rule.operator in ("gt", "lt"):
                field_value = float(field_value)
                threshold = float(threshold)
            elif rule.operator == "eq":
                threshold = type(field_value)(threshold)
        except (ValueError, TypeError):
            return False

        if rule.operator == "gt":
            return field_value > threshold
        elif rule.operator == "lt":
            return field_value < threshold
        elif rule.operator == "eq":
            if isinstance(threshold, str) and "," in threshold:
                return str(field_value) in [s.strip() for s in threshold.split(",")]
            return field_value == threshold
        elif rule.operator == "contains":
            return str(threshold) in str(field_value)
        elif rule.operator == "regex":
            try:
                return bool(re.search(str(threshold), str(field_value)))
            except re.error:
                return False

        return False


class UINotifier(IAlertNotifier):
    """UI 通知器，通过 Qt Signal 发送告警。"""

    def __init__(self):
        self._callback = None

    def set_callback(self, callback) -> None:
        """设置告警回调函数。"""
        self._callback = callback

    def notify(self, alert: Alert) -> None:
        if self._callback:
            try:
                self._callback(alert)
            except Exception as e:
                logger.error("UI notify callback error: %s", e)


class SoundNotifier(IAlertNotifier):
    """声音通知器，critical 级别播放提示音。"""

    def notify(self, alert: Alert) -> None:
        if alert.level == AlertLevel.CRITICAL.value:
            try:
                # 使用系统提示音
                import winsound

                winsound.Beep(1000, 300)
            except ImportError:
                # Linux/macOS 回退
                try:
                    import os

                    os.system("echo -e '\\a'")
                except Exception:
                    pass
            except Exception as e:
                logger.debug("Sound notification failed: %s", e)


class LogNotifier(IAlertNotifier):
    """日志通知器，将告警写入日志。"""

    def notify(self, alert: Alert) -> None:
        level_map = {
            AlertLevel.INFO.value: logging.INFO,
            AlertLevel.WARNING.value: logging.WARNING,
            AlertLevel.CRITICAL.value: logging.CRITICAL,
        }
        log_level = level_map.get(alert.level, logging.WARNING)
        logger.log(log_level, "ALERT: [%s] %s", alert.level.upper(), alert.message)


class AlertManager(IAlertManager):
    """告警管理器，协调规则匹配、通知分发和告警记录。"""

    def __init__(
        self,
        default_cooldown: int = 60,
        max_entries: int = 1000,
    ):
        """初始化告警管理器。

        Args:
            default_cooldown: 默认冷却时间（秒）
            max_entries: 内存中保留的最大告警条数
        """
        self._rules: Dict[str, AlertRule] = {}
        self._notifiers: List[IAlertNotifier] = []
        self._alert_log: List[Alert] = []
        self._cooldown_map: Dict[str, float] = {}
        self._default_cooldown = default_cooldown
        self._max_entries = max_entries

    def add_notifier(self, notifier: IAlertNotifier) -> None:
        """添加告警通知器。"""
        self._notifiers.append(notifier)

    def check(self, packet: ParsedPacket, stats: StatisticsSnapshot) -> Optional[Alert]:
        """遍历活跃规则，执行匹配。"""
        # 构建评估上下文
        context = {
            "rate_bps": stats.bytes_per_second,
            "rate_pps": stats.packets_per_second,
            "total_packets": stats.total_packets,
            "total_bytes": stats.total_bytes,
            "protocol": packet.protocol_display,
            "src_ip": packet.src_ip,
            "dst_ip": packet.dst_ip,
            "src_port": packet.src_port,
            "dst_port": packet.dst_port,
            "length": packet.length,
            "ttl": packet.ttl,
        }

        # 补充应用层字段
        if packet.application_layer:
            for key, value in packet.application_layer.details.items():
                context[f"app_{key}"] = value
            # DNS 特殊字段
            if packet.application_layer.protocol == "DNS":
                context["dns_query_length"] = len(
                    packet.application_layer.details.get("qname", "")
                )

        for rule in self._rules.values():
            if not rule.enabled:
                continue

            # 检查冷却期
            if self._is_in_cooldown(rule.id):
                continue

            # 评估规则
            if RuleEvaluator.evaluate(rule, context):
                alert = self._create_alert(rule, context)
                self._trigger_alert(alert)
                return alert

        return None

    def add_rule(self, rule: AlertRule) -> str:
        """添加告警规则。"""
        if not rule.id:
            rule.id = str(uuid.uuid4())
        self._rules[rule.id] = rule
        logger.info("Added alert rule: %s (%s)", rule.name, rule.id)
        return rule.id

    def remove_rule(self, rule_id: str) -> bool:
        """移除告警规则。"""
        if rule_id in self._rules:
            del self._rules[rule_id]
            self._cooldown_map.pop(rule_id, None)
            logger.info("Removed alert rule: %s", rule_id)
            return True
        return False

    def list_rules(self) -> List[AlertRule]:
        """列出所有告警规则。"""
        return list(self._rules.values())

    def get_alerts(self, level: Optional[str] = None, limit: int = 100) -> List[Alert]:
        """查询告警历史。"""
        alerts = self._alert_log
        if level:
            alerts = [a for a in alerts if a.level == level]
        return alerts[-limit:]

    def _is_in_cooldown(self, rule_id: str) -> bool:
        """检查规则是否在冷却期内。"""
        last_trigger = self._cooldown_map.get(rule_id, 0)
        rule = self._rules.get(rule_id)
        cooldown = rule.cooldown_seconds if rule else self._default_cooldown
        return (time.time() - last_trigger) < cooldown

    def _create_alert(self, rule: AlertRule, context: Dict[str, Any]) -> Alert:
        """创建告警记录。"""
        return Alert(
            id=str(uuid.uuid4()),
            timestamp=time.time(),
            rule_id=rule.id,
            rule_name=rule.name,
            level=rule.level,
            message=rule.format_message(context),
            details=context,
        )

    def _trigger_alert(self, alert: Alert) -> None:
        """触发告警：记录日志 + 分发通知。"""
        # 记录到内存
        self._alert_log.append(alert)
        if len(self._alert_log) > self._max_entries:
            self._alert_log = self._alert_log[-self._max_entries:]

        # 更新冷却期
        self._cooldown_map[alert.rule_id] = time.time()

        # 分发通知
        for notifier in self._notifiers:
            try:
                notifier.notify(alert)
            except Exception as e:
                logger.error("Notifier %s failed: %s", type(notifier).__name__, e)

        logger.debug("Alert triggered: %s", alert.message)

    def load_default_rules(self) -> None:
        """加载内置默认告警规则。"""
        defaults = [
            AlertRule(
                id="default-high-traffic",
                name="高流量告警",
                description="流量速率超过阈值",
                field="rate_bps",
                operator="gt",
                threshold=100_000_000,  # 100 Mbps
                level=AlertLevel.WARNING.value,
                cooldown_seconds=60,
            ),
            AlertRule(
                id="default-port-scan",
                name="可疑端口访问",
                description="检测到对常见恶意端口的访问",
                field="dst_port",
                operator="eq",
                threshold="22,23,445,3389,4444,5555",
                level=AlertLevel.CRITICAL.value,
                cooldown_seconds=30,
            ),
            AlertRule(
                id="default-icmp-flood",
                name="ICMP 洪水检测",
                description="ICMP 协议流量异常",
                field="protocol",
                operator="eq",
                threshold="ICMP",
                level=AlertLevel.INFO.value,
                cooldown_seconds=120,
            ),
        ]

        for rule in defaults:
            if rule.id not in self._rules:
                self.add_rule(rule)
