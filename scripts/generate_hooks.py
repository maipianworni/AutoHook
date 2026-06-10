#!/usr/bin/env python3
"""
从 analysis.yaml 生成完整的 hooks 配置包

Phase 2: 生成阶段
1. 根据 proposed_hooks 逐条生成
2. 每个 Hook 生成对应的脚本和配置
3. 组装 settings-patch.json
4. 生成 install.sh 安装脚本
5. 输出完整的 hooks 包

输出目录结构：
./.claude/hooks/<skill-name>-hooks/
├── analysis.yaml          # 判定报告
├── settings-patch.json    # 配置片段
├── scripts/
│   └── merge_settings.py  # 配置合并脚本
├── install.sh             # 安装脚本
└── README.md              # 说明文档
"""

import json
import yaml
import os
import shutil
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple


def is_project_root(path: Path) -> bool:
    """判断给定路径是否是项目根目录"""
    indicators = [
        ".git", ".hg", "package.json", "pyproject.toml",
        "Cargo.toml", "go.mod", "pom.xml", "build.gradle", ".claude"
    ]
    return any((path / indicator).exists() for indicator in indicators)


def detect_skill_location(skill_path: Path) -> Tuple[str, Optional[Path]]:
    """
    检测 skill 的位置类型

    返回：(类型, 项目根目录)
    - 类型: "project" 或 "user"
    - 项目根目录: 如果是项目级，返回项目根目录
    """
    skill_path = Path(skill_path).resolve()

    # 检查是否在用户级 .claude/skills 下
    user_claude = Path.home() / ".claude"
    if skill_path.is_relative_to(user_claude):
        return "user", None

    # 向上遍历查找项目根
    current = skill_path
    while current != current.parent:
        if is_project_root(current):
            return "project", current
        current = current.parent

    return "user", None


def determine_output_dir(skill_path: Path, skill_name: str) -> Path:
    """
    根据 skill 位置确定 hooks 包输出目录

    规则：
    - 如果 skill 在项目下 → 输出到 ./claude/hooks/<skill-name>-hooks/
    - 如果 skill 在用户级 → 输出到 ~/.claude/hooks/<skill-name>-hooks/
    """
    location_type, project_root = detect_skill_location(skill_path)

    if location_type == "project" and project_root:
        # 项目级：输出到项目的 .claude/hooks 目录
        return project_root / ".claude" / "hooks" / f"{skill_name}-hooks"
    else:
        # 用户级：输出到用户的 .claude/hooks 目录
        return Path.home() / ".claude" / "hooks" / f"{skill_name}-hooks"


def load_analysis(analysis_path: str) -> Dict[str, Any]:
    """加载分析报告"""
    with open(analysis_path, 'r', encoding='utf-8') as f:
        return yaml.safe_load(f)


def generate_hook_config(hook_def: Dict[str, Any], skill_name: str = "") -> Dict[str, Any]:
    """
    生成单个 hook 的 JSON 配置（使用嵌套格式）

    正确格式：
    {
      "hooks": {
        "PostToolUse": [
          {
            "matcher": "Write|Edit",
            "hooks": [
              {"type": "command", "command": "python ./.claude/hooks/.../script.py"}
            ]
          }
        ]
      }
    }

    注意：command 类型的 hook 优先使用 Python 脚本（跨平台兼容）
    """
    event = hook_def.get("event", "PostToolUse")
    matcher = hook_def.get("matcher", "")

    hook_entry = {
        "type": hook_def.get("type", "prompt")
    }

    if hook_def.get("type") == "command":
        command = hook_def.get("command", "")
        # 如果命令以 bash 开头，替换为 python
        if command.startswith("bash "):
            # 将 bash script.sh 转换为 python script.py
            script_path = command[5:].strip()  # 移除 "bash "
            if script_path.endswith(".sh"):
                script_path = script_path[:-3] + ".py"
            command = f"python {script_path}"
        hook_entry["command"] = command
    else:
        hook_entry["prompt"] = hook_def.get("prompt", "")

    return {
        "event": event,
        "matcher": matcher,
        "hook": hook_entry
    }


def generate_hook_script(hook_def: Dict[str, Any], skill_name: str) -> Optional[Tuple[str, str]]:
    """
    生成 hook 脚本（Python 版本，跨平台兼容）

    优先使用 Python 脚本，原因：
    - Windows 原生支持
    - stdin 读取更稳定（不会卡住）
    - pathlib 自动处理路径分隔符
    - 内置 json 模块，无需 jq 依赖

    支持三种触发方式：
    1. stdin JSON - Hook 自动触发
    2. 命令行参数 - 手动测试
    3. git 自动检测 - 无参数时
    """
    if hook_def.get("type") != "command":
        return None

    event = hook_def.get("event", "PostToolUse")
    matcher = hook_def.get("matcher", "")
    purpose = hook_def.get("purpose", "Unnamed hook")
    command = hook_def.get("command", "")

    # 生成脚本名称
    event_lower = event.lower().replace("tooluse", "tool")
    script_name = f"{event_lower}_hook.py"

    # 生成 Python 脚本（支持多种触发方式）
    script_content = f'''#!/usr/bin/env python3
"""
Hook: {purpose}
Associated Skill: {skill_name}
Event: {event}
Matcher: {matcher}

支持多种触发方式：
1. stdin JSON - Hook 自动触发时使用
2. 命令行参数 - 手动测试: python {script_name} file.cpp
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

# 目标文件扩展名（根据 skill 需要调整）
TARGET_EXTENSIONS = {{'.cpp', '.h', '.hpp', '.cc', '.cxx', '.c'}}


def is_target_file(filepath: Path) -> bool:
    """检查是否是目标文件类型"""
    return filepath.suffix.lower() in TARGET_EXTENSIONS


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


def get_files_from_stdin() -> List[Path]:
    """从 stdin JSON 读取文件路径（带超时保护）"""
    # 先检查是否有数据，避免阻塞
    if not has_stdin_data():
        return []

    try:
        input_data = json.load(sys.stdin)
    except (json.JSONDecodeError, EOFError, ValueError):
        return []

    # 提取文件路径（兼容多种 JSON 格式）
    file_path = input_data.get('tool_input', {{}}).get('file_path', '')
    if not file_path:
        file_path = input_data.get('tool_params', {{}}).get('file_path', '')
    if not file_path:
        file_path = input_data.get('file_path', '')

    if file_path:
        return [Path(file_path)]
    return []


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
            for line in result.stdout.strip().split('\\n'):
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
            for line in result.stdout.strip().split('\\n'):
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


def process_file(filepath: Path) -> bool:
    """处理单个文件"""
    try:
        # 执行 hook 命令
        cmd = "{command}".replace("{{{{filepath}}}}", str(filepath))
        result = subprocess.run(
            cmd,
            shell=True,
            capture_output=True,
            text=True,
            timeout=30,
            cwd=filepath.parent if filepath.parent.exists() else None
        )
        if result.returncode == 0:
            return True
        else:
            print(f"[{skill_name}] Warning: {{{{result.stderr}}}}", file=sys.stderr)
            return False
    except Exception as e:
        print(f"[{skill_name}] Error: {{{{e}}}}", file=sys.stderr)
        return False


def main():
    files_to_process: List[Path] = []

    # 方式 1: 检查命令行参数
    if len(sys.argv) > 1:
        files_to_process = get_files_from_args(sys.argv[1:])
        if not files_to_process:
            print(f"[{skill_name}] No valid target files in arguments", file=sys.stderr)
            sys.exit(0)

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
                print(f"[{skill_name}] Processed: {{{{filepath}}}}", file=sys.stderr)
        except Exception as e:
            print(f"[{skill_name}] Error: {{{{e}}}}", file=sys.stderr)

    if processed_count > 0:
        print(f"[{skill_name}] Hook executed for {{{{processed_count}}}} file(s)", file=sys.stderr)

    sys.exit(0)


if __name__ == '__main__':
    main()
'''

    return script_name, script_content


def generate_settings_patch(proposed_hooks: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    生成 settings-patch.json（使用嵌套格式）

    嵌套格式：
    {
      "hooks": {
        "EventName": [
          {"matcher": "...", "hooks": [{"type": "...", ...}]}
        ]
      }
    }
    """
    # 按事件分组
    events: Dict[str, List[Dict[str, Any]]] = {}

    for hook_def in proposed_hooks:
        config = generate_hook_config(hook_def)
        event = config["event"]
        matcher = config["matcher"]
        hook_entry = config["hook"]

        if event not in events:
            events[event] = []

        # 查找是否已有相同 matcher 的条目
        existing = None
        for entry in events[event]:
            if entry.get("matcher") == matcher:
                existing = entry
                break

        if existing:
            existing["hooks"].append(hook_entry)
        else:
            events[event].append({
                "matcher": matcher,
                "hooks": [hook_entry]
            })

    return {"hooks": events}


def generate_install_script(skill_name: str, skill_path: Path) -> str:
    """生成 install.sh 安装脚本（保留兼容性）"""
    # 检测 skill 位置信息
    location_type, project_root = detect_skill_location(skill_path)

    # 根据 skill 位置确定默认目标 settings
    if location_type == "project" and project_root:
        default_settings = f"{project_root}/.claude/settings.json"
        settings_note = f"project level (skill is in project: {project_root.name})"
    else:
        default_settings = "$HOME/.claude/settings.json"
        settings_note = "user level (skill is in user directory)"

    return f'''#!/bin/bash
# Installation script for {skill_name} hooks
# Note: For Windows users, use install.py instead
#
# Target settings: {settings_note}

set -euo pipefail

SKILL_NAME="{skill_name}"
SKILL_PATH="{skill_path}"
HOOKS_DIR="$(cd "$(dirname "${{BASH_SOURCE[0]}}")" && pwd)"
PATCH_FILE="$HOOKS_DIR/settings-patch.json"
MERGE_SCRIPT="$HOOKS_DIR/scripts/merge_settings.py"

# 默认目标 settings（根据 skill 位置自动确定）
DEFAULT_SETTINGS="{default_settings}"

echo "=========================================="
echo "Installing hooks for $SKILL_NAME"
echo "=========================================="
echo ""
echo "Configuration:"
echo "  Skill path: $SKILL_PATH"
echo "  Hooks directory: $HOOKS_DIR"
echo "  Default target: $DEFAULT_SETTINGS"
echo ""

# 解析参数
SETTINGS_FILE="$DEFAULT_SETTINGS"
DRY_RUN=false

while [[ $# -gt 0 ]]; do
    case $1 in
        --settings)
            SETTINGS_FILE="$2"
            shift 2
            ;;
        --dry-run)
            DRY_RUN=true
            shift
            ;;
        --help|-h)
            echo "Usage: $0 [OPTIONS]"
            echo ""
            echo "Options:"
            echo "  --settings PATH  Target settings.json (default: auto-detected)"
            echo "  --dry-run        Preview changes without applying"
            echo "  --help           Show this help"
            exit 0
            ;;
        *)
            echo "Unknown option: $1" >&2
            exit 1
            ;;
    esac
done

# 检测 settings 类型
if [[ "$SETTINGS_FILE" == *"$HOME/.claude"* ]]; then
    SETTINGS_TYPE="user"
else
    SETTINGS_TYPE="project"
fi

echo "Target settings: $SETTINGS_FILE ($SETTINGS_TYPE level)"
echo ""

# 验证必需文件
if [[ ! -f "$PATCH_FILE" ]]; then
    echo "Error: Patch file not found: $PATCH_FILE" >&2
    exit 1
fi

# 构建合并命令
MERGE_ARGS="--patch $PATCH_FILE --skill-path $SKILL_PATH"
if [[ "$SETTINGS_FILE" != "$DEFAULT_SETTINGS" ]]; then
    MERGE_ARGS="$MERGE_ARGS --settings $SETTINGS_FILE"
fi
if [[ "$DRY_RUN" == true ]]; then
    MERGE_ARGS="$MERGE_ARGS --dry-run"
fi

# 执行合并
echo "Merging configuration..."
python3 "$MERGE_SCRIPT" $MERGE_ARGS

if [[ $? -eq 0 ]]; then
    echo ""
    echo "=========================================="
    if [[ "$DRY_RUN" == true ]]; then
        echo "Dry run completed. Run without --dry-run to apply."
    else
        echo "Installation completed!"
        echo ""
        echo "To uninstall:"
        echo "  cp $SETTINGS_FILE.backup.* $SETTINGS_FILE"
    fi
    echo "=========================================="
else
    echo ""
    echo "Installation failed." >&2
    exit 1
fi
'''


def generate_install_py(skill_name: str, skill_path: Path) -> str:
    """生成跨平台的 install.py 安装脚本"""
    # 检测 skill 位置信息
    location_type, project_root = detect_skill_location(skill_path)

    # 根据 skill 位置确定默认目标 settings
    if location_type == "project" and project_root:
        default_settings = str(project_root / ".claude" / "settings.json")
        settings_note = f"project level (skill is in project: {project_root.name})"
    else:
        default_settings = "~/.claude/settings.json"
        settings_note = "user level (skill is in user directory)"

    return f'''#!/usr/bin/env python3
"""
Installation script for {skill_name} hooks (Cross-platform)

Target settings: {settings_note}

Usage:
    python install.py [--settings PATH] [--dry-run]

Options:
    --settings PATH  Target settings.json path (default: auto-detected based on skill location)
    --dry-run        Show what would be done without making changes
"""
import argparse
import json
import shutil
import sys
from pathlib import Path
from datetime import datetime


# 从 skill 位置推断的默认目标 settings
DEFAULT_SETTINGS = "{default_settings}"
SKILL_PATH = "{skill_path}"


def is_project_root(path: Path) -> bool:
    """判断给定路径是否是项目根目录"""
    indicators = [
        ".git", ".hg", "package.json", "pyproject.toml",
        "Cargo.toml", "go.mod", "pom.xml", "build.gradle", ".claude"
    ]
    return any((path / indicator).exists() for indicator in indicators)


def detect_skill_location(skill_path: str) -> tuple[str, Path | None]:
    """
    检测 skill 的位置类型

    返回：(类型, 项目根目录)
    """
    skill_path = Path(skill_path).resolve()

    # 检查是否在用户级 .claude 下
    user_claude = Path.home() / ".claude"
    try:
        skill_path.relative_to(user_claude)
        return "user", None
    except ValueError:
        pass

    # 向上遍历查找项目根
    current = skill_path
    while current != current.parent:
        if is_project_root(current):
            return "project", current
        current = current.parent

    return "user", None


def find_settings_file() -> tuple[Path, str]:
    """
    根据 skill 位置确定目标 settings.json

    规则：
    1. 如果 skill 在项目下 → 使用项目级 settings
    2. 如果 skill 在用户级 → 使用用户级 settings
    """
    location_type, project_root = detect_skill_location(SKILL_PATH)

    if location_type == "project" and project_root:
        return project_root / ".claude" / "settings.json", "project"

    return Path.home() / ".claude" / "settings.json", "user"


def backup_settings(settings_path: Path) -> Path | None:
    """Backup existing settings.json"""
    if not settings_path.exists():
        return None

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = settings_path.parent / f"settings.json.backup.{{timestamp}}"
    shutil.copy2(settings_path, backup_path)
    return backup_path


def merge_hooks(existing_hooks: dict, new_hooks: dict) -> dict:
    """Merge hooks configuration (nested format)"""
    merged = dict(existing_hooks)

    for event, new_entries in new_hooks.items():
        if event not in merged:
            merged[event] = new_entries
        else:
            for new_entry in new_entries:
                matcher = new_entry.get("matcher", "")
                existing = None

                for entry in merged[event]:
                    if entry.get("matcher") == matcher:
                        existing = entry
                        break

                if existing:
                    existing_hooks_list = existing.get("hooks", [])
                    for new_hook in new_entry.get("hooks", []):
                        is_duplicate = False
                        for h in existing_hooks_list:
                            if (h.get("type") == new_hook.get("type") and
                                h.get("command") == new_hook.get("command") and
                                h.get("prompt") == new_hook.get("prompt")):
                                is_duplicate = True
                                break

                        if not is_duplicate:
                            existing_hooks_list.append(new_hook)
                else:
                    merged[event].append(new_entry)

    return merged


def main():
    parser = argparse.ArgumentParser(description=f"Install {skill_name} hooks")
    parser.add_argument("--settings", help="Target settings.json path (overrides auto-detection)")
    parser.add_argument("--dry-run", action="store_true", help="Show changes without applying")
    args = parser.parse_args()

    # Determine paths
    hooks_dir = Path(__file__).parent
    patch_file = hooks_dir / "settings-patch.json"

    if args.settings:
        settings_path = Path(args.settings)
        settings_type = "specified"
    else:
        # 根据 skill 位置自动确定目标 settings
        settings_path, settings_type = find_settings_file()

    print("=" * 50)
    print(f"Installing hooks for {skill_name}")
    print("=" * 50)
    print()
    print(f"Configuration:")
    print(f"  Skill path: {{SKILL_PATH}}")
    print(f"  Hooks directory: {{hooks_dir}}")
    print(f"  Target settings: {{settings_path}} ({{settings_type}} level)")
    print()

    # Check patch file
    if not patch_file.exists():
        print(f"Error: Patch file not found: {{patch_file}}", file=sys.stderr)
        sys.exit(1)

    # Load patch
    with open(patch_file, 'r', encoding='utf-8') as f:
        patch_data = json.load(f)

    # Load or create settings
    if settings_path.exists():
        with open(settings_path, 'r', encoding='utf-8') as f:
            settings_data = json.load(f)
    else:
        settings_data = {{}}
        print(f"Creating new settings file: {{settings_path}}")

    # Merge hooks
    if "hooks" in patch_data:
        existing_hooks = settings_data.get("hooks", {{}})
        new_hooks = patch_data["hooks"]
        settings_data["hooks"] = merge_hooks(existing_hooks, new_hooks)

    # Dry run
    if args.dry_run:
        print("\\n[Dry run] Would write to: {{settings_path}}")
        print("\\nNew hooks to be added:")
        for event, entries in patch_data.get("hooks", {{}}).items():
            for entry in entries:
                for hook in entry.get("hooks", []):
                    print(f"  - [{{event}}] {{hook.get('type')}}")
        print("\\nTo apply, run without --dry-run")
        return

    # Backup
    if settings_path.exists():
        backup_path = backup_settings(settings_path)
        if backup_path:
            print(f"Backup created: {{backup_path.name}}")

    # Write settings
    settings_path.parent.mkdir(parents=True, exist_ok=True)
    with open(settings_path, 'w', encoding='utf-8') as f:
        json.dump(settings_data, f, indent=2, ensure_ascii=False)

    print()
    print("=" * 50)
    print("Installation completed!")
    print("=" * 50)
    print()
    print("To uninstall:")
    print(f"  cp {{settings_path}}.backup.* {{settings_path}}")


if __name__ == "__main__":
    main()
'''


def generate_readme(skill_name: str, proposed_hooks: List[Dict[str, Any]],
                   skill_path: Path, output_dir: Path) -> str:
    """生成 README.md"""
    location_type, _ = detect_skill_location(skill_path)

    hook_list = "\n".join([
        f"- **{h.get('event')}**: {h.get('purpose', 'N/A')}"
        for h in proposed_hooks
    ])

    return f'''# {skill_name} Hooks

自动生成的 Hook 配置包，由 `hook-from-skill` meta-skill 创建。

## Skill 信息

- **名称**: {skill_name}
- **位置类型**: {location_type} level
- **输出目录**: {output_dir}

## 包含的 Hooks

{hook_list}

## 快速安装

### Unix / macOS

```bash
cd {output_dir.name}
bash install.sh
```

### Windows / 跨平台（推荐）

```bash
cd {output_dir.name}
python install.py
```

### Dry Run（预览模式）

```bash
python install.py --dry-run
```

## 手动安装

### 1. 备份现有配置

```bash
cp ~/.claude/settings.json ~/.claude/settings.json.backup.$(date +%Y%m%d_%H%M%S)
```

### 2. 合并配置

```bash
python scripts/merge_settings.py \\
    --patch settings-patch.json \\
    --settings ~/.claude/settings.json
```

```bash
python3 scripts/merge_settings.py \\
    --patch settings-patch.json \\
    --settings ~/.claude/settings.json
```

## 卸载

```bash
cp ~/.claude/settings.json.backup.YYYYMMDD_HHMMSS ~/.claude/settings.json
```

## 生成信息

- **生成工具**: hook-from-skill meta-skill
- **目标 Skill**: {skill_name}
- **Skill 路径**: {skill_path}
'''


def main():
    import argparse

    parser = argparse.ArgumentParser(
        description="从 analysis.yaml 生成完整的 hooks 配置包"
    )
    parser.add_argument(
        "--analysis", "-a",
        required=True,
        help="Path to analysis.yaml"
    )
    parser.add_argument(
        "--skill-path", "-s",
        required=True,
        help="Path to the target skill (used to determine output location)"
    )
    parser.add_argument(
        "--output", "-o",
        help="Output directory (default: auto-detect based on skill location)"
    )
    parser.add_argument(
        "--skill-name",
        help="Skill name (default: extracted from skill-path)"
    )

    args = parser.parse_args()

    # 加载分析报告
    analysis = load_analysis(args.analysis)
    proposed_hooks = analysis.get("proposed_hooks", [])

    if not proposed_hooks:
        print("No hooks to generate (recommendation: none)")
        return

    # 确定 skill 名称
    skill_name = args.skill_name
    if not skill_name:
        skill_name = Path(args.skill_path).name

    # 确定 skill 路径
    skill_path = Path(args.skill_path).resolve()

    # 确定输出目录
    if args.output:
        output_dir = Path(args.output)
    else:
        output_dir = determine_output_dir(skill_path, skill_name)

    # 创建输出目录
    scripts_dir = output_dir / "scripts"
    output_dir.mkdir(parents=True, exist_ok=True)
    scripts_dir.mkdir(exist_ok=True)

    print(f"Generating hooks package for: {skill_name}")
    print(f"Skill location: {skill_path}")
    print(f"Output directory: {output_dir}")
    print()

    # 1. 复制 analysis.yaml
    shutil.copy2(args.analysis, output_dir / "analysis.yaml")
    print("✓ analysis.yaml")

    # 2. 生成 settings-patch.json
    settings_patch = generate_settings_patch(proposed_hooks)
    with open(output_dir / "settings-patch.json", 'w') as f:
        json.dump(settings_patch, f, indent=2)
    print("✓ settings-patch.json")

    # 3. 复制 merge_settings.py
    merge_src = Path(__file__).parent / "merge_settings.py"
    if merge_src.exists():
        shutil.copy2(merge_src, scripts_dir / "merge_settings.py")
        print("✓ scripts/merge_settings.py")

    # 4. 生成 hook 脚本
    for hook_def in proposed_hooks:
        result = generate_hook_script(hook_def, skill_name)
        if result:
            script_name, script_content = result
            script_path = scripts_dir / script_name
            script_path.write_text(script_content)
            script_path.chmod(0o755)
            print(f"✓ scripts/{script_name}")

    # 5. 生成 install.sh (Unix/Mac)
    install_script = generate_install_script(skill_name, skill_path)
    install_path = output_dir / "install.sh"
    install_path.write_text(install_script)
    install_path.chmod(0o755)
    print("✓ install.sh")

    # 5.5 生成 install.py (Cross-platform, recommended for Windows)
    install_py_script = generate_install_py(skill_name, skill_path)
    install_py_path = output_dir / "install.py"
    install_py_path.write_text(install_py_script)
    install_py_path.chmod(0o755)
    print("✓ install.py")

    # 6. 生成 README.md
    readme = generate_readme(skill_name, proposed_hooks, skill_path, output_dir)
    with open(output_dir / "README.md", 'w') as f:
        f.write(readme)
    print("✓ README.md")

    print()
    print("=" * 50)
    print(f"Hooks package generated successfully!")
    print("=" * 50)
    print(f"Location: {output_dir}")
    print(f"Total hooks: {len(proposed_hooks)}")
    print()
    print("To install:")
    print("  Unix/Mac:  bash install.sh")
    print("  Windows:   python install.py")
    print("  Or:        python install.py (cross-platform)")


if __name__ == "__main__":
    main()
