# 部署指南

本文档介绍如何将网络流量监控工具部署到目标环境。

## 1. 系统要求

| 项目 | 最低要求 |
|------|----------|
| CPU | 双核 x86_64 |
| 内存 | 2 GB（推荐 4 GB） |
| 硬盘 | 500 MB 可用空间 |
| 网卡 | 支持混杂模式 |

## 2. 安装方式

### 2.1 方式一：打包分发（推荐）

适用于最终用户，无需安装 Python 环境。

#### Windows

1. 下载 `network-monitor-setup-x.x.x.exe`
2. 双击运行安装向导
3. 安装过程中会自动安装 Npcap 驱动
4. 安装完成后，以管理员身份启动应用

#### Linux

```bash
# 下载 AppImage
chmod +x network-monitor-x.x.x.AppImage
sudo ./network-monitor-x.x.x.AppImage
```

### 2.2 方式二：源码安装

适用于开发者或需要自定义的场景。

```bash
# 克隆项目
git clone <repository-url>
cd network-monitor

# 创建虚拟环境
python -m venv venv
source venv/bin/activate   # Linux/macOS
# venv\Scripts\activate    # Windows

# 安装依赖
pip install -r requirements.txt
```

## 3. 打包构建

### 3.1 使用 PyInstaller

```bash
# 安装打包工具
pip install pyinstaller

# Windows 打包
pyinstaller --name "NetworkMonitor" \
    --windowed \
    --onefile \
    --icon assets/icon.ico \
    --add-data "assets;assets" \
    src/main.py

# Linux/macOS 打包
pyinstaller --name "NetworkMonitor" \
    --windowed \
    --onefile \
    --icon assets/icon.png \
    --add-data "assets:assets" \
    src/main.py
```

### 3.2 打包产物

| 平台 | 产物 | 大小（约） |
|------|------|-----------|
| Windows | `dist/NetworkMonitor.exe` | 80-120 MB |
| Linux | `dist/NetworkMonitor` | 60-100 MB |
| macOS | `dist/NetworkMonitor.app` | 80-120 MB |

## 4. 权限配置

### Windows

- 以管理员身份运行程序（右键 → 以管理员身份运行）
- 或为可执行文件设置"始终以管理员身份运行"属性

### Linux

```bash
# 方式一：使用 sudo
sudo ./NetworkMonitor

# 方式二：设置 capabilities（推荐，无需 sudo）
sudo setcap cap_net_raw,cap_net_admin+eip ./NetworkMonitor
```

### macOS

- 在"系统偏好设置 → 安全性与隐私"中允许应用运行
- 首次运行可能需要授权网络访问权限

## 5. 数据库配置

默认数据库文件位置：

| 平台 | 路径 |
|------|------|
| Windows | `%APPDATA%\NetworkMonitor\monitor.db` |
| Linux | `~/.local/share/network-monitor/monitor.db` |
| macOS | `~/Library/Application Support/NetworkMonitor/monitor.db` |

### 数据库维护

```bash
# 查看数据库大小
ls -lh monitor.db

# 手动归档旧数据（30天以上）
python scripts/archive_data.py --days 30

# 压缩数据库（删除归档数据后）
python scripts/compress_db.py
```

## 6. 防火墙配置

本工具不需要开放入站端口。如需远程访问捕获数据（未来功能），需开放以下端口：

| 端口 | 协议 | 用途 |
|------|------|------|
| 8080 | HTTP | REST API（可选） |

## 7. 更新与卸载

### 更新

- Windows：运行新版本安装程序，自动覆盖旧版本
- Linux：替换 AppImage 文件
- 源码安装：`git pull && pip install -r requirements.txt`

### 卸载

- Windows：控制面板 → 卸载程序
- Linux：删除 AppImage 文件及 `~/.local/share/network-monitor/`
- macOS：拖入废纸篓，删除 `~/Library/Application Support/NetworkMonitor/`

---

> **最后更新**：2026-04-29
