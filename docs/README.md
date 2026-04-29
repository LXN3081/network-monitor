# 项目文档中心

网络流量监控与分析工具的完整文档导航。

## 📂 文档结构

```
docs/
├── README.md                          ← 你在这里
├── architecture/                      ← 架构设计
│   ├── overview.md                    ← 系统架构总览
│   └── adr/                          ← 架构决策记录
│       ├── 001-python-pyqt5.md
│       ├── 002-scapy-dpkt.md
│       ├── 003-sqlite-storage.md
│       └── 004-thread-model.md
├── design/                            ← 详细设计
│   └── modules/                      ← 模块设计文档
│       ├── capture.md                ← 数据包捕获模块
│       ├── parser.md                 ← 协议解析模块
│       ├── statistics.md             ← 流量统计模块
│       ├── visualization.md          ← 可视化展示模块
│       └── alert.md                  ← 告警模块
├── development/                       ← 开发指南
│   ├── getting-started.md            ← 快速开始
│   ├── coding-standards.md           ← 编码规范
│   └── contributing.md               ← 贡献指南
├── operation/                         ← 运维指南
│   ├── deployment.md                 ← 部署指南
│   ├── troubleshooting.md            ← 故障排查
│   └── configuration.md              ← 配置参考
└── templates/                         ← 文档模板
    └── module-design-template.md     ← 模块设计文档模板
```

## 🔍 按角色导航

### 新成员入门

1. [项目 README](../README.md) — 了解项目全貌
2. [快速开始](development/getting-started.md) — 搭建开发环境
3. [编码规范](development/coding-standards.md) — 了解代码风格
4. [架构总览](architecture/overview.md) — 理解系统设计

### 功能开发

1. [架构总览](architecture/overview.md) — 系统分层与数据流
2. [对应模块设计文档](design/modules/) — 接口与数据结构
3. [编码规范](development/coding-standards.md) — 代码风格要求
4. [贡献指南](development/contributing.md) — PR 流程

### 架构决策

1. [架构总览](architecture/overview.md) — 三层架构设计
2. [ADR 目录](architecture/adr/) — 关键技术选型决策

### 运维部署

1. [部署指南](operation/deployment.md) — 安装与打包
2. [配置参考](operation/configuration.md) — 所有可配置项
3. [故障排查](operation/troubleshooting.md) — 常见问题解决

## 📝 文档规范

### 新建文档

1. 使用 [模块设计模板](templates/module-design-template.md) 创建模块设计文档
2. 文件名使用小写字母 + 连字符：`my-document.md`
3. 文档顶部注明版本号和最后更新日期

### 更新文档

- 修改代码后同步更新相关文档
- PR 中包含文档变更更容易获得批准
- 文档变更遵循与代码相同的 Review 流程

### 文档版本

| 版本 | 日期 | 变更说明 |
|------|------|----------|
| v1.0 | 2026-04-29 | 初始文档体系建立 |

---

> **文档维护者**：技术文档组 | **最后更新**：2026-04-29
