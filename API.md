# 插件启停台 — AI 接入说明（供 WorkBuddy 等其他 AI 使用）

本地 HTTP 服务，**仅监听 127.0.0.1**，默认端口 **8399**（被占用时自动 +1，最高到 8408；实际端口以启动输出为准）。

启动方式（任选其一）：

- 双击 `启动启停台.bat`
- `python app.py`（在"插件启停台"目录内）
- 纯命令行（不启动 Web 服务）：`python app.py list | catalog | on <名> | off <名> | preset <预设名> | install <owner/repo> <仓库内路径> [技能名]`

机器可读接口自描述（AI 优先读这个）：

```
GET http://127.0.0.1:8399/api/schema
```

## 接口一览

```rich-table
---
version: 2
columns:
  - id: c1
    name: 方法
  - id: c2
    name: 路径
  - id: c3
    name: Body (JSON)
  - id: c4
    name: 作用
rows:
  - id: r1
    cells:
      c1: GET
      c2: "`/api/health`"
      c3: —
      c4: 健康检查 `{ok, service, version}`
  - id: r2
    cells:
      c1: GET
      c2: "`/api/state`"
      c3: —
      c4: 全部插件与技能的当前状态（技能带 `category` 分类）、可用预设、相关路径
  - id: r3
    cells:
      c1: GET
      c2: "`/api/catalog`"
      c3: —
      c4: 精选技能目录（含 `installed` 安装状态）+ 分类字典
  - id: r4
    cells:
      c1: GET
      c2: "`/api/schema`"
      c3: —
      c4: 本接口的自描述文档
  - id: r5
    cells:
      c1: POST
      c2: "`/api/skill/toggle`"
      c3: "`{\"name\":\"grill-me\",\"enabled\":false}`"
      c4: 启停 `~/.agents/skills` 下的共用技能
  - id: r6
    cells:
      c1: POST
      c2: "`/api/plugin/toggle`"
      c3: "`{\"id\":\"github@zcode-plugins-official\",\"enabled\":false}`"
      c4: 启停官方插件（写 config.json）
  - id: r7
    cells:
      c1: POST
      c2: "`/api/preset`"
      c3: "`{\"name\":\"方案设计模式\"}`"
      c4: 按预设批量启停技能
  - id: r8
    cells:
      c1: POST
      c2: "`/api/skill/install`"
      c3: "`{\"catalog_name\":\"mermaid\"}` 或 `{\"repo\":\"owner/repo\",\"subpath\":\"skills/xxx\",\"name\":\"可选\",\"overwrite\":false}`"
      c4: 从 GitHub 安装技能目录到 `~/.agents/skills/` 并启用
---
```


## curl 示例（AI 可直接执行）

```bash
# 查看全部状态
curl http://127.0.0.1:8399/api/state

# 查看可安装的精选技能
curl http://127.0.0.1:8399/api/catalog

# 从精选目录一键安装（如 mermaid）
curl -X POST http://127.0.0.1:8399/api/skill/install -H "Content-Type: application/json" -d "{\"catalog_name\":\"mermaid\"}"

# 从任意 GitHub 仓库安装技能目录
curl -X POST http://127.0.0.1:8399/api/skill/install -H "Content-Type: application/json" -d "{\"repo\":\"anthropics/skills\",\"subpath\":\"skills/frontend-design\"}"

# 启用 grill-me 技能
curl -X POST http://127.0.0.1:8399/api/skill/toggle -H "Content-Type: application/json" -d "{\"name\":\"grill-me\",\"enabled\":true}"

# 停用官方 GitHub 插件
curl -X POST http://127.0.0.1:8399/api/plugin/toggle -H "Content-Type: application/json" -d "{\"id\":\"github@zcode-plugins-official\",\"enabled\":false}"

# 一键切到"方案设计模式"
curl -X POST http://127.0.0.1:8399/api/preset -H "Content-Type: application/json" -d "{\"name\":\"方案设计模式\"}"
```

Windows cmd 中若引号转义不便，可直接用命令行模式：

```bash
cd /d "D:\path\to\plugin-switchboard"
python app.py list
python app.py catalog
python app.py on grill-me
python app.py off github
python app.py preset 方案设计模式
python app.py install anthropics/skills skills/frontend-design
```

## 返回格式

所有接口返回 JSON。成功：`{"ok": true, ...}`；失败：`{"ok": false, "error": "原因"}`（HTTP 400/404/500）。

## 注意事项

1. **改动对新会话生效**：ZCode / WorkBuddy 在会话启动时扫描插件与技能，已打开的会话不受影响。AI 帮用户切换/安装后，应提示用户开新会话（或重启 AI 客户端）。
2. 修改 `config.json` 前自动备份为 `config.json.bak`（同目录，仅保留最近一份）。
3. 技能"停用"= 目录被移入 `~/.agents/skills/.disabled/`（AI 扫描时跳过 `.` 开头目录），不会删除任何文件。
4. 安装来源须为 GitHub 仓库内的技能目录（必须含 `SKILL.md`）；上限 400 个文件 / 30MB；失败自动清理半成品目录。未认证 GitHub API 限流 60 次/小时，超限会返回明确提示。
5. 预设与精选目录可通过编辑本目录 `presets.json` / `catalog.json`（JSON）自定义，无需改代码。
