# 贡献指南

感谢你对网络流量监控工具项目的关注！本文档介绍如何参与项目开发。

## 1. 贡献流程

```
Fork → Clone → Branch → Develop → Test → Commit → PR → Review → Merge
```

### 1.1 Fork 与 Clone

1. 在项目仓库页面点击 "Fork"
2. Clone 你 Fork 的仓库到本地

```bash
git clone https://github.com/<your-username>/network-monitor.git
cd network-monitor
git remote add upstream https://github.com/<org>/network-monitor.git
```

### 1.2 创建分支

```bash
# 从最新的 main 创建分支
git checkout main
git pull upstream main
git checkout -b feature/your-feature-name
```

**分支命名规范**：

| 类型 | 前缀 | 示例 |
|------|------|------|
| 新功能 | `feature/` | `feature/dns-deep-parse` |
| 修复 | `fix/` | `fix/memory-leak-capture` |
| 重构 | `refactor/` | `refactor/alert-engine` |
| 文档 | `docs/` | `docs/add-api-reference` |

### 1.3 开发与测试

```bash
# 安装开发依赖
pip install -r requirements-dev.txt

# 运行测试
pytest tests/ -v

# 代码检查
flake8 src/
mypy src/
black --check src/
```

### 1.4 提交代码

**Commit 消息格式**（Conventional Commits）：

```
<type>(<scope>): <subject>

<body>

<footer>
```

| type | 说明 |
|------|------|
| `feat` | 新功能 |
| `fix` | 修复 Bug |
| `refactor` | 重构（不改变功能） |
| `docs` | 文档变更 |
| `test` | 测试相关 |
| `chore` | 构建/工具变更 |

示例：

```
feat(parser): add HTTP/2 header parsing support

Implement HTTP/2 header field extraction using scapy's
HTTP/2 dissector. Currently supports :method, :path,
and :authority pseudo-headers.

Closes #42
```

### 1.5 提交 Pull Request

1. 推送到你的 Fork：
```bash
git push origin feature/your-feature-name
```

2. 在 GitHub 上创建 Pull Request，目标分支为 `main`

3. PR 描述模板：
```markdown
## 变更说明
<!-- 描述做了什么变更 -->

## 关联 Issue
<!-- Closes #xxx -->

## 测试
<!-- 如何测试本次变更 -->

## 检查清单
- [ ] 代码遵循编码规范
- [ ] 已添加/更新测试
- [ ] 测试全部通过
- [ ] 已更新相关文档
```

## 2. 代码审查标准

PR 需至少 1 位 Reviewer 批准后方可合并。审查关注点：

| 维度 | 标准 |
|------|------|
| 正确性 | 逻辑正确、边界情况处理 |
| 可读性 | 命名清晰、注释适当 |
| 规范 | 符合编码规范、类型注解完整 |
| 测试 | 核心逻辑有测试覆盖 |
| 文档 | 公开接口有文档字符串 |
| 性能 | 无明显性能退化 |

## 3. 报告 Bug

使用 GitHub Issues 提交 Bug 报告，请包含：

```markdown
## Bug 描述
<!-- 简要描述问题 -->

## 复现步骤
1. ...
2. ...

## 期望行为
<!-- 正确的行为应该是什么 -->

## 实际行为
<!-- 实际发生了什么 -->

## 环境信息
- 操作系统：
- Python 版本：
- 应用版本：

## 日志/截图
<!-- 如有 -->
```

## 4. 功能建议

欢迎通过 Issue 提出功能建议，请说明：

- 需求场景（解决什么问题）
- 期望的行为
- 可能的实现思路（可选）

## 5. 文档贡献

文档位于 `docs/` 目录，使用 Markdown 格式。修改文档同样需要走 PR 流程。

文档规范：
- 文件名使用小写字母 + 连字符：`getting-started.md`
- 每个文档顶部注明版本和最后更新日期
- 代码块标注语言类型：`` ```python ``

---

> **最后更新**：2026-04-29
