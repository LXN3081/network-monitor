# 网络流量监控与分析工具

实时捕获、监控和分析网络流量的桌面应用程序，帮助网络管理员和安全工程师识别异常流量、进行网络诊断和问题排查。

## 功能特性

- **实时抓包** — 支持选择网络接口、BPF 过滤器语法、暂停/恢复捕获、导出 PCAP
- **协议解析** — Ethernet / IPv4/IPv6 / TCP / UDP / HTTP(S) / DNS / ARP
- **流量统计** — 实时速率（bps/Kbps/Mbps）、按协议/IP/端口分类统计
- **可视化展示** — 流量趋势折线图、协议分布饼图、IP 排行柱状图
- **告警系统** — 阈值规则配置、告警日志、分级告警（info/warning/critical）

## 技术栈

| 组件 | 技术 | 说明 |
|------|------|------|
| 后端 | Python 3.8+ | 丰富的网络库支持 |
| 界面 | PyQt5 | 跨平台桌面 GUI |
| 抓包 | scapy / dpkt | 数据包捕获与处理 |
| 存储 | SQLite | 轻量级本地数据库 |
| 绘图 | pyqtgraph | 高性能实时图表 |

## 快速开始

### 环境要求

- Python 3.8+
- Windows 10/11、Linux (Ubuntu 20.04+) 或 macOS
- 管理员/root 权限（抓包需要）

### 安装

```bash
# 克隆项目
git clone <repository-url>
cd network-monitor

# 安装依赖
pip install -r requirements.txt
```

### 运行

```bash
# 需要管理员权限
sudo python src/main.py       # Linux/macOS
python src/main.py             # Windows（以管理员身份运行终端）
```

## 项目结构

```
network-monitor/
├── src/
│   ├── main.py              # 程序入口
│   ├── ui/                  # UI 层
│   │   ├── main_window.py   # 主窗口
│   │   └── widgets/         # 自定义组件
│   ├── core/                # 核心逻辑
│   │   ├── capture.py       # 抓包模块
│   │   ├── parser.py        # 协议解析
│   │   └── analyzer.py      # 流量分析
│   ├── data/                # 数据层
│   │   ├── database.py      # 数据库操作
│   │   └── models.py        # 数据模型
│   └── utils/               # 工具函数
├── docs/                    # 项目文档
├── requirements.txt         # 依赖列表
├── CHANGELOG.md             # 变更记录
└── README.md                # 本文件
```

## 文档导航

| 文档 | 说明 |
|------|------|
| [架构设计](docs/architecture/overview.md) | 系统架构与设计决策 |
| [模块设计](docs/design/modules/) | 各模块详细设计 |
| [快速上手](docs/development/getting-started.md) | 开发环境搭建 |
| [编码规范](docs/development/coding-standards.md) | 代码风格与约定 |
| [贡献指南](docs/development/contributing.md) | 参与项目开发 |
| [部署指南](docs/operation/deployment.md) | 安装与部署 |
| [故障排查](docs/operation/troubleshooting.md) | 常见问题解决 |

## 性能指标

- 抓包能力：10,000+ 包/秒
- 界面响应延迟：< 100ms
- 内存占用：< 500MB（正常运行状态）

## 许可证

[待定]

## 联系方式

[待定]
