"""协议解析模块。

负责将原始网络数据包解析为结构化的协议信息。
采用两阶段解析策略：阶段一快速解析(dpkt)、阶段二深度解析(scapy)。
"""

import logging
import time
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

from src.data.models import ApplicationLayer, PacketWrapper, ParsedPacket
from src.utils.exceptions import ParseError

logger = logging.getLogger(__name__)


class IParser(ABC):
    """协议解析器抽象接口。"""

    @abstractmethod
    def parse(self, packet: PacketWrapper) -> Optional[ParsedPacket]:
        """解析单个数据包，返回结构化结果。"""

    @abstractmethod
    def supports(self, protocol: str) -> bool:
        """判断是否支持指定协议的解析。"""


class IParserRegistry(ABC):
    """解析器注册表接口。"""

    @abstractmethod
    def register(self, protocol: str, parser: IParser) -> None:
        """注册协议解析器。"""

    @abstractmethod
    def get_parser(self, protocol: str) -> Optional[IParser]:
        """获取指定协议的解析器。"""

    @abstractmethod
    def list_protocols(self) -> List[str]:
        """列出所有已注册的协议。"""


class FastParser(IParser):
    """基于 dpkt 的快速解析器，用于阶段一。

    提取 L2-L4 基础信息，耗时约 5μs/包。
    """

    def parse(self, packet: PacketWrapper) -> Optional[ParsedPacket]:
        """快速解析原始数据包。"""
        start = time.perf_counter()

        result = ParsedPacket(
            timestamp=packet.timestamp,
            length=packet.length,
        )

        try:
            import dpkt

            eth = dpkt.ethernet.Ethernet(packet.raw_data)
            result.src_mac = self._format_mac(eth.src)
            result.dst_mac = self._format_mac(eth.dst)
            result.ethertype = eth.type

            # IPv4
            if isinstance(eth.data, dpkt.ip.IP):
                ip = eth.data
                result.src_ip = self._inet_to_str(ip.src)
                result.dst_ip = self._inet_to_str(ip.dst)
                result.ip_version = 4
                result.ttl = ip.ttl
                result.protocol_l3 = "IPv4"

                # TCP
                if isinstance(ip.data, dpkt.tcp.TCP):
                    tcp = ip.data
                    result.protocol_l4 = "TCP"
                    result.src_port = tcp.sport
                    result.dst_port = tcp.dport
                    result.tcp_flags = self._tcp_flags_str(tcp.flags)

                # UDP
                elif isinstance(ip.data, dpkt.udp.UDP):
                    udp = ip.data
                    result.protocol_l4 = "UDP"
                    result.src_port = udp.sport
                    result.dst_port = udp.dport

                # ICMP
                elif isinstance(ip.data, dpkt.icmp.ICMP):
                    result.protocol_l4 = "ICMP"

            # IPv6
            elif isinstance(eth.data, dpkt.ip6.IP6):
                ip6 = eth.data
                result.src_ip = self._inet6_to_str(ip6.src)
                result.dst_ip = self._inet6_to_str(ip6.dst)
                result.ip_version = 6
                result.ttl = ip6.hlim
                result.protocol_l3 = "IPv6"

                if isinstance(ip6.data, dpkt.tcp.TCP):
                    tcp = ip6.data
                    result.protocol_l4 = "TCP"
                    result.src_port = tcp.sport
                    result.dst_port = tcp.dport
                    result.tcp_flags = self._tcp_flags_str(tcp.flags)
                elif isinstance(ip6.data, dpkt.udp.UDP):
                    udp = ip6.data
                    result.protocol_l4 = "UDP"
                    result.src_port = udp.sport
                    result.dst_port = udp.dport

            # ARP
            elif isinstance(eth.data, dpkt.arp.ARP):
                result.protocol_l3 = "ARP"

        except Exception as e:
            logger.debug("Fast parse failed: %s", e)
            result.truncated = True

        elapsed = (time.perf_counter() - start) * 1_000_000
        result.parse_time_us = int(elapsed)
        result.parse_depth = "fast"
        return result

    def supports(self, protocol: str) -> bool:
        return protocol in ("Ethernet", "IPv4", "IPv6", "TCP", "UDP", "ICMP", "ARP")

    @staticmethod
    def _format_mac(mac_bytes: bytes) -> str:
        """格式化 MAC 地址。"""
        return ":".join(f"{b:02x}" for b in mac_bytes)

    @staticmethod
    def _inet_to_str(inet_bytes: bytes) -> str:
        """将 dpkt IP 地址字节转为字符串。"""
        import socket

        try:
            return socket.inet_ntoa(inet_bytes)
        except (OSError, TypeError):
            return ""

    @staticmethod
    def _inet6_to_str(inet6_bytes: bytes) -> str:
        """将 dpkt IPv6 地址字节转为字符串。"""
        import socket

        try:
            return socket.inet_ntop(socket.AF_INET6, inet6_bytes)
        except (OSError, TypeError):
            return ""

    @staticmethod
    def _tcp_flags_str(flags: int) -> str:
        """将 TCP flags 转为可读字符串。"""
        flag_chars = []
        if flags & 0x01:
            flag_chars.append("F")  # FIN
        if flags & 0x02:
            flag_chars.append("S")  # SYN
        if flags & 0x04:
            flag_chars.append("R")  # RST
        if flags & 0x08:
            flag_chars.append("P")  # PSH
        if flags & 0x10:
            flag_chars.append("A")  # ACK
        if flags & 0x20:
            flag_chars.append("U")  # URG
        return "".join(flag_chars) if flag_chars else "."


class DeepParser(IParser):
    """基于 scapy 的深度解析器，用于阶段二。

    提取 L7 应用层协议详情，耗时约 50μs/包。
    """

    # 需要深度解析的端口-协议映射
    PORT_PROTOCOL_MAP = {
        53: "DNS",
        80: "HTTP",
        443: "HTTPS",
        25: "SMTP",
        110: "POP3",
        143: "IMAP",
    }

    def __init__(self, deep_protocols: Optional[List[str]] = None):
        """初始化深度解析器。

        Args:
            deep_protocols: 启用深度解析的协议列表
        """
        self.deep_protocols = set(deep_protocols or ["DNS", "HTTP", "ARP"])

    def parse(self, packet: PacketWrapper) -> Optional[ParsedPacket]:
        """深度解析原始数据包（仅提取应用层）。"""
        try:
            import os
            if os.name == "nt":
                os.environ.setdefault("ProgramFiles", r"C:\Program Files")
                os.environ.setdefault("ProgramFiles(x86)", r"C:\Program Files (x86)")

            from scapy.all import ARP, DNS, IP, TCP, Raw, Ether

            # 使用 scapy 解析
            scapy_pkt = Ether(packet.raw_data)

            app_layer = None

            # DNS 解析
            if "DNS" in self.deep_protocols and scapy_pkt.haslayer(DNS):
                dns = scapy_pkt[DNS]
                app_layer = self._parse_dns(dns)

            # HTTP 解析
            elif "HTTP" in self.deep_protocols and scapy_pkt.haslayer(TCP):
                tcp = scapy_pkt[TCP]
                if tcp.dport in (80, 8080) or tcp.sport in (80, 8080):
                    app_layer = self._parse_http(scapy_pkt)

            # ARP 解析
            elif "ARP" in self.deep_protocols and scapy_pkt.haslayer(ARP):
                arp = scapy_pkt[ARP]
                app_layer = ApplicationLayer(
                    protocol="ARP",
                    details={
                        "op": "Request" if arp.op == 1 else "Reply",
                        "hw_src": arp.hwsrc,
                        "hw_dst": arp.hwdst,
                        "psrc": arp.psrc,
                        "pdst": arp.pdst,
                    },
                )

            return ParsedPacket(application_layer=app_layer) if app_layer else None

        except Exception as e:
            logger.debug("Deep parse failed: %s", e)
            return None

    def supports(self, protocol: str) -> bool:
        return protocol in self.deep_protocols

    def _parse_dns(self, dns) -> ApplicationLayer:
        """解析 DNS 协议。"""
        details: Dict[str, Any] = {
            "qr": dns.qr,
            "opcode": dns.opcode,
        }

        # 查询名称
        if dns.qd and dns.qd.qname:
            qname = dns.qd.qname.decode("utf-8", errors="replace")
            details["qname"] = qname
            details["qtype"] = dns.qd.qtype

        # 应答记录
        answers = []
        if dns.an:
            for rr in dns.an:
                try:
                    rdata = rr.rdata if isinstance(rr.rdata, str) else str(rr.rdata)
                    answers.append(rdata)
                except Exception:
                    pass
        if answers:
            details["answers"] = answers

        return ApplicationLayer(protocol="DNS", details=details)

    def _parse_http(self, pkt) -> Optional[ApplicationLayer]:
        """解析 HTTP 协议。"""
        from scapy.all import Raw

        if not pkt.haslayer(Raw):
            return None

        try:
            payload = pkt[Raw].load.decode("utf-8", errors="replace")
            lines = payload.split("\r\n")
            if not lines:
                return None

            first_line = lines[0]

            # HTTP 请求
            if first_line.startswith(("GET", "POST", "PUT", "DELETE", "HEAD", "OPTIONS", "PATCH")):
                parts = first_line.split(" ", 2)
                details = {
                    "method": parts[0] if len(parts) > 0 else "",
                    "uri": parts[1] if len(parts) > 1 else "",
                    "host": "",
                }
                # 解析 Host 头
                for line in lines[1:]:
                    if line.lower().startswith("host:"):
                        details["host"] = line.split(":", 1)[1].strip()
                        break
                return ApplicationLayer(protocol="HTTP", details=details)

            # HTTP 响应
            elif first_line.startswith("HTTP/"):
                parts = first_line.split(" ", 2)
                details = {
                    "status_code": int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 0,
                    "reason": parts[2] if len(parts) > 2 else "",
                    "content_type": "",
                }
                for line in lines[1:]:
                    if line.lower().startswith("content-type:"):
                        details["content_type"] = line.split(":", 1)[1].strip()
                        break
                return ApplicationLayer(protocol="HTTP", details=details)

        except Exception as e:
            logger.debug("HTTP parse failed: %s", e)

        return None


class ParserEngine:
    """解析引擎，协调快速解析和深度解析。"""

    def __init__(self, deep_protocols: Optional[List[str]] = None):
        """初始化解析引擎。

        Args:
            deep_protocols: 启用深度解析的协议列表
        """
        self._fast_parser = FastParser()
        self._deep_parser = DeepParser(deep_protocols)
        self._custom_parsers: Dict[str, IParser] = {}

    def register_parser(self, protocol: str, parser: IParser) -> None:
        """注册自定义解析器。"""
        self._custom_parsers[protocol] = parser
        logger.info("Registered custom parser for %s", protocol)

    def parse(self, packet: PacketWrapper) -> ParsedPacket:
        """两阶段解析数据包。

        Args:
            packet: 原始数据包包装

        Returns:
            完整的解析结果
        """
        # 阶段一：快速解析
        result = self._fast_parser.parse(packet)
        if result is None:
            result = ParsedPacket(
                timestamp=packet.timestamp,
                length=packet.length,
            )

        # 阶段二：深度解析（仅对需要深度解析的协议）
        if self._should_deep_parse(result):
            deep_result = self._deep_parser.parse(packet)
            if deep_result and deep_result.application_layer:
                result.application_layer = deep_result.application_layer
                result.parse_depth = "deep"

        # 自定义解析器
        if result.protocol_l4 in self._custom_parsers:
            custom_result = self._custom_parsers[result.protocol_l4].parse(packet)
            if custom_result and custom_result.application_layer:
                result.application_layer = custom_result.application_layer

        return result

    def _should_deep_parse(self, parsed: ParsedPacket) -> bool:
        """判断是否需要深度解析。"""
        # ARP 直接进入深度解析
        if parsed.protocol_l3 == "ARP":
            return "ARP" in self._deep_parser.deep_protocols

        # DNS (端口 53)
        if parsed.dst_port == 53 or parsed.src_port == 53:
            return "DNS" in self._deep_parser.deep_protocols

        # HTTP (端口 80)
        if parsed.dst_port in (80, 8080) or parsed.src_port in (80, 8080):
            return "HTTP" in self._deep_parser.deep_protocols

        return False
