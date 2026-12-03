# 插件启停台 · Plugin Switchboard

> 能够让所有桌面 AI 快速在本地部署 skills 的最佳工具

一个跑在本机的轻量服务，用图形界面、命令行或 HTTP API 统一管理桌面 AI 的**插件**与 **skills（技能）**：随时启停、按场景一键切换预设、从 GitHub 仓库一键安装技能目录。服务于 ZCode / WorkBuddy 等共用 `~/.agents/skills` 与 `~/.zcode/cli/config.json` 的桌面 AI 工具链，不上传任何数据，只监听 `127.0.0.1`。

---

## 为什么做这个

技能（skills）正在成为桌面 AI 的“能力插件”，但实际用起来常遇到几个问题：

- 技能越来越多，全开会互相干扰、也吃上下文；全关又等于没有能力。
- 不同任务需要不同组合：写方案、做文档、画图、浏览器自动化……每次手动开关很烦。
- 看到 GitHub 上的好技能，安装要手动找目录、拷文件、处理覆盖和失败残留。
- 桌面 AI 之间配置不通用，同一个技能想在多个 AI 里用，得重复折腾。

**插件启停台**把这些事收进一个本地控制台：一个开关面板 + 一套预设 + 一个技能市场 + 一组给 AI 自己调用的 API。AI 可以直接说“帮我切到文档处理模式”，或者“安装 mermaid 技能”，然后由它调用接口完成。

---

## 特性

- 🖥️ **图形界面**：浏览器打开即用，插件/技能状态一眼看全，开关即时生效（新会话）。
- ⌨️ **命令行**：`list / catalog / on / off / preset / install`，无 Web 服务也能操作，方便脚本化。
- 🤖 **AI 友好 API**：`GET /api/schema` 机器可读自描述，任何能发 HTTP 请求的桌面 AI 都能接入。
- 🧩 **技能市场**：内置精选目录一键安装，也支持填 `owner/repo` + 仓库内路径从任意 GitHub 仓库安装。
- 🎯 **预设切换**：方案设计模式 / 极简输出模式 / 文档处理模式 / 全部启用 / 全部停用，一键换档。
- 🗂️ **分类管理**：方案与计划、输出与表达、文档处理、图表与可视化、浏览器自动化。
- 🛡️ **安全克制**：仅监听本机；插件配置改动前自动备份 `config.json.bak`；技能“停用”只是移入 `.disabled/`，不删除文件；安装失败自动清理半成品目录。
- ⚙️ **零代码扩展**：用 `catalog.json` / `presets.json` 覆盖或扩充目录与预设，不用改 Python。

---

## 快速开始

### 环境

- Python 3（Windows / macOS / Linux 均可）
- 可选：ZCode 或 WorkBuddy 等使用 `~/.agents/skills`、`~/.zcode/cli/config.json` 的桌面 AI（没有也能安装和管理技能）

### 启动

Windows 用户直接双击 **`启动启停台.bat`**，会自动找 Python 并打开浏览器。

或者命令行：

```bash
cd plugin-switchboard
python app.py
# macOS / Linux 若 python 指向 2.x：python3 app.py
```

默认地址 <http://127.0.0.1:8399>；端口被占用会自动 +1 尝试，最高到 8408，实际端口以终端输出为准。关闭终端窗口即停止服务。

不启动 Web 界面、纯命令行使用：

```bash
python app.py list                     # 查看插件与技能状态
python app.py catalog                  # 查看精选技能目录
python app.py on grill-me              # 启用技能
python app.py off github               # 停用插件
python app.py preset 方案设计模式        # 按预设批量切换
python app.py install owner/repo skills/xxx   # 从 GitHub 安装技能
```

---

## 界面能做什么

| 区域 | 功能 |
| --- | --- |
| 官方插件 | 列出已安装插件及启用状态，点击开关写入 ZCode 的 `plugins.enabledPlugins` |
| 共用技能 | 按分类展示 `~/.agents/skills` 中的技能及描述，点击开关在启用区与 `.disabled/` 之间移动目录 |
| 预设 | 一键切换到常用技能组合，可自定义 |
| 技能市场 | 从内置精选目录一键安装，或填 GitHub 仓库与仓库内技能路径安装 |

> **生效时机**：所有启停/安装改动对**新会话**生效，已经打开的 AI 会话不受影响；切换后开个新会话（或重启客户端）即可。

---

## 给 AI Agent 接入

服务启动后，让 AI 先读机器可读文档：

```bash
curl http://127.0.0.1:8399/api/schema
```

完整说明见 [API.md](API.md)。常用接口：

| 方法 | 路径 | 作用 |
| --- | --- | --- |
| GET | `/api/health` | 健康检查，返回 `{ok, service, version}` |
| GET | `/api/state` | 全部插件与技能状态、可用预设、相关路径 |
| GET | `/api/catalog` | 精选技能目录（含安装状态）与分类字典 |
| GET | `/api/schema` | 接口自描述文档 |
| POST | `/api/plugin/toggle` | 启停官方插件 |
| POST | `/api/skill/toggle` | 启停共用技能 |
| POST | `/api/preset` | 按预设批量启停 |
| POST | `/api/skill/install` | 从 GitHub 安装技能目录 |

```bash
# 查看全部状态
curl http://127.0.0.1:8399/api/state

# 一键安装内置目录里的 mermaid
curl -X POST http://127.0.0.1:8399/api/skill/install \
  -H "Content-Type: application/json" -d '{"catalog_name":"mermaid"}'

# 从任意 GitHub 仓库安装技能（目录必须含 SKILL.md）
curl -X POST http://127.0.0.1:8399/api/skill/install \
  -H "Content-Type: application/json" \
  -d '{"repo":"anthropics/skills","subpath":"skills/frontend-design"}'

# 切换预设
curl -X POST http://127.0.0.1:8399/api/preset \
  -H "Content-Type: application/json" -d '{"name":"方案设计模式"}'
```

所有接口返回 JSON：成功 `{"ok": true, ...}`，失败 `{"ok": false, "error": "原因"}`（HTTP 400/404/500）。

---

## 内置精选技能

| 分类 | 技能 | 用途 |
| --- | --- | --- |
| 方案与计划 | brainstorming | 需求澄清与方案设计 |
| 方案与计划 | writing-plans | 把设计写成可执行的实施计划 |
| 方案与计划 | grill-me | 方案压力测试，一次追问一个决策点 |
| 输出与表达 | i-have-adhd | 要点先行、下一步明确的简洁输出 |
| 输出与表达 | caveman | 砍掉客套、保留技术事实的极简输出 |
| 文档处理 | docx / pptx / xlsx / pdf | Word、PPT、Excel、PDF 创建与处理 |
| 图表与可视化 | drawio | 生成原生 .drawio 图表 |
| 图表与可视化 | mermaid | 用 Mermaid 代码绘制各类图表 |
| 浏览器自动化 | browser-use | 通过 CDP 控制浏览器操作、抓取与测试 |

内置目录只是默认值，可以直接在界面里填任意 GitHub 仓库安装别的技能。

---

## 自定义

在 `app.py` 同目录新建以下文件即可覆盖内置配置，无需改代码：

**`catalog.json`** —— 同 `name` 会覆盖内置条目，新 `name` 会追加：

```json
[
  {
    "name": "my-skill",
    "category": "planning",
    "repo": "owner/repo",
    "subpath": "skills/my-skill",
    "display_name": "我的技能",
    "desc": "一句话说明这个技能做什么",
    "source": "owner/repo"
  }
]
```

**`presets.json`** —— 预设名到技能启停映射：

```json
{
  "写作模式": { "brainstorming": true, "docx": true, "caveman": false },
  "极简模式": { "caveman": true, "i-have-adhd": true }
}
```

目录结构：

```
plugin-switchboard/
├── app.py               # 服务主程序（标准库实现，无第三方依赖）
├── index.html           # Web 界面
├── API.md               # AI 接入说明
├── 启动启停台.bat        # Windows 一键启动
├── catalog.json         # 可选：自定义技能目录
├── presets.json         # 可选：自定义预设
└── assets/              # 图片资源
```

---

## 安全与限制

- 服务只绑定 `127.0.0.1`，局域网无法访问。
- 插件配置写入前会生成 `config.json.bak` 滚动备份。
- 技能停用是把目录移到 `~/.agents/skills/.disabled/`，AI 扫描时跳过点开头的目录，**不会删除文件**；同名技能启用区优先。
- 从 GitHub 安装时只接受仓库内含 `SKILL.md` 的目录，限制 400 个文件 / 30 MB，失败自动回滚清理。
- 未认证的 GitHub API 限流为 60 次/小时，超限会给出明确提示。
- 本工具不收集、不上传任何本地配置或文件内容。

---

## 常见问题

**Q：切换后 AI 里没反应？**
A：改动对新会话生效，请开新会话或重启 AI 客户端。

**Q：8399 端口被占用？**
A：程序会自动尝试 8399～8408，以终端打印的地址为准；也可以 `python app.py serve 9000` 指定端口。

**Q：技能/插件放在哪？**
A：技能在 `~/.agents/skills/`（停用的在 `~/.agents/skills/.disabled/`）；官方插件配置在 `~/.zcode/cli/config.json`。

**Q：怎么彻底删除一个技能？**
A：停止状态下手动删除 `~/.agents/skills/.disabled/<技能名>` 目录；启停台本身只负责移动，不做删除。

**Q：macOS / Linux 没有 bat 文件怎么办？**
A：直接 `python3 app.py` 即可，界面与功能一致。

---

## 路线图

- [x] Web 界面 + 命令行 + HTTP API 三种操作方式
- [x] 技能分类、预设切换、技能市场
- [x] 任意 GitHub 仓库技能目录安装
- [ ] 技能更新检查与一键升级
- [ ] 预设导入 / 导出与跨机器同步
- [ ] 技能依赖与版本约束提示
- [ ] 更多桌面 AI 配置格式的适配

欢迎提 Issue 或 PR，尤其欢迎分享你常用的技能目录与预设组合。

---

## 许可证

MIT License，详见 [LICENSE](LICENSE)。

---

## 支持作者

如果这个项目帮你省了折腾技能配置的时间，欢迎点个 Star、提个建议，或者请作者喝杯咖啡。  
**真心希望收到大家的支持，继续开发更多有意思的小工具。** 🙌

<img src="assets/wechat-pay.png" alt="微信收款码" width="260">
