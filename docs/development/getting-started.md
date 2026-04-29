# 快速开始指南

本文档帮助你从零搭建开发环境并运行项目。

## 1. 环境要求

| 依赖 | 最低版本 | 推荐版本 |
|------|----------|----------|
| Python | 3.8 | 3.10+ |
| pip | 21.0+ | 最新 |
| Git | 2.30+ | 最新 |

### 操作系统要求

| 系统 | 版本 | 额外依赖 |
|------|------|----------|
| Windows | 10 / 11 | Npcap（抓包驱动） |
| Linux | Ubuntu 20.04+ | libpcap-dev |
| macOS | 12+ | Xcode Command Line Tools |

## 2. 安装步骤

### 2.1 克隆项目

```bash
git clone <repository-url>
cd network-monitor
```

### 2.2 创建虚拟环境（推荐）

```bash
# 使用 venv
python -m venv venv

# 激活虚拟环境
# Windows:
venv\Scripts\activate
# Linux/macOS:
source venv/bin/activate
```

### 2.3 安装依赖

```bash
pip install -r requirements.txt
```

### 2.4 安装抓包驱动

#### Windows

1. 下载 [Npcap](https://npcap.com/) 安装程序
2. 运行安装程序，勾选 "Install Npcap in WinPcap API-compatible Mode"
3. 安装完成后重启终端

#### Linux

```bash
sudo apt-get install libpcap-dev    # Debian/Ubuntu
sudo yum install libpcap-devel      # CentOS/RHEL
```

#### macOS

```bash
xcode-select --install
```

## 3. 运行项目

```bash
# Windows — 以管理员身份运行终端后执行
python src/main.py

# Linux/macOS
sudo python src/main.py
```

> **注意**：抓包功能需要管理员/root 权限。不使用管理员权限启动时，仅能查看已保存的历史数据。

## 4. 验证安装

启动后你应该看到：

1. 主窗口正常显示
2. 左侧面板列出可用的网络接口
3. 点击"开始捕获"后，数据包列表开始滚动

如果左侧接口列表为空，请检查：
- Npcap/libpcap 是否正确安装
- 是否以管理员权限运行
- 防火墙是否阻止了 scapy

## 5. 运行测试

```bash
# 运行所有测试
pytest tests/

# 运行指定模块测试
pytest tests/test_parser.py -v

# 查看覆盖率
pytest --cov=src tests/
```

## 6. 常见问题

### Q: `scapy` 导入报错
确保安装了完整依赖：`pip install scapy[complete]`

### Q: Windows 下提示 "No valid interfaces"
安装 Npcap 并重启终端，确认以管理员身份运行。

### Q: Linux 下 `permission denied`
使用 `sudo` 运行，或将当前用户加入 `pcap` 组：
```bash
sudo groupadd pcap
sudo usermod -a -G pcap $USER
```

### Q: macOS 下提示找不到 libpcap
安装 Xcode Command Line Tools：`xcode-select --install`

---

> **最后更新**：2026-04-29 | 如有问题请联系团队
