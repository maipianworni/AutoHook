# Hook 模板库

按事件类型和用途分类的 Hook 配置模板（使用嵌套格式）。

## 目录

- [Event 类型总览](#event-类型总览)
- [嵌套格式说明](#嵌套格式说明)
- [PostToolUse Hook 模板](#posttooluse-hook-模板)
- [PreToolUse Hook 模板](#pretooluse-hook-模板)
- [UserPromptSubmit Hook 模板](#userpromptsubmit-hook-模板)
- [SessionStart Hook 模板](#sessionstart-hook-模板)
- [AgentStart Hook 模板](#agentstart-hook-模板)
- [AgentComplete Hook 模板](#agentcomplete-hook-模板)

---

## Event 类型总览

| Event | 触发时机 | 用途 | 优先级 |
|-------|---------|------|--------|
| **PostToolUse** | 工具执行后 | 格式化、验证、自动修正 | 高（首选） |
| **PreToolUse** | 工具执行前 | 阻止危险操作、提前校验 | 中（慎用） |
| **UserPromptSubmit** | 用户提交提示词时 | 激活辅助、上下文注入 | 低 |
| **SessionStart** | 会话开始时 | 环境检查、上下文加载 | 中 |
| **AgentStart** | Agent 启动时 | Agent 初始化、状态记录 | 低 |
| **AgentComplete** | Agent 完成时 | 结果处理、状态清理 | 低 |

### Event 选择建议

```
PostToolUse（推荐）
├─ 自动格式化：代码风格、include 排序
├─ 自动验证：语法检查、lint
└─ 自动修正：简单问题自动修复

PreToolUse（谨慎）
├─ 危险操作拦截：删除关键文件
├─ 提前校验：防止无效操作
└─ 警告提示：可能的问题

UserPromptSubmit（辅助）
├─ Skill 激活辅助：触发不稳定的 skill
└─ 上下文提示：加载相关文档

SessionStart（环境）
├─ 环境检查：工具可用性
└─ 上下文加载：项目规范

AgentStart/AgentComplete（Agent）
├─ Agent 状态管理
└─ Agent 结果处理
```

---

## 嵌套格式说明

### 正确的 Hook 配置格式

```json
{
  "hooks": {
    "PostToolUse": [
      {
        "matcher": "Write|Edit",
        "hooks": [
          {
            "type": "command",
            "command": "python ./.claude/skills/my-skill/script.py"
          }
        ]
      }
    ]
  }
}
```

### 关键规则

1. **事件名作为顶层键** - `PostToolUse`、`PreToolUse` 等
2. **matcher 字段** - 匹配工具名称的正则表达式（如 `Write|Edit`）
3. **hooks 数组** - 每个 matcher 下可以有多个 hook
4. **无 glob 字段** - 文件匹配在 matcher 或脚本内处理
5. **无 purpose 字段** - 用途在注释或文档中说明
6. **无 {{filepath}} 占位符** - 文件路径由系统自动注入到 stdin

---

## PostToolUse Hook 模板

### 模板 1: 代码格式化（command 类型）

适用于自动格式化修改后的代码文件。

**方式 A: Hook 脚本读取 stdin（推荐）**

```json
{
  "hooks": {
    "PostToolUse": [
      {
        "matcher": "Write|Edit",
        "hooks": [
          {
            "type": "command",
            "command": "bash ./.claude/hooks/my-skill-hooks/scripts/format_cpp.sh"
          }
        ]
      }
    ]
  }
}
```

对应的脚本模板：

```bash
#!/bin/bash
# Hook: 自动格式化 C++ 源文件
# Associated Skill: <skill-name>
# Event: PostToolUse
# Matcher: Write|Edit

set -euo pipefail

INPUT=$(cat)
FILEPATH=$(echo "$INPUT" | jq -r '.tool_params.file_path // ""')

if [[ -z "$FILEPATH" ]]; then
    echo "No file path found" >&2
    exit 0
fi

# 检查文件扩展名
if [[ ! "$FILEPATH" =~ \.cpp$ ]]; then
    exit 0
fi

# 执行格式化
if command -v clang-format &> /dev/null; then
    clang-format -i "$FILEPATH"
    echo "Formatted: $FILEPATH" >&2
fi

exit 0
```

**方式 B: 调用独立脚本（需传递参数）**

```json
{
  "hooks": {
    "PostToolUse": [
      {
        "matcher": "Write|Edit",
        "hooks": [
          {
            "type": "command",
            "command": "python ./.claude/skills/my-skill/scripts/process.py ."
          }
        ]
      }
    ]
  }
}
```

> **注意**: 如果独立脚本不接受 stdin JSON 输入，需要传递合适的参数（如目录路径）。

### 模板 2: 语法验证（command 类型）

适用于验证修改后的文件语法。

```json
{
  "hooks": {
    "PostToolUse": [
      {
        "matcher": "Write|Edit",
        "hooks": [
          {
            "type": "command",
            "command": "python -m py_compile"
          }
        ]
      }
    ]
  }
}
```

对应的脚本模板：

```bash
#!/bin/bash
# Hook: 验证 Python 文件语法
# Associated Skill: <skill-name>
# Event: PostToolUse
# Matcher: Write|Edit

set -euo pipefail

INPUT=$(cat)
FILEPATH=$(echo "$INPUT" | jq -r '.tool_params.file_path // ""')

if [[ -z "$FILEPATH" || ! "$FILEPATH" =~ \.py$ ]]; then
    exit 0
fi

# 验证语法
if python -m py_compile "$FILEPATH" 2>&1; then
    echo "Syntax OK: $FILEPATH" >&2
    exit 0
else
    echo "Syntax error in: $FILEPATH" >&2
    exit 1  # 非阻塞错误
fi
```

### 模板 3: 编码规范检查（prompt 类型）

适用于需要 Claude 判断的规范检查。

```json
{
  "hooks": {
    "PostToolUse": [
      {
        "matcher": "Write|Edit",
        "hooks": [
          {
            "type": "prompt",
            "prompt": "检查刚刚写入的头文件是否符合以下规范：\n- 使用 #ifndef guards 而非 #pragma once\n- 头文件保护符命名格式：PROJECT_PATH_FILE_H_\n- 所有 C++ 代码在 extern \"C\" 块内\n\n如不符合，报告具体问题。"
          }
        ]
      }
    ]
  }
}
```

---

## PreToolUse Hook 模板

### 模板 4: 危险操作拦截（command 类型）

适用于阻止可能危险的文件操作。

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Write|Edit",
        "hooks": [
          {
            "type": "command",
            "command": "bash ./.claude/scripts/check_key_file.sh"
          }
        ]
      }
    ]
  }
}
```

对应的脚本模板：

```bash
#!/bin/bash
# Hook: 拦截私钥文件修改
# Associated Skill: <skill-name>
# Event: PreToolUse
# Matcher: Write|Edit

set -euo pipefail

INPUT=$(cat)
FILEPATH=$(echo "$INPUT" | jq -r '.tool_params.file_path // ""')

# 检查是否是私钥文件
if [[ "$FILEPATH" =~ \.(key|pem|p12)$ ]]; then
    echo "WARNING: Attempting to modify a private key file: $FILEPATH" >&2
    echo "This operation should be carefully reviewed." >&2
    # 不阻塞，但发出警告
    exit 0
fi

exit 0
```

### 模板 5: 文件路径规范检查（command 类型）

适用于检查文件路径是否符合项目规范。

```bash
#!/bin/bash
# Hook: 检查文件路径命名规范
# Associated Skill: <skill-name>
# Event: PreToolUse
# Matcher: Write|Edit

set -euo pipefail

INPUT=$(cat)
FILEPATH=$(echo "$INPUT" | jq -r '.tool_params.file_path // ""')

# 检查文件名：小写字母、数字、下划线，不能有连字符
FILENAME=$(basename "$FILEPATH")

if [[ "$FILENAME" =~ [A-Z] ]]; then
    echo "Warning: Filename contains uppercase letters: $FILENAME" >&2
    echo "Consider using lowercase with underscores." >&2
    exit 1  # 非阻塞警告
fi

if [[ "$FILENAME" =~ - ]]; then
    echo "Warning: Filename contains hyphens: $FILENAME" >&2
    echo "Consider using underscores instead." >&2
    exit 1
fi

exit 0
```

---

## UserPromptSubmit Hook 模板

### 模板 6: Skill 激活辅助（prompt 类型）

适用于帮助触发不稳定的 skill。

```json
{
  "hooks": {
    "UserPromptSubmit": [
      {
        "matcher": ".*",
        "hooks": [
          {
            "type": "prompt",
            "prompt": "用户可能希望使用 <skill-name> skill。\n检查用户的输入是否包含以下意图：\n- <触发词列表>\n\n如果匹配，优先考虑使用该 skill。"
          }
        ]
      }
    ]
  }
}
```

### 模板 7: 上下文注入（prompt 类型）

适用于在会话开始时注入上下文。

```json
{
  "hooks": {
    "UserPromptSubmit": [
      {
        "matcher": ".*",
        "hooks": [
          {
            "type": "prompt",
            "prompt": "检查用户是否在讨论 <topic>。\n如果是，加载并参考以下上下文：\n- <reference-file>\n- <reference-file>"
          }
        ]
      }
    ]
  }
}
```

---

## SessionStart Hook 模板

### 模板 8: 环境检查（command 类型）

适用于会话开始时检查环境配置。

```json
{
  "hooks": {
    "SessionStart": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "bash ./.claude/scripts/env_check.sh"
          }
        ]
      }
    ]
  }
}
```

对应的脚本模板：

```bash
#!/bin/bash
# Hook: 开发环境检查
# Associated Skill: <skill-name>
# Event: SessionStart

set -euo pipefail

echo "=== Development Environment Check ===" >&2

# 检查必需工具
TOOLS=("git" "gcc" "make")
for tool in "${TOOLS[@]}"; do
    if command -v "$tool" &> /dev/null; then
        echo "✓ $tool: $(which $tool)" >&2
    else
        echo "✗ $tool: not found" >&2
    fi
done

# 检查项目配置
if [[ -f "Makefile" ]]; then
    echo "✓ Makefile found" >&2
else
    echo "✗ Makefile not found" >&2
fi

exit 0
```

### 模板 9: 上下文加载（prompt 类型）

适用于会话开始时加载项目上下文。

```json
{
  "hooks": {
    "SessionStart": [
      {
        "hooks": [
          {
            "type": "prompt",
            "prompt": "这是 <project-name> 项目。\n项目使用 <language> 和 <framework>。\n\n重要规范：\n- <spec-1>\n- <spec-2>\n\n请在响应用户时参考这些规范。"
          }
        ]
      }
    ]
  }
}
```

---

## AgentStart Hook 模板

### 模板 10: Agent 初始化（command 类型）

适用于 Agent 启动时进行初始化操作。

```json
{
  "hooks": {
    "AgentStart": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "bash ./.claude/scripts/agent_init.sh"
          }
        ]
      }
    ]
  }
}
```

对应的脚本模板：

```bash
#!/bin/bash
# Hook: Agent 初始化
# Associated Skill: <skill-name>
# Event: AgentStart

set -euo pipefail

INPUT=$(cat)
AGENT_NAME=$(echo "$INPUT" | jq -r '.agent_name // ""')
AGENT_ID=$(echo "$INPUT" | jq -r '.agent_id // ""')

# 创建 Agent 工作目录
WORK_DIR=".claude/agents/$AGENT_ID"
mkdir -p "$WORK_DIR"

# 记录 Agent 启动状态
echo "{\"status\": \"started\", \"agent\": \"$AGENT_NAME\", \"id\": \"$AGENT_ID\"}" > "$WORK_DIR/status.json"

echo "Agent started: $AGENT_NAME ($AGENT_ID)" >&2
exit 0
```

### 模板 11: Agent 上下文注入（prompt 类型）

适用于 Agent 启动时注入特定上下文。

```json
{
  "hooks": {
    "AgentStart": [
      {
        "hooks": [
          {
            "type": "prompt",
            "prompt": "Agent 已启动。请遵循以下原则：\n1. 每步操作前先确认用户意图\n2. 重要操作需要用户确认\n3. 完成后总结修改内容"
          }
        ]
      }
    ]
  }
}
```

---

## AgentComplete Hook 模板

### 模板 12: Agent 结果处理（command 类型）

适用于 Agent 完成时处理结果和清理资源。

```json
{
  "hooks": {
    "AgentComplete": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "bash ./.claude/scripts/agent_cleanup.sh"
          }
        ]
      }
    ]
  }
}
```

对应的脚本模板：

```bash
#!/bin/bash
# Hook: Agent 结果处理与清理
# Associated Skill: <skill-name>
# Event: AgentComplete

set -euo pipefail

INPUT=$(cat)
AGENT_NAME=$(echo "$INPUT" | jq -r '.agent_name // ""')
AGENT_ID=$(echo "$INPUT" | jq -r '.agent_id // ""')
SUCCESS=$(echo "$INPUT" | jq -r '.success // "true"')

# 更新 Agent 状态
WORK_DIR=".claude/agents/$AGENT_ID"
if [[ -f "$WORK_DIR/status.json" ]]; then
    echo "{\"status\": \"completed\", \"success\": $SUCCESS}" > "$WORK_DIR/status.json"
fi

# 记录结果摘要
echo "Agent completed: $AGENT_NAME ($AGENT_ID) - Success: $SUCCESS" >&2
exit 0
```

### 模板 13: Agent 结果通知（prompt 类型）

适用于 Agent 完成时通知用户结果。

```json
{
  "hooks": {
    "AgentComplete": [
      {
        "hooks": [
          {
            "type": "prompt",
            "prompt": "Agent 已完成任务。请向用户总结：\n1. 完成的主要工作\n2. 修改的文件列表\n3. 需要用户关注的事项\n4. 后续建议"
          }
        ]
      }
    ]
  }
}
```

---

## Hook 脚本设计模式

### 模式 1: 读取 Stdin JSON（推荐）

Hook 脚本从 stdin 读取 JSON 输入，获取文件路径和工具信息：

```bash
#!/bin/bash
set -euo pipefail

INPUT=$(cat)
FILEPATH=$(echo "$INPUT" | jq -r '.tool_params.file_path // ""')
TOOL_NAME=$(echo "$INPUT" | jq -r '.tool_name // ""')

# 处理特定文件
if [[ -n "$FILEPATH" ]]; then
    # 对单个文件进行操作
    process_file "$FILEPATH"
fi
```

**优点**: 精确处理被修改的文件，性能更好

### 模式 2: 传递目录参数

当独立脚本需要目录参数时：

```bash
# Hook 配置
"command": "python ./.claude/skills/my-skill/script.py ."
```

**注意**:
- 脚本会扫描整个目录
- 可能处理不必要的文件
- 适用于批量处理或设计为目录操作的脚本

### 模式 3: 文件类型过滤

在 Hook 脚本内部过滤文件类型：

```bash
# 根据 matcher 限制触发工具
{"matcher": "Write|Edit"}  # 匹配所有 Write/Edit 操作

# 在脚本内过滤文件类型
if [[ "$FILEPATH" =~ \.(cpp|h|hpp)$ ]]; then
    process_file "$FILEPATH"
fi
```

---

## 跨平台兼容性指南

### 优先使用 Python 脚本

**Python 是跨平台 Hook 脚本的首选**，原因：

| 特性 | Bash | Python |
|------|------|--------|
| Windows 兼容 | 需要 MINGW64/WSL | 原生支持 |
| stdin 读取 | `cat` 可能卡住 | `json.load()` 稳定 |
| 路径处理 | `\` vs `/` 问题 | `pathlib` 自动处理 |
| JSON 解析 | 依赖 jq | 内置 `json` 模块 |
| 错误处理 | 复杂 | 清晰的 try/except |

### Python Hook 脚本模板（推荐）

支持三种触发方式：stdin JSON（Hook自动触发）、命令行参数（手动测试）、git自动检测。

```python
#!/usr/bin/env python3
"""
Hook: <hook purpose>
Associated Skill: <skill-name>
Event: PostToolUse
Matcher: Write|Edit

支持多种触发方式：
1. stdin JSON - Hook 自动触发时使用
2. 命令行参数 - 手动测试: python hook.py file.cpp
3. 自动检测 - 无参数时通过 git diff 检测最近修改的文件

Exit Codes:
  0 - Pass (continue)
  1 - Warning (non-blocking)
  2 - Block (only for PreToolUse)
"""
import json
import subprocess
import sys
from pathlib import Path
from typing import List

# 目标文件扩展名（根据需要修改）
TARGET_EXTENSIONS = {'.cpp', '.h', '.hpp', '.cc', '.cxx', '.c'}

# 缓存已加载的模块（如果需要调用外部脚本）
_cached_module = None


def get_target_module():
    """延迟加载目标模块（如需调用外部脚本）"""
    global _cached_module
    if _cached_module is not None:
        return _cached_module

    # 示例：动态导入外部脚本
    # script_path = Path(__file__).parent.parent.parent.parent / "skills" / "skill-name" / "scripts" / "script.py"
    # if not script_path.exists():
    #     return None
    # import importlib.util
    # spec = importlib.util.spec_from_file_location("module_name", script_path)
    # _cached_module = importlib.util.module_from_spec(spec)
    # spec.loader.exec_module(_cached_module)
    return _cached_module


def process_file(filepath: Path) -> bool:
    """处理单个文件的核心逻辑"""
    # 在这里实现你的处理逻辑
    try:
        # 示例：调用外部模块
        # module = get_target_module()
        # if module:
        #     return module.process_file(filepath)

        print(f"[hook-name] Processed: {filepath}", file=sys.stderr)
        return True
    except Exception as e:
        print(f"[hook-name] Failed to process {filepath}: {e}", file=sys.stderr)
        return False


def is_target_file(filepath: Path) -> bool:
    """检查是否是目标文件类型"""
    return filepath.suffix.lower() in TARGET_EXTENSIONS


def get_files_from_stdin() -> List[Path]:
    """从 stdin JSON 读取文件路径（带超时保护，避免阻塞）"""
    # 先检查是否有数据，避免阻塞
    if not has_stdin_data():
        return []

    try:
        input_data = json.load(sys.stdin)
    except (json.JSONDecodeError, EOFError, ValueError):
        return []

    # 提取文件路径（兼容多种 JSON 格式）
    file_path = input_data.get('tool_input', {}).get('file_path', '')
    if not file_path:
        file_path = input_data.get('tool_params', {}).get('file_path', '')
    if not file_path:
        file_path = input_data.get('file_path', '')

    if file_path:
        return [Path(file_path)]
    return []


def has_stdin_data() -> bool:
    """
    检查 stdin 是否有数据可读（非阻塞）

    关键：避免 json.load(sys.stdin) 无限等待导致弹窗
    """
    # 如果 stdin 是终端（交互式），没有数据
    if sys.stdin.isatty():
        return False

    # Windows 特殊处理
    if sys.platform == 'win32':
        try:
            import msvcrt
            return msvcrt.kbhit() if sys.stdin.isatty() else True
        except ImportError:
            pass
        try:
            import os
            stat = os.fstat(sys.stdin.fileno())
            return stat.st_size > 0
        except:
            return False

    # Unix/Linux: 使用 select
    try:
        import select
        return bool(select.select([sys.stdin], [], [], 0.0)[0])
    except:
        return False


def get_files_from_git() -> List[Path]:
    """通过 git diff 获取最近修改的文件"""
    files = []
    try:
        # 获取已修改但未提交的文件
        result = subprocess.run(
            ['git', 'diff', '--name-only', '--diff-filter=M'],
            capture_output=True, text=True, timeout=5
        )
        if result.returncode == 0:
            for line in result.stdout.strip().split('\n'):
                if line:
                    filepath = Path(line)
                    if filepath.exists() and is_target_file(filepath):
                        files.append(filepath)

        # 获取已暂存的文件
        result = subprocess.run(
            ['git', 'diff', '--name-only', '--cached'],
            capture_output=True, text=True, timeout=5
        )
        if result.returncode == 0:
            for line in result.stdout.strip().split('\n'):
                if line:
                    filepath = Path(line)
                    if filepath.exists() and is_target_file(filepath):
                        files.append(filepath)
    except (subprocess.TimeoutExpired, FileNotFoundError):
        pass

    return list(set(files))  # 去重


def get_files_from_args(args: List[str]) -> List[Path]:
    """从命令行参数获取文件路径"""
    files = []
    for arg in args:
        filepath = Path(arg)
        if filepath.exists() and is_target_file(filepath):
            files.append(filepath)
    return files


def main():
    files_to_process: List[Path] = []

    # 方式 1: 检查命令行参数
    if len(sys.argv) > 1:
        files_to_process = get_files_from_args(sys.argv[1:])

    # 方式 2: 检查 stdin JSON
    if not files_to_process:
        files_to_process = get_files_from_stdin()

    # 方式 3: 通过 git 自动检测
    if not files_to_process:
        files_to_process = get_files_from_git()

    if not files_to_process:
        sys.exit(0)  # 静默退出

    # 处理文件
    processed_count = 0
    for filepath in files_to_process:
        try:
            if process_file(filepath):
                processed_count += 1
        except Exception as e:
            print(f"[hook-name] Error: {e}", file=sys.stderr)

    if processed_count > 0:
        print(f"[hook-name] Processed {processed_count} file(s)", file=sys.stderr)

    sys.exit(0)


if __name__ == '__main__':
    main()
```

### 简化版 Python Hook 脚本模板

如果不需要多种触发方式，可使用简化版：

```python
#!/usr/bin/env python3
"""
Hook: <hook purpose>
Associated Skill: <skill-name>
Event: PostToolUse
Matcher: Write|Edit

Exit Codes:
  0 - Pass (continue)
  1 - Warning (non-blocking)
  2 - Block (only for PreToolUse)
"""
import json
import sys
from pathlib import Path


def main():
    # Read JSON from stdin (reliable across platforms)
    try:
        input_data = json.load(sys.stdin)
    except json.JSONDecodeError:
        sys.exit(0)

    # Extract file path (support multiple JSON formats)
    file_path = input_data.get('tool_input', {}).get('file_path', '')
    if not file_path:
        file_path = input_data.get('tool_params', {}).get('file_path', '')
    if not file_path:
        sys.exit(0)

    # Check file extension (cross-platform path handling)
    filepath = Path(file_path)
    if filepath.suffix.lower() not in ('.cpp', '.h', '.hpp'):
        sys.exit(0)

    # Check file exists
    if not filepath.exists():
        sys.exit(0)

    # Process the file
    try:
        # Your hook logic here
        print(f"[hook-name] Processed: {filepath}", file=sys.stderr)
    except Exception as e:
        print(f"[hook-name] Warning: {e}", file=sys.stderr)
        sys.exit(1)

    sys.exit(0)


if __name__ == '__main__':
    main()
```

### Bash 脚本兼容性增强（如必须使用）

如果必须使用 Bash，添加以下增强：

```bash
#!/bin/bash
# 跨平台兼容的 Bash Hook 脚本

set -euo pipefail

# 方案1: 使用 read 超时（避免 cat 卡住）
INPUT=""
if read -t 5 -r INPUT 2>/dev/null; then
    : # 成功读取
else
    # 尝试从管道读取
    INPUT=$(cat 2>/dev/null || echo "")
fi

# 方案2: 使用 Python 解析 JSON（避免依赖 jq）
if command -v python3 &> /dev/null; then
    FILEPATH=$(echo "$INPUT" | python3 -c "
import sys, json
try:
    data = json.load(sys.stdin)
    print(data.get('tool_params', {}).get('file_path', ''))
except:
    print('')
" 2>/dev/null || echo "")
else
    # 回退到 grep
    FILEPATH=$(echo "$INPUT" | grep -o '"file_path":"[^"]*"' | cut -d'"' -f4 || echo "")
fi

# 路径处理（跨平台）
FILEPATH=$(echo "$FILEPATH" | sed 's|\\|/|g')  # 统一使用正斜杠
```

### 推荐的 Hook 配置

```json
{
  "hooks": {
    "PostToolUse": [
      {
        "matcher": "Write|Edit",
        "hooks": [
          {
            "type": "command",
            "command": "python ./.claude/hooks/my-skill-hooks/scripts/hook.py"
          }
        ]
      }
    ]
  }
}
```

---

## 脚本通用规范

### 脚本头部模板

**Python 版本（推荐）**：

```python
#!/usr/bin/env python3
"""
Hook: <hook purpose>
Associated Skill: <skill-name>
Event: <PostToolUse|PreToolUse|UserPromptSubmit|SessionStart>
Matcher: <matcher pattern>

Exit Codes:
  0 - Pass (continue)
  1 - Warning (non-blocking)
  2 - Block (only for PreToolUse)
"""
```

**Bash 版本**：

```bash
#!/bin/bash
# -----------------------------------------------------------------------------
# Hook: <hook purpose>
# Associated Skill: <skill-name>
# Event: <PostToolUse|PreToolUse|UserPromptSubmit|SessionStart>
# Matcher: <matcher pattern>
# -----------------------------------------------------------------------------
#
# Exit Codes:
#   0 - Pass (继续执行)
#   1 - Warning (非阻塞错误，继续执行)
#   2 - Block (阻塞执行，仅适用于 PreToolUse)
#
# -----------------------------------------------------------------------------

set -euo pipefail
```

### JSON 输入解析模板

**Python 版本（推荐）**：

```python
import json
import sys

try:
    input_data = json.load(sys.stdin)
except json.JSONDecodeError:
    sys.exit(0)

file_path = input_data.get('tool_input', {}).get('file_path', '')
tool_name = input_data.get('tool_name', '')
```

**Bash 版本**：

```bash
# 读取 stdin JSON（带超时保护）
INPUT=""
if read -t 5 -r INPUT 2>/dev/null; then
    : # 成功
else
    INPUT=$(cat 2>/dev/null || echo "")
fi

# 使用 jq 解析字段（推荐）
if command -v jq &> /dev/null; then
    FILEPATH=$(echo "$INPUT" | jq -r '.tool_params.file_path // ""')
    TOOL_NAME=$(echo "$INPUT" | jq -r '.tool_name // ""')
else
    # 回退到 grep/sed（慢但可靠）
    FILEPATH=$(echo "$INPUT" | grep -o '"file_path":"[^"]*"' | cut -d'"' -f4)
    TOOL_NAME=$(echo "$INPUT" | grep -o '"tool_name":"[^"]*"' | cut -d'"' -f4)
fi
```

### Exit Code 语义

```bash
# Exit 0: 通过/继续执行
exit 0

# Exit 1: 警告/非阻塞错误
# 使用场景：发现问题但不应阻止操作
exit 1

# Exit 2: 阻塞
# 使用场景：必须阻止操作（仅 PreToolUse 有效）
exit 2
```

---

## Matcher 模式参考

### 工具匹配模式

```json
// 匹配单个工具
{"matcher": "Write"}

// 匹配多个工具
{"matcher": "Write|Edit"}

// 匹配所有工具
{"matcher": ".*"}

// 匹配 Bash 命令
{"matcher": "Bash"}

// 匹配 Read 工具
{"matcher": "Read"}
```

---

## 优先级建议

- **high**: 安全检查、语法验证、强制规范
- **medium**: 格式化、规范检查、环境验证
- **low**: 上下文注入、激活辅助
