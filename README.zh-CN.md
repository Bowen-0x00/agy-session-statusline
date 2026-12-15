# agy-session-statusline

[English](README.md) | **简体中文**

一个轻量、零依赖的 **Antigravity CLI (`agy`)** 自定义 `statusLine` 插件：通过 `"stack_with_default": true` 保留默认状态栏，并在其下方叠加显示当前会话的 **Session ID**（`conversation_id`）、**当前账号**（`email`）、**启动工作目录**（`cwd`）与完整的 **`transcript.jsonl`** 路径。

专为**多窗口区分与跨 Agent 上下文交接**设计：一眼看清每个 `agy` 窗口所在的目录和登录账号，并可随时复制当前会话的轨迹文件路径，直接丢给另一个 `agy` 会话、Claude Code、Codex 或 Cursor 继续接力。

```text
READY │ Gemini 4 Neon (High) │ 12% ctx │ ...          <-- 保留原生默认状态栏
ID: 9cdb7034-5435-4f9d-9dc5-95f0a42eacae | Account: developer@example.com
CWD: /path/to/your/workspace
Transcript: ~/.gemini/antigravity-cli/brain/9cdb7034-5435-4f9d-9dc5-95f0a42eacae/.system_generated/logs/transcript.jsonl
```

---

## 特性

- **无侵入叠加（`stack_with_default: true`）**：保留 `agy` 自带的模型、上下文和任务状态栏，在其下方额外显示两行会话定位信息。
- **零外部依赖**：纯 Python 3.8+ 标准库实现（`json`、`os`、`re`、`sys`），无需 `jq`、Node.js 或任何第三方包。
- **多窗口信息一目了然**：同时显示启动时的当前工作目录（`cwd`，依次回退 `workspace.current_dir` / `workspace.project_dir`）与当前登录账号（`email`，支持 `agy-as` 的 `AGY_AS_EMAIL` / `AGY_AS_ACCOUNT` 回退），新会话发出第一条消息前即可立即显示。
- **自动修正 CLI 轨迹路径**：兼容并自动修正 `agy` 上游状态栏 payload 中将 `.gemini/antigravity-cli/brain/...` 误报为 `.gemini/antigravity/brain/...` 的路径问题（若原路径真实存在则原样保留）。
- **跨平台开箱即用**：完整支持 **Windows**（显式绑定 Python 解释器路径以适配 `cmd /c`）、**Linux**、**macOS** 与 **WSL**。
- **稳定防禁用**：安全处理 UTF-8 / 中文会话标题；新会话发出第一条消息前优雅显示 `ID: (new session)`；永远返回退出码 `0`，避免被 `agy` 自动禁用状态栏。
- **安全安装与自检**：安装/卸载前自动备份 `settings.json`，内置 `doctor` 自动校验输出与退出码，支持一键清理卸载。

---

## 安装方式

### 方式一：作为 Antigravity 官方格式插件安装（推荐）

```bash
agy plugin install https://github.com/Bowen-0x00/agy-session-statusline
```

安装完成后，在任意 `agy` 会话中输入斜杠命令即可自动完成配置与自检：

```text
/session-statusline-setup
```

如果当前 TUI 状态栏没有立刻刷新，重启 `agy` 或在会话内运行 `/statusline enable` 即可生效。

### 方式二：一行命令直接安装（无需插件管理器）

**macOS / Linux / WSL：**

```bash
curl -fsSL https://raw.githubusercontent.com/Bowen-0x00/agy-session-statusline/main/scripts/install.py | python3 - install
```

**Windows (PowerShell)：**

```powershell
irm https://raw.githubusercontent.com/Bowen-0x00/agy-session-statusline/main/scripts/install.py | python - install
```

### 方式三：手动克隆安装

```bash
git clone https://github.com/Bowen-0x00/agy-session-statusline.git
cd agy-session-statusline
python3 scripts/install.py install
```

---

## 跨 Agent 共享会话上下文用法

`agy` 会为每个会话实时写入两份 JSONL 对话轨迹：

- **`transcript.jsonl`（精简版）**：对超长工具输出做了截断标记（`truncated_fields`），**优先让其他 Agent 读取此文件**以节省 Token。
- **`transcript_full.jsonl`（完整版）**：包含未截断的完整工具输出；仅当 `transcript.jsonl` 某行存在截断且需要查看细节时按行读取。

直接复制状态栏显示的 `Transcript:` 路径发给另一个 Agent（如 Claude Code、Codex、Cursor 或另一个 `agy` 窗口）：

> 先读取 `<transcript.jsonl 路径>` 了解当前会话上下文；若某行包含 `"truncated_fields"` 且需要完整内容，再去读取同目录下的 `transcript_full.jsonl` 对应行。

---

## 自定义与命令行参数

### 安装器子命令

```bash
# 默认安装：保留默认状态栏并在下方叠加显示
python3 scripts/install.py install

# 替换默认状态栏（不叠加）
python3 scripts/install.py install --replace

# 诊断配置与多组 stdin 样例输出
python3 scripts/install.py doctor

# 卸载配置（自动备份 settings.json）并删除 statusline.py
python3 scripts/install.py uninstall
```

### 环境变量开关

| 环境变量 | 作用 |
| :--- | :--- |
| `NO_COLOR=1` 或 `AGY_STATUSLINE_NO_COLOR=1` | 禁用 `ID:` / `Transcript:` 标签的 ANSI 淡色样式 |
| `AGY_STATUSLINE_SINGLE_LINE=1` | 合并为单行输出（`ID: ... \| Transcript: ...`） |
| `AGY_STATUSLINE_SHOW_FULL=1` | 额外输出一行 `Full:` 指向 `transcript_full.jsonl` |

---

## 运行单元测试

```bash
python3 -m unittest discover -s tests -v
```

---

## 开源协议

[MIT](LICENSE)
