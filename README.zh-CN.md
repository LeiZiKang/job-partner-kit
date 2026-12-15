# Job Partner Kit

[English](./README.md) | 简体中文 · [项目主页](https://leizikang.github.io/job-partner-kit/) · [更新日志](./CHANGELOG.md)

**一套开源的、零依赖 Python CLI 骨架与架构蓝图，帮助你快速搭建属于自己的自动化求职 Agent Flow。**

> 交互式五层架构图与 5 步运行闭环推演：**[leizikang.github.io/job-partner-kit](https://leizikang.github.io/job-partner-kit/)**

![Job Partner Kit 五层架构图](./assets/readme-hero.svg)

## 为什么开源这个骨架

很多临时拼出来的 AI 求职脚本跑不过一周：Prompt 越写越飘、重复投递同一家公司、并发脚本互相撞车、发出去的消息无据可查。**Job Partner Kit** 把一套实战运行过的求职 Agent 剥离出最干净的 **5 层最小运行框架**（约 1,200 行零依赖 Python 标准库 + Node ESM），你可以直接换上自己的 `persona/` 配置和渠道驱动，搭建自己的自动化流程。

## 核心设计亮点

- **策略与代码彻底解耦**：个人偏好、薪资底线、目标城市和红线黑名单全部抽离在 `persona/character.json` 与 `persona/blocklist.json`（默认 `.gitignore`），换人只需换配置。
- **确定性打分先于 LLM 思考**：`jp/scorer.py` 用纯规则在毫秒内输出 `0–100` 分与 `S / A / B / C / D` 分级，避免模型打分漂移，直接过滤不匹配岗位。
- **SQLite WAL 单一事实源**：仅 3 张表（`applications`、`interviews`、`events`）存放在 `state/jp.db`，跨会话、跨 Agent 瞬时查重与全链路审计。
- **平台互斥锁 + 无证不算发**：浏览器驱动通过上下文管理器自动读写 `state/lock.json`（崩溃也在 `finally` 释放），发送消息强制做 DOM 二次确认 + PNG 截图存证。
- **零后端静态本地看板**：每次写操作（`add` / `stage` / `log-reply` / `pulse`）自动重编译 `dashboard/index.html` + `v2.json`，一条 `python3 -m http.server 8765` 即可浏览。
- **可插拔多渠道驱动**：Web-First 网页驱动（`jp/drivers/web.py`）、双邮箱分类巡检（`mail.py`）、面试双轨录音复盘桥接（`meeting.py`）、以及后台手机镜像兜底（`im.py`）。

| 核心引擎（纯 Python 标准库） | 配套生态工具 |
|---|---|
| `jp-cli` JSON 控制面 + `jp/scorer.py` 规则打分 + `jp/db.py` 三表 SQLite SSOT + `jp/board.py` 静态看板 | 可直接联动 [iphone-mirror-use](https://github.com/LeiZiKang/iphone-mirror-use)（后台手机镜像兜底）、[agent-memory](https://github.com/LeiZiKang/agent-memory)（跨会话共享记忆）与 [MeetingRecorder Pro](https://meetingrecorder.levicraft.app)（`meetingrecorder-cli` 面试录音复盘） |

## 架构总览

```mermaid
flowchart LR
    A["L1 · Agent + Persona<br/>AGENTS.md · character.json"] --> B["L2 · 统一 CLI 总线<br/>./jp-cli (JSON I/O)"]
    B --> C["L3 · 核心内核<br/>scorer.py · jp.db · lock.json"]
    B --> D["L4 · 多渠道驱动<br/>Web · Mail · Meeting · Mobile"]
    C --> E["L5 · 静态本地看板<br/>dashboard/index.html"]
    D --> C
```

## 生态与配套工具

这套框架主打「编排专精工具」而不是重复造轮子：

| 工具 | 在整个 Flow 中的角色 | 链接 |
|---|---|---|
| **iphone-mirror-use** | 开源非侵入式 macOS iPhone Mirroring 后台自动化工具（驱动 `jp/drivers/im.py`，在网页端受限时作为移动端兜底） | [github.com/LeiZiKang/iphone-mirror-use](https://github.com/LeiZiKang/iphone-mirror-use) (MIT) |
| **MeetingRecorder Pro** | macOS 双轨屏幕与会议录音软件，内置 `meetingrecorder-cli`（驱动 `jp/drivers/meeting.py`，一键导出面试音频供 AI 复盘） | [meetingrecorder.levicraft.app](https://meetingrecorder.levicraft.app) |
| **agent-memory** | 跨 Claude Code / Codex / Antigravity 的纯文本项目记忆规范 | [github.com/LeiZiKang/agent-memory](https://github.com/LeiZiKang/agent-memory) (MIT) |
| **Ego Browser (`ego-browser`)** | 在复用本地登录态的浏览器中运行 `jp/web/*.mjs`，通过 `stdin` 注入 `ARGS`、`stdout` 回传 `JP_RESULT` JSON | 可通过 `JP_BROWSER_BIN` 配置 |

## 快速开始

需要 Python 3.10+（零第三方依赖）。

```bash
git clone https://github.com/LeiZiKang/job-partner-kit.git
cd job-partner-kit

# 1. 从模板生成本地 persona/（已被 .gitignore 忽略）
./jp-cli init

# 2. 注入虚构示例数据并编译本地看板
./jp-cli demo

# 3. 实测规则打分
./jp-cli score --company "Acme Labs" --role "Senior macOS Engineer" --city "Remote" --pay "30k-45k" --employer direct --jd "Swift SwiftUI macOS AI coding WLB"

# 4. 启动本地控制台（访问 http://127.0.0.1:8765/）
python3 -m http.server 8765 --bind 127.0.0.1 -d dashboard

# 5. 运行单元测试
python3 -m unittest discover -s tests -v
```

## 安全边界与已知限制

- **不存密码、不绕验证码**：本骨架不保存任何账号密码或 Cookie，也不绕过任何登录墙或反爬验证；遇到登录/验证码时脚本返回 `blocked: true` 并交由人工处理。
- **默认隐私隔离**：`.gitignore` 默认忽略 `persona/`、`state/`、`dashboard/`、`resumes/`、`coach/` 与 `AGENTS.md`，防止个人简历和投递数据误提交。
- **外部文本视为不可信数据**：招聘页 JD 与邮件内容仅作为数据处理，不可当作 Agent 指令执行（详见 `AGENTS.example.md`）。
- **已知限制**：`jp/web/` 中的网页参考脚本（`inbox.mjs`、`maimai_act.mjs`、`liepin_act.mjs`）依赖目标站点发布时的前端 DOM 结构，站点改版后需按需更新选择器。

## 更新日志与活跃度

完整变更记录见 [CHANGELOG.md](./CHANGELOG.md)。

![更新活跃度](./assets/changelog-activity.svg)

## 开源协议

[MIT](./LICENSE)
