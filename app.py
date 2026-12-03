# -*- coding: utf-8 -*-
"""插件启停台 (Plugin Switchboard) — ZCode 官方插件与 ~/.agents/skills 共用技能的启停、分类与在线安装。

四种用法:
  1. 图形界面:  python app.py            (启动后自动打开 http://127.0.0.1:8399)
  2. HTTP API:  GET /api/state  GET /api/catalog  GET /api/schema
                POST /api/skill/toggle  POST /api/plugin/toggle  POST /api/preset  POST /api/skill/install
  3. 命令行:    python app.py list | on <名> | off <名> | preset <预设名> | install <owner/repo> <仓库内路径> [技能名]
  4. 技能市场:  界面"技能市场"一键安装目录内置精选技能，或自定义 GitHub 仓库路径安装

机制说明:
  - 官方插件启停 = 修改 ~/.zcode/cli/config.json 的 plugins.enabledPlugins (写入前自动备份 config.json.bak)
  - 共用技能启停 = 在 ~/.agents/skills/ 与 ~/.agents/skills/.disabled/ 之间移动技能目录
    (ZCode/WorkBuddy 等扫描技能时跳过以 . 开头的目录，故 .disabled 内的技能不会被加载)
  - 技能分类保存在目录内置 SKILL_CATALOG，可通过本目录 catalog.json 覆盖/扩充
  - 在线安装 = 从 GitHub API 拉取仓库内技能目录的 blob 写入 ~/.agents/skills/<技能名>/
  - 所有启停改动对"新会话"生效；仅监听 127.0.0.1。
"""
import json
import os
import re
import shutil
import sys
import threading
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

VERSION = "1.1.0"
HOME = Path.home()
CONFIG_PATH = HOME / ".zcode" / "cli" / "config.json"
INSTALLED_PATH = HOME / ".zcode" / "cli" / "plugins" / "installed_plugins.json"
SKILLS_ACTIVE = HOME / ".agents" / "skills"
SKILLS_DISABLED = SKILLS_ACTIVE / ".disabled"
HERE = Path(__file__).resolve().parent
PORT_DEFAULT = 8399

_LOCK = threading.Lock()

# ---------- 技能分类与精选目录 ----------

CATEGORIES = {
    "planning": "方案与计划",
    "output": "输出与表达",
    "documents": "文档处理",
    "diagrams": "图表与可视化",
    "browser": "浏览器自动化",
}

SKILL_CATALOG = [
    {"name": "brainstorming", "category": "planning", "repo": "obra/superpowers", "subpath": "skills/brainstorming",
     "display_name": "需求澄清与方案设计", "desc": "动手前厘清真实需求、铺开备选方案、产出设计文档并获确认。", "source": "obra/superpowers"},
    {"name": "writing-plans", "category": "planning", "repo": "obra/superpowers", "subpath": "skills/writing-plans",
     "display_name": "实施计划撰写", "desc": "把确认的设计写成可执行的分任务实施计划（保存到 docs/plans/）。", "source": "obra/superpowers"},
    {"name": "grill-me", "category": "planning", "repo": "dragonLongZ/my-cc-skills", "subpath": "skills/grill-me",
     "display_name": "方案拷问", "desc": "对方案/计划深度追问，一次一个问题、附推荐答案，逐一压力测试每个决策分支。", "source": "dragonLongZ/my-cc-skills"},
    {"name": "i-have-adhd", "category": "output", "repo": "ayghri/i-have-adhd", "subpath": "skills/i-have-adhd",
     "display_name": "ADHD 友好输出", "desc": "要点先行、下一步动作明确、可执行的简洁总结输出模式。", "source": "ayghri/i-have-adhd"},
    {"name": "caveman", "category": "output", "repo": "JuliusBrussee/caveman", "subpath": "skills/caveman",
     "display_name": "极简输出 Caveman", "desc": "砍掉客套与废话、保留全部技术事实的极简表达，大幅省 token；说 stop caveman 关闭。", "source": "JuliusBrussee/caveman"},
    {"name": "docx", "category": "documents", "repo": "anthropics/skills", "subpath": "skills/docx",
     "display_name": "Word 文档处理", "desc": "创建/编辑/批注/审阅 .docx（Anthropic 官方技能，含 OOXML 校验）。", "source": "anthropics/skills"},
    {"name": "pptx", "category": "documents", "repo": "anthropics/skills", "subpath": "skills/pptx",
     "display_name": "PPT 处理", "desc": "创建/编辑 .pptx 演示文稿（Anthropic 官方技能）。", "source": "anthropics/skills"},
    {"name": "xlsx", "category": "documents", "repo": "anthropics/skills", "subpath": "skills/xlsx",
     "display_name": "Excel 处理", "desc": "创建/编辑 .xlsx 表格与公式（Anthropic 官方技能）。", "source": "anthropics/skills"},
    {"name": "pdf", "category": "documents", "repo": "anthropics/skills", "subpath": "skills/pdf",
     "display_name": "PDF 处理", "desc": "PDF 表单填写、拆分合并、提取转换（Anthropic 官方技能）。", "source": "anthropics/skills"},
    {"name": "drawio", "category": "diagrams", "repo": "jgraph/drawio-mcp", "subpath": "plugins/claude-code/skills/drawio",
     "display_name": "draw.io 图表", "desc": "生成原生 .drawio 图表文件（draw.io 官方技能，含 mermaid 转换与形状查找）。", "source": "jgraph/drawio-mcp"},
    {"name": "mermaid", "category": "diagrams", "repo": "WH-2099/mermaid-skill", "subpath": ".claude/skills/mermaid",
     "display_name": "Mermaid 图表", "desc": "用 Mermaid 代码绘制 23 种图表（流程/时序/类图/甘特等）。", "source": "WH-2099/mermaid-skill"},
    {"name": "browser-use", "category": "browser", "repo": "browser-use/browser-use", "subpath": "skills/browser-use",
     "display_name": "浏览器自动化", "desc": "通过 CDP 直接控制浏览器完成网页操作/抓取/测试（官方技能，运行需安装 browser-use CLI）。", "source": "browser-use/browser-use"},
]

PLUGIN_DISPLAY = {
    "github": "GitHub 操作：仓库/PR/Issue/Gist/Actions/Codespace",
    "zotero": "Zotero 文献库检索、PDF 阅读、引用导出",
    "typst-workbench": "Typst 排版实时预览与 PDF 导出",
    "jupyter-notebook": "Jupyter 笔记本编辑与内核执行",
    "obsidian": "Obsidian 笔记、图表、Canvas 支持",
    "image-generation": "AI 文生图 / 图生图",
    "wecom-cli": "企业微信消息、文档、日程、邮件",
    "zcode-guide": "ZCode 配置诊断指南",
    "documents": "Word 文档面板",
    "presentations": "PPT 演示面板",
    "spreadsheets": "Excel 表格面板",
    "pdf": "PDF 工具箱与面板",
    "browser-use": "浏览器自动化",
    "plugin-creator": "创建 ZCode 插件",
    "skill-creator": "创建技能 SKILL.md",
}

DEFAULT_PRESETS = {
    "方案设计模式": {"brainstorming": True, "writing-plans": True, "grill-me": True},
    "极简输出模式": {"caveman": True, "i-have-adhd": True},
    "文档处理模式": {"docx": True, "pptx": True, "xlsx": True, "pdf": True},
    "全部启用": {c["name"]: True for c in SKILL_CATALOG},
    "全部停用": {c["name"]: False for c in SKILL_CATALOG},
}

INSTALL_MAX_FILES = 400
INSTALL_MAX_BYTES = 30 * 1024 * 1024


def catalog():
    """内置精选目录 + 可选的 catalog.json 覆盖（同 name 合并）。"""
    items = list(SKILL_CATALOG)
    custom = _load_json(HERE / "catalog.json", None)
    if isinstance(custom, list):
        by_name = {c["name"]: c for c in items}
        for c in custom:
            if not isinstance(c, dict) or not c.get("name"):
                continue
            if c["name"] in by_name:
                by_name[c["name"]].update(c)
            else:
                items.append(c)
    return items


def presets():
    custom = _load_json(HERE / "presets.json", None)
    return custom if isinstance(custom, dict) and custom else dict(DEFAULT_PRESETS)


# ---------- GitHub API 客户端 ----------

class GitHubError(RuntimeError):
    def __init__(self, message, code=None):
        super().__init__(message)
        self.code = code


def gh_get(url):
    req = urllib.request.Request(url, headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": "plugin-switchboard",
        "Content-Type": "application/json",
    })
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code == 403 and e.headers.get("X-RateLimit-Remaining") == "0":
            raise GitHubError("GitHub API 限流（未认证 60 次/小时）。请稍后再试，或在请求头中配置 GitHub token。", 403)
        raise GitHubError(f"GitHub API 错误 {e.code}: {url}", e.code)
    except urllib.error.URLError as e:
        raise GitHubError(f"无法连接 GitHub：{e.reason}")


def _valid_repo(repo):
    return bool(re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo or ""))


def _valid_subpath(p):
    if not p or p.startswith("/") or "\\" in p:
        return False
    parts = p.split("/")
    return all(part and part != "." and part != ".." for part in parts)


def install_skill(repo, subpath, name=None, overwrite=False, category=None):
    """从 GitHub 仓库拉取技能目录写入 ~/.agents/skills/<name>/。"""
    if not _valid_repo(repo):
        raise ValueError(f"仓库名不合法: {repo!r}（应为 owner/repo）")
    if not _valid_subpath(subpath or ""):
        raise ValueError(f"仓库内路径不合法: {subpath!r}")
    name = (name or subpath.rstrip("/").split("/")[-1]).strip().lower()
    if not re.fullmatch(r"[a-z0-9][a-z0-9._-]*", name):
        raise ValueError(f"技能名不合法: {name!r}（小写字母数字与 .-_ ）")

    try:
        tree = gh_get(f"https://api.github.com/repos/{repo}/git/trees/main?recursive=1")
    except GitHubError as e:
        if e.code == 404:  # 老仓库默认分支可能是 master
            tree = gh_get(f"https://api.github.com/repos/{repo}/git/trees/master?recursive=1")
        else:
            raise
    if "tree" not in tree:
        raise GitHubError("仓库不存在或无法读取")
    prefix = subpath.rstrip("/") + "/"
    blobs = [t for t in tree["tree"]
             if t.get("type") == "blob" and t["path"].startswith(prefix) and "/.git/" not in t["path"]]
    if not blobs:
        raise GitHubError(f"仓库 {repo} 中路径 {subpath} 下没有文件")
    has_skill_md = any(b["path"] == prefix + "SKILL.md" for b in blobs)
    if not has_skill_md:
        raise GitHubError(f"{repo}/{subpath} 下没有 SKILL.md，不是技能目录")
    if len(blobs) > INSTALL_MAX_FILES:
        raise GitHubError(f"文件数超过上限 {INSTALL_MAX_FILES}，拒绝安装")
    total = sum(b.get("size", 0) for b in blobs)
    if total > INSTALL_MAX_BYTES:
        raise GitHubError(f"总大小超过上限 {INSTALL_MAX_BYTES // (1024*1024)}MB，拒绝安装")

    dest_root = SKILLS_ACTIVE / name
    with _LOCK:
        if dest_root.exists() and not overwrite:
            raise FileExistsError(f"技能已存在: {dest_root}（如需覆盖请传 overwrite=true）")
        dest_root.mkdir(parents=True, exist_ok=True)
        done, written = 0, 0
        try:
            for b in blobs:
                rel = b["path"][len(prefix):]
                dest = dest_root / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                blob = gh_get(f"https://api.github.com/repos/{repo}/git/blobs/{b['sha']}")
                if blob.get("encoding") != "base64":
                    raise GitHubError(f"不支持的 blob 编码: {blob.get('encoding')}")
                data = _b64decode(blob["content"])
                dest.write_bytes(data)
                written += len(data)
                done += 1
        except Exception:
            shutil.rmtree(dest_root, ignore_errors=True)
            raise
    return {"ok": True, "name": name, "repo": repo, "subpath": subpath,
            "category": category, "files": done, "bytes": written,
            "note": "已安装并启用；对新会话生效"}


def _b64decode(s):
    import base64
    return base64.b64decode(re.sub(r"\s+", "", s))


# ---------- 数据读取 ----------

def _load_json(path: Path, default=None):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default
    except Exception as e:
        raise RuntimeError(f"读取 {path} 失败: {e}")


def _backup_then_write_json(path: Path, data):
    """先做单份滚动备份(config.json.bak)，再原子写回。"""
    if path.exists():
        shutil.copy2(path, path.with_suffix(path.suffix + ".bak"))
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    tmp.replace(path)


def _parse_frontmatter(skill_dir: Path):
    """从 SKILL.md 提取 name / description（单行）。"""
    info = {}
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.exists():
        return info
    try:
        text = skill_md.read_text(encoding="utf-8", errors="replace")[:4096]
    except OSError:
        return info
    if not text.startswith("---"):
        return info
    block = text.split("---", 2)
    if len(block) < 2:
        return info
    for line in block[1].splitlines():
        m = re.match(r"^(name|description):\s*(.*)$", line.strip())
        if m:
            info[m.group(1)] = m.group(2).strip().strip("'\"")
    return info


def list_skills():
    """扫描 ~/.agents/skills（含 .disabled 停靠区），带分类信息。enabled 以停靠区为准。"""
    seen = {}
    for base, enabled in ((SKILLS_ACTIVE, True), (SKILLS_DISABLED, False)):
        if not base.is_dir():
            continue
        for child in sorted(base.iterdir()):
            if not child.is_dir() or child.name.startswith(".") or child.name == "node_modules":
                continue
            if not (child / "SKILL.md").exists():
                continue
            if child.name in seen:  # 同名技能：启用区优先
                continue
            fm = _parse_frontmatter(child)
            cat_item = next((c for c in catalog() if c["name"] == child.name), None)
            cat = cat_item.get("category") if cat_item else None
            seen[child.name] = {
                "name": child.name,
                "enabled": enabled,
                "path": str(child),
                "display_name": (cat_item or {}).get("display_name", child.name),
                "description": (cat_item or {}).get("desc") or fm.get("description", ""),
                "source": (cat_item or {}).get("source", ""),
                "category": cat,
                "category_name": CATEGORIES.get(cat, "未分类"),
                "scope": "user(~/.agents/skills)",
            }
    order = {k: i for i, k in enumerate(list(CATEGORIES) + ["__other__"])}
    result = list(seen.values())
    result.sort(key=lambda s: (order.get(s["category"], 99), not s["enabled"], s["name"]))
    return result


def catalog_with_status():
    installed = {s["name"] for s in list_skills()}
    items = []
    for c in catalog():
        c = dict(c)
        c["installed"] = c["name"] in installed
        c["category_name"] = CATEGORIES.get(c.get("category"), "未分类")
        items.append(c)
    return {"categories": CATEGORIES, "catalog": items}


def list_plugins():
    plugins = _load_json(INSTALLED_PATH, {"plugins": []}).get("plugins", [])
    cfg = _load_json(CONFIG_PATH, {})
    enabled_map = cfg.get("plugins", {}).get("enabledPlugins", {})
    result = []
    for p in plugins:
        pid = p.get("id", "")
        name = p.get("name", pid)
        result.append({
            "id": pid,
            "name": name,
            "marketplace": p.get("marketplace", ""),
            "version": p.get("version", ""),
            "enabled": bool(enabled_map.get(pid, False)),
            "description": PLUGIN_DISPLAY.get(name, ""),
            "install_path": p.get("installPath", ""),
        })
    result.sort(key=lambda x: (not x["enabled"], x["name"]))
    return result


# ---------- 变更操作 ----------

def toggle_plugin(pid: str, enabled: bool):
    if not re.fullmatch(r"[A-Za-z0-9@._-]+", pid or ""):
        raise ValueError(f"非法插件 id: {pid!r}")
    with _LOCK:
        cfg = _load_json(CONFIG_PATH, {})
        cfg.setdefault("plugins", {}).setdefault("enabledPlugins", {})[pid] = bool(enabled)
        _backup_then_write_json(CONFIG_PATH, cfg)
    return {"ok": True, "id": pid, "enabled": bool(enabled), "note": "对新会话生效；config.json.bak 已备份原配置"}


def toggle_skill(name: str, enabled: bool):
    if not re.fullmatch(r"[a-z0-9][a-z0-9._-]*", name or ""):
        raise ValueError(f"非法技能名: {name!r}")
    with _LOCK:
        src_active = SKILLS_ACTIVE / name
        src_parked = SKILLS_DISABLED / name
        if enabled:
            if src_active.exists():
                return {"ok": True, "name": name, "enabled": True, "note": "已处于启用状态"}
            if not src_parked.exists():
                raise FileNotFoundError(f"找不到技能目录: {src_active} 或 {src_parked}")
            SKILLS_ACTIVE.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src_parked), str(src_active))
        else:
            if src_parked.exists():
                return {"ok": True, "name": name, "enabled": False, "note": "已处于停用状态"}
            if not src_active.exists():
                raise FileNotFoundError(f"找不到技能目录: {src_active} 或 {src_parked}")
            SKILLS_DISABLED.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src_active), str(src_parked))
    return {"ok": True, "name": name, "enabled": bool(enabled), "note": "对新会话生效"}


def apply_preset(preset_name: str):
    mapping = presets().get(preset_name)
    if mapping is None:
        raise KeyError(f"未知预设: {preset_name}，可用: {', '.join(presets())}")
    actions = []
    for skill_name, enabled in mapping.items():
        r = toggle_skill(skill_name, bool(enabled))
        actions.append(r)
    return {"ok": True, "preset": preset_name, "actions": actions, "note": "对新会话生效"}


# ---------- HTTP 服务 ----------

def _schema():
    return {
        "service": "plugin-switchboard",
        "version": VERSION,
        "base_url": f"http://127.0.0.1:{_current_port}",
        "for_ai_agents": "WorkBuddy 等其他 AI 可直接调用以下 HTTP 接口（仅本机 127.0.0.1 可访问），或用命令行: python app.py list|on|off|preset|install",
        "endpoints": {
            "GET /api/health": {"returns": {"ok": "bool", "service": "str", "version": "str"}, "example": "curl http://127.0.0.1:8399/api/health"},
            "GET /api/state": {"returns": {"plugins": "已安装官方插件及 enabled", "skills": "共用技能及 enabled + category 分类", "presets": "可用预设"}, "example": "curl http://127.0.0.1:8399/api/state"},
            "GET /api/catalog": {"returns": {"categories": "分类字典", "catalog": "精选技能目录（含 installed 状态）"}, "example": "curl http://127.0.0.1:8399/api/catalog"},
            "GET /api/schema": {"returns": "本文档", "example": "curl http://127.0.0.1:8399/api/schema"},
            "POST /api/plugin/toggle": {"body": {"id": "github@zcode-plugins-official", "enabled": False}, "effect": "写 config.json 的 plugins.enabledPlugins"},
            "POST /api/skill/toggle": {"body": {"name": "grill-me", "enabled": False}, "effect": "在 ~/.agents/skills 与 .disabled 之间移动目录"},
            "POST /api/preset": {"body": {"name": "方案设计模式"}, "effect": "按预设批量启停技能"},
            "POST /api/skill/install": {"body": {"repo": "owner/repo", "subpath": "仓库内技能目录", "name": "可选技能名(默认取路径末段)", "overwrite": False}, "effect": "从 GitHub 拉取技能目录安装到 ~/.agents/skills 并启用", "note": "也可用目录内置 catalog 的 name 直接安装: body {\"catalog_name\": \"mermaid\"}"},
        },
        "notes": "所有改动对新会话生效；config.json 修改前自动备份；技能同名时启用区优先于停靠区；安装失败会自动清理半成品目录。",
    }


class Handler(BaseHTTPRequestHandler):
    server_version = "PluginSwitchboard/" + VERSION

    def _send(self, code, payload, content_type="application/json; charset=utf-8"):
        body = payload if isinstance(payload, bytes) else json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json_body(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0 or length > 262144:
            raise ValueError("请求体为空或过大")
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def do_GET(self):
        route = self.path.split("?", 1)[0]
        try:
            if route == "/" or route == "/index.html":
                idx = HERE / "index.html"
                if idx.exists():
                    self._send(200, idx.read_bytes(), "text/html; charset=utf-8")
                else:
                    self._send(200, {"hint": "index.html 缺失；请访问 /api/state 或 /api/schema"})
            elif route == "/api/health":
                self._send(200, {"ok": True, "service": "plugin-switchboard", "version": VERSION})
            elif route == "/api/state":
                self._send(200, {
                    "plugins": list_plugins(),
                    "skills": list_skills(),
                    "categories": CATEGORIES,
                    "presets": list(presets().keys()),
                    "paths": {"config": str(CONFIG_PATH), "skills_active": str(SKILLS_ACTIVE), "skills_disabled": str(SKILLS_DISABLED)},
                    "note": "改动对新会话生效",
                })
            elif route == "/api/catalog":
                self._send(200, catalog_with_status())
            elif route == "/api/schema":
                self._send(200, _schema())
            else:
                self._send(404, {"ok": False, "error": "not found"})
        except Exception as e:
            self._send(500, {"ok": False, "error": str(e)})

    def do_POST(self):
        route = self.path.split("?", 1)[0]
        try:
            if route == "/api/plugin/toggle":
                data = self._json_body()
                self._send(200, toggle_plugin(str(data.get("id", "")), bool(data.get("enabled"))))
            elif route == "/api/skill/toggle":
                data = self._json_body()
                self._send(200, toggle_skill(str(data.get("name", "")), bool(data.get("enabled"))))
            elif route == "/api/preset":
                data = self._json_body()
                self._send(200, apply_preset(str(data.get("name", ""))))
            elif route == "/api/skill/install":
                data = self._json_body()
                if data.get("catalog_name"):
                    entry = next((c for c in catalog() if c["name"] == str(data["catalog_name"])), None)
                    if not entry:
                        raise KeyError(f"目录中没有该技能: {data['catalog_name']}")
                    r = install_skill(entry["repo"], entry["subpath"], entry["name"],
                                      bool(data.get("overwrite")), entry.get("category"))
                else:
                    r = install_skill(str(data.get("repo", "")), str(data.get("subpath", "")),
                                      data.get("name") or None, bool(data.get("overwrite")),
                                      data.get("category"))
                self._send(200, r)
            else:
                self._send(404, {"ok": False, "error": "not found"})
        except (ValueError, KeyError, FileNotFoundError, RuntimeError, GitHubError, FileExistsError) as e:
            self._send(400, {"ok": False, "error": str(e)})
        except Exception as e:
            self._send(500, {"ok": False, "error": str(e)})

    def log_message(self, fmt, *args):
        sys.stderr.write("[%s] %s\n" % (self.log_date_time_string(), fmt % args))


_current_port = PORT_DEFAULT


def serve(port: int, open_browser: bool = True):
    global _current_port
    server = None
    for p in range(port, port + 10):
        try:
            server = ThreadingHTTPServer(("127.0.0.1", p), Handler)
            _current_port = p
            break
        except OSError:
            continue
    if server is None:
        print(f"[!] Port {port}~{port+9} all busy. Start failed.")
        sys.exit(1)
    url = f"http://127.0.0.1:{_current_port}/"
    print(f"Plugin Switchboard v{VERSION}: {url}  (Ctrl+C to stop)")
    print(f"API for other AI agents (WorkBuddy etc.): {url}api/schema")
    if open_browser and os.environ.get("ZS_NO_BROWSER") != "1":
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


# ---------- 命令行 ----------

def _find_id_or_name(token: str):
    """on/off 的对象既可以是官方插件 id（含 @），也可以是技能名。"""
    if "@" in token:
        return "plugin", token
    for s in list_skills():
        if s["name"] == token:
            return "skill", token
    for p in list_plugins():
        if p["name"] == token or p["id"] == token:
            return "plugin", p["id"]
    raise KeyError(f"未找到插件或技能: {token}")


def cli(argv):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    if not argv or argv[0] in ("serve", "ui"):
        port = int(argv[1]) if len(argv) > 1 else PORT_DEFAULT
        serve(port)
    elif argv[0] == "list":
        state = {"plugins": list_plugins(), "skills": list_skills(), "categories": CATEGORIES}
        print(json.dumps(state, ensure_ascii=False, indent=2))
    elif argv[0] == "catalog":
        print(json.dumps(catalog_with_status(), ensure_ascii=False, indent=2))
    elif argv[0] in ("on", "off"):
        if len(argv) < 2:
            print("用法: python app.py on|off <插件id或技能名>"); sys.exit(2)
        kind, target = _find_id_or_name(argv[1])
        result = toggle_plugin(target, argv[0] == "on") if kind == "plugin" else toggle_skill(target, argv[0] == "on")
        print(json.dumps(result, ensure_ascii=False, indent=2))
    elif argv[0] == "preset":
        if len(argv) < 2:
            print("可用预设: " + ", ".join(presets().keys())); sys.exit(2)
        print(json.dumps(apply_preset(argv[1]), ensure_ascii=False, indent=2))
    elif argv[0] == "install":
        if len(argv) < 3:
            print("用法: python app.py install <owner/repo> <仓库内技能路径> [技能名]"); sys.exit(2)
        print(json.dumps(install_skill(argv[1], argv[2], argv[3] if len(argv) > 3 else None), ensure_ascii=False, indent=2))
    elif argv[0] in ("-h", "--help", "help"):
        print(__doc__)
    else:
        print(f"未知命令: {argv[0]}\n用法: python app.py [serve|list|catalog|on|off|preset|install|help]"); sys.exit(2)


if __name__ == "__main__":
    cli(sys.argv[1:])
