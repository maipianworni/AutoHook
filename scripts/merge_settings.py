#!/usr/bin/env python3
"""
安全地将 settings-patch.json 合并到现有 settings.json

功能：
1. 备份现有 settings.json
2. 合并 hooks 配置（不覆盖已有 hooks）
3. 保留其他配置项
4. 验证合并后的 JSON 格式
5. 根据 skill 位置智能选择合并目标
"""

import json
import sys
import shutil
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Any, Optional, Tuple


def is_project_root(path: Path) -> bool:
    """
    判断给定路径是否是项目根目录

    检测标准：
    - 存在 .git 目录
    - 存在 package.json / pyproject.toml / Cargo.toml 等项目配置文件
    - 存在 .claude 目录
    """
    indicators = [
        ".git",
        ".hg",
        "package.json",
        "pyproject.toml",
        "Cargo.toml",
        "go.mod",
        "pom.xml",
        "build.gradle",
        ".claude",
    ]
    return any((path / indicator).exists() for indicator in indicators)


def detect_skill_location(skill_path: Path) -> Tuple[str, Path]:
    """
    检测 skill 的位置类型

    返回：(类型, 项目根目录)
    - 类型: "project" 或 "user"
    - 项目根目录: 如果是项目级，返回项目根目录；否则返回 None
    """
    skill_path = Path(skill_path).resolve()

    # 检查是否在用户级 .claude/skills 下
    user_claude = Path.home() / ".claude"
    if skill_path.is_relative_to(user_claude):
        return "user", None

    # 检查是否在某个项目的 .claude/skills 下
    # 向上遍历查找项目根
    current = skill_path
    while current != current.parent:
        if is_project_root(current):
            return "project", current
        current = current.parent

    # 默认为用户级
    return "user", None


def find_target_settings(skill_path: Optional[Path] = None) -> Path:
    """
    根据 skill 位置确定目标 settings.json

    规则：
    1. 如果指定了 skill_path 且它在项目下 → 使用项目级 settings
    2. 如果当前目录是项目根目录 → 使用项目级 settings
    3. 否则 → 使用用户级 settings
    """
    # 如果指定了 skill 路径，检测其位置
    if skill_path:
        location_type, project_root = detect_skill_location(skill_path)
        if location_type == "project" and project_root:
            return project_root / ".claude" / "settings.json"

    # 检查当前工作目录是否是项目根
    cwd = Path.cwd()
    if is_project_root(cwd):
        return cwd / ".claude" / "settings.json"

    # 默认使用用户级
    return Path.home() / ".claude" / "settings.json"


def find_settings_file(prefer_project: bool = True) -> Optional[Path]:
    """
    查找 settings.json 文件位置（向后兼容）

    优先级（当 prefer_project=True）：
    1. 项目级：<cwd>/.claude/settings.json
    2. 用户级：~/.claude/settings.json
    """
    # 项目级 settings
    project_settings = Path.cwd() / ".claude" / "settings.json"
    user_settings = Path.home() / ".claude" / "settings.json"

    if prefer_project:
        # 优先使用项目级 settings
        return project_settings
    else:
        # 优先使用已存在的 settings
        if project_settings.exists():
            return project_settings
        if user_settings.exists():
            return user_settings
        return project_settings


def backup_settings(settings_path: Path) -> Path:
    """备份现有 settings.json"""
    if not settings_path.exists():
        return None

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = settings_path.parent / f"settings.json.backup.{timestamp}"
    shutil.copy2(settings_path, backup_path)
    return backup_path


def load_json(path: Path) -> Dict[str, Any]:
    """加载 JSON 文件"""
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)


def save_json(path: Path, data: Dict[str, Any], indent: int = 2):
    """保存 JSON 文件"""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=indent, ensure_ascii=False)


def merge_hooks(existing_hooks: Dict[str, Any],
                new_hooks: Dict[str, Any]) -> Dict[str, Any]:
    """
    合并 hooks 配置（嵌套格式）

    格式：
    {
      "PostToolUse": [
        {"matcher": "...", "hooks": [{"type": "...", ...}]}
      ]
    }
    """
    merged = dict(existing_hooks)

    for event, new_entries in new_hooks.items():
        if event not in merged:
            merged[event] = new_entries
        else:
            # 合并同一事件的 hook 条目
            for new_entry in new_entries:
                matcher = new_entry.get("matcher", "")
                existing = None

                # 查找匹配的 matcher
                for entry in merged[event]:
                    if entry.get("matcher") == matcher:
                        existing = entry
                        break

                if existing:
                    # 合并 hooks 数组
                    existing_hooks_list = existing.get("hooks", [])
                    for new_hook in new_entry.get("hooks", []):
                        # 检查是否重复（type 和 command/prompt 相同）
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


def merge_settings(existing: Dict[str, Any],
                   patch: Dict[str, Any]) -> Dict[str, Any]:
    """合并 settings 配置（支持嵌套格式的 hooks）"""
    result = dict(existing)

    # 合并 hooks（嵌套格式）
    if "hooks" in patch:
        existing_hooks = existing.get("hooks", {})
        new_hooks = patch["hooks"]
        result["hooks"] = merge_hooks(existing_hooks, new_hooks)

    # 合并其他顶级字段（不覆盖已有字段）
    for key, value in patch.items():
        if key != "hooks" and key not in result:
            result[key] = value

    return result


def validate_settings(data: Dict[str, Any]) -> bool:
    """
    验证 settings 数据结构（支持嵌套格式）

    嵌套格式：
    {
      "hooks": {
        "EventName": [
          {"matcher": "...", "hooks": [{"type": "...", ...}]}
        ]
      }
    }
    """
    # 基本结构验证
    if "hooks" in data:
        hooks = data["hooks"]

        # 支持两种格式：嵌套格式（dict）和旧格式（list）
        if isinstance(hooks, list):
            # 旧格式，提示但不阻止
            print("Warning: 'hooks' uses old flat format. Nested format recommended.", file=sys.stderr)
            return True

        if not isinstance(hooks, dict):
            print("Error: 'hooks' must be a dict (nested format)", file=sys.stderr)
            return False

        # 验证嵌套格式
        valid_events = ["PreToolUse", "PostToolUse", "UserPromptSubmit",
                       "SessionStart", "AgentStart", "AgentComplete"]

        for event, entries in hooks.items():
            if event not in valid_events:
                print(f"Warning: Unknown event '{event}'", file=sys.stderr)

            if not isinstance(entries, list):
                print(f"Error: hooks['{event}'] must be a list", file=sys.stderr)
                return False

            for i, entry in enumerate(entries):
                if not isinstance(entry, dict):
                    print(f"Error: hooks['{event}'][{i}] must be an object", file=sys.stderr)
                    return False

                # 验证 matcher
                if "matcher" not in entry:
                    print(f"Error: hooks['{event}'][{i}] missing 'matcher' field",
                          file=sys.stderr)
                    return False

                # 验证 hooks 数组
                hook_list = entry.get("hooks", [])
                if not isinstance(hook_list, list):
                    print(f"Error: hooks['{event}'][{i}].hooks must be a list",
                          file=sys.stderr)
                    return False

                for j, hook in enumerate(hook_list):
                    if not isinstance(hook, dict):
                        print(f"Error: hooks['{event}'][{i}].hooks[{j}] must be an object",
                              file=sys.stderr)
                        return False

                    if "type" not in hook:
                        print(f"Error: hooks['{event}'][{i}].hooks[{j}] missing 'type' field",
                              file=sys.stderr)
                        return False

                    # 验证特定类型的必需字段
                    if hook["type"] == "command" and "command" not in hook:
                        print(f"Error: hooks['{event}'][{i}].hooks[{j}] type is 'command' but missing 'command' field",
                              file=sys.stderr)
                        return False

                    if hook["type"] == "prompt" and "prompt" not in hook:
                        print(f"Error: hooks['{event}'][{i}].hooks[{j}] type is 'prompt' but missing 'prompt' field",
                              file=sys.stderr)
                        return False

    return True


def print_diff(before: Dict[str, Any], after: Dict[str, Any]):
    """打印合并前后的差异（支持嵌套格式）"""
    before_hooks = before.get("hooks", {})
    after_hooks = after.get("hooks", {})

    # 计算总 hook 数量
    def count_hooks(hooks_dict):
        if isinstance(hooks_dict, list):
            return len(hooks_dict)
        total = 0
        for entries in hooks_dict.values():
            if isinstance(entries, list):
                for entry in entries:
                    if isinstance(entry, dict):
                        total += len(entry.get("hooks", []))
        return total

    before_count = count_hooks(before_hooks)
    after_count = count_hooks(after_hooks)
    new_count = after_count - before_count

    print(f"\n=== Merge Summary ===")
    print(f"Before: {before_count} hooks")
    print(f"After:  {after_count} hooks")
    print(f"Added:  {new_count} new hooks")

    if new_count > 0:
        print("\nNew hooks added:")
        for event, entries in after_hooks.items():
            if event not in before_hooks:
                for entry in entries:
                    for hook in entry.get("hooks", []):
                        print(f"  - [{event}] {hook.get('type')}")
                        print(f"    Matcher: {entry.get('matcher')}")


def main():
    import argparse

    parser = argparse.ArgumentParser(
        description="Safely merge settings-patch.json into settings.json"
    )
    parser.add_argument(
        "--patch",
        required=True,
        help="Path to settings-patch.json"
    )
    parser.add_argument(
        "--settings",
        help="Path to settings.json (default: auto-detect based on skill location)"
    )
    parser.add_argument(
        "--skill-path",
        help="Path to the skill being analyzed (used to determine target settings)"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would be done without making changes"
    )
    parser.add_argument(
        "--no-backup",
        action="store_true",
        help="Skip backup creation"
    )

    args = parser.parse_args()

    # 查找或确定 settings.json 路径
    if args.settings:
        settings_path = Path(args.settings)
    else:
        # 根据 skill 路径确定目标 settings
        skill_path = Path(args.skill_path) if args.skill_path else None
        settings_path = find_target_settings(skill_path)

    # 检测并显示目标类型
    if ".claude/settings.json" in str(settings_path):
        # 检查是否是项目级
        try:
            settings_parent = settings_path.parent.parent
            if is_project_root(settings_parent):
                settings_type = "project"
            else:
                settings_type = "user"
        except:
            settings_type = "unknown"
    else:
        settings_type = "user"

    print(f"Target settings: {settings_path} ({settings_type} level)")

    # 加载 patch 文件
    patch_path = Path(args.patch)
    if not patch_path.exists():
        print(f"Error: Patch file not found: {patch_path}", file=sys.stderr)
        sys.exit(1)

    patch_data = load_json(patch_path)

    # 验证 patch 格式
    if not validate_settings(patch_data):
        print("Error: Invalid patch file format", file=sys.stderr)
        sys.exit(1)

    # 加载或初始化 settings
    if settings_path.exists():
        existing_data = load_json(settings_path)
    else:
        existing_data = {}
        print(f"Creating new settings file: {settings_path}")

    # 执行合并
    merged_data = merge_settings(existing_data, patch_data)

    # 验证合并结果
    if not validate_settings(merged_data):
        print("Error: Merged settings validation failed", file=sys.stderr)
        sys.exit(1)

    # 显示差异
    print_diff(existing_data, merged_data)

    # Dry run 模式
    if args.dry_run:
        print("\n[Dry run] No changes made.")
        print(f"To apply changes, run without --dry-run")
        return

    # 备份
    if settings_path.exists() and not args.no_backup:
        backup_path = backup_settings(settings_path)
        if backup_path:
            print(f"\nBackup created: {backup_path.name}")

    # 保存合并结果
    save_json(settings_path, merged_data)
    print(f"\nSettings updated: {settings_path}")


if __name__ == "__main__":
    main()
