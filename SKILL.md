---
name: hook-from-skill
description: >
  从现有 SKILL.md 自动分析并生成配套的 Claude Code Hook 配置。
  当用户提到"给这个 skill 加 hook"、"分析 skill 是否需要 hook"、"skill 触发不稳定"、
  "确保 skill 规则被执行"、"生成 hook 配置"、"hook 化"时触发。
  也在用户要求审计 skill 可靠性、分析 skill 与 hook 的关系时触发。
  即使用户只说"这个 skill 的规则不够靠谱"也应触发。
  核心原则：不是所有 Skill 都需要 Hook - 会明确告知用户为什么某个 skill 不需要 hook。
---

# hook-from-skill

将 Skill 中的确定性规则提取为 Hook 配置，同时保留 Skill 中适合语义触发的部分。

## 核心原则

> **不是所有 Skill 都需要 Hook**。Hook 是重量级的确定性工具，滥用会导致每次 prompt 都跑一堆脚本、拖慢响应、过度约束 Claude 的判断力。本 skill 会明确告诉你某个 Skill 是否需要 Hook，以及为什么。

## 工作流程

### Phase 1: 分析（始终执行）

1. **分析目标skill**
   - 参考 `references/skill-hook-analysis-methodology.md` 的**分析流程**进行分析

2. **输出分析报告**
   - 向用户展示分析结果和判定理由
   - 等待用户确认

如果判定为 **none**，解释原因并结束。不要为了"有输出"而勉强生成 Hook。

### Phase 2: 生成（用户确认后执行）

仅在用户确认且推荐级别不是 none 时执行。

#### 2.0 选择生成方式

向用户提供选择：

| 方式 | 说明 | 适用场景 |
|------|------|----------|
| **A. 自动化** | 调用 `generate_hooks.py` 脚本，自动生成完整 hooks 包 | 快速生成、标准化输出 |
| **B. 手动** | Claude 逐步生成配置和脚本，可深度定制 | 需要精细控制、复杂规则 |

> 默认推荐 **方式 A**，除非用户明确要求手动。

---

#### 方式 A：自动化生成（推荐）

使用 `scripts/generate_hooks.py` 自动生成完整 hooks 包。

**前提条件**：
- Phase 1 的分析报告已保存为 `analysis.yaml`

**执行步骤**：

1. **保存分析报告**（如尚未保存）
   ```yaml
   # analysis.yaml
   skill_name: <skill-name>
   recommendation: <full/partial/activation_assist>
   scores:
     automation_feasibility: X.X
     trigger_certainty: X.X
     result_certainty: X.X
     enforcement_level: X.X
     side_effect_control: X.X
     total: X.XX
   proposed_hooks:
     - event: PostToolUse
       matcher: "Write|Edit"
       type: command
       purpose: "..."
       command: "..."
   ```

2. **调用生成脚本**
   ```bash
   python ./.claude/skills/hook-from-skill/scripts/generate_hooks.py \
       --analysis analysis.yaml \
       --skill-path <target-skill-path> \
       [--output <output-dir>]
   ```

3. **脚本自动生成**
   - `settings-patch.json` - 嵌套格式的配置片段
   - `scripts/merge_settings.py` - 配置合并工具
   - `scripts/post_tooluse_hook.py` - Python Hook 脚本（优先）
   - `install.sh` - Unix/macOS 安装脚本
   - `install.py` - 跨平台安装脚本（推荐）
   - `README.md` - 说明文档

4. **审查生成结果** - 检查生成的脚本是否符合 skill 规则

5. **安装**
   ```bash
   # Unix/macOS
   cd <output-dir> && bash install.sh

   # Windows/跨平台（推荐）
   cd <output-dir> && python install.py
   ```

---

#### 方式 B：手动生成

适合需要深度定制的场景。

**B.1 确定生成策略**

| 推荐级别 | Event | Type | 目的 |
|---------|-------|------|------|
| **full** | PostToolUse | command/prompt | 功能性 Hook，自动执行规则检查 |
| **partial** | PostToolUse | prompt | 部分自动化，需 Claude 判断 |
| **activation_assist** | UserPromptSubmit | prompt | 辅助激活 Hook，提升触发可靠性 |

**B.2 生成 Hook 配置**

1. 参考 `references/hook-templates.md` 选择合适的模板
2. **根据 proposed_hooks 逐条生成**
3. **选择合适的 event**：
   - full/partial → PostToolUse
   - activation_assist → UserPromptSubmit
4. **选择合适的 type**：command 或 prompt
5. **编写 matcher 和 glob 模式**

**B.3 生成 Hook 脚本（仅 command 类型）**

- **只为 `type: "command"` 的 hook 生成脚本**
- **`type: "prompt"` 的 hook 不需要脚本**

**跨平台脚本规范（优先使用 Python）**：

| 特性 | Python（推荐） | Bash |
|------|---------------|------|
| Windows 兼容 | 原生支持 | 需要 MINGW64/WSL |
| stdin 读取 | `json.load(sys.stdin)` 稳定 | `cat` 可能卡住 |
| 路径处理 | `pathlib.Path` 自动处理 | `\` vs `/` 问题 |
| JSON 解析 | 内置 `json` 模块 | 依赖 jq |

**Python 脚本模板**
参考`references/hook-templates.md`

**B.4 生成配置文件**

1. **`settings-patch.json`** - 可合并到 settings.json 的配置片段（嵌套格式）
2. **`install.sh`** - Unix/macOS 安装脚本
3. **`install.py`** - 跨平台安装脚本（推荐，支持 Windows）
4. **复制 `merge_settings.py`** - 从 hook-from-skill 复制到 scripts/

**B.5 输出完整 Hooks 包**
如果分析报告中的recommendation类型非activation_assist，则输出目录结构为
```
./.claude/hooks/<skill-name>-hooks/
├── analysis.yaml              # 判定报告
├── settings-patch.json        # 配置片段（嵌套格式）
├── scripts/
│   ├── merge_settings.py      # 配置合并脚本（始终复制）
│   ├── post_tooluse_hook.py   # Python hook 脚本（按需生成）
│   ├── post_tooluse_hook.sh   # Bash hook 脚本（按需生成）
│   └── ...                     # 其他 hook 脚本（按需生成）
├── install.sh                 # Unix/macOS 安装
├── install.py                 # 跨平台安装（推荐）
└── README.md                  # 说明文档
```
如果分析报告中的recommendation类型为activation_assist，则参考`references/skill-hook-analysis-methodology.md`中第九章**activation_assist 特殊处理**中的目录结构。
---

### Phase 3: 验证（可选）

1. 检查脚本语法（shellcheck / bash -n）
2. 模拟 stdin JSON 输入，验证 exit code
3. 检查 matcher 正则准确性
4. 检查与现有 settings.json 的冲突

## 分析报告格式

输出分析时使用以下格式：

```markdown
# Skill Hook 分析报告：{skill-name}

## 基本信息

| 属性 | 值 |
|------|-----|
| **名称** | {name} |
| **类别** | {category（由五维特征推断）} |

## 五维评分

| 维度 | 分数 | 依据 | **量化依据** |
|------|------|------|-------------|
| 自动化可行性 | X.X | {文字依据} | **{可检测规则占比 / 有无脚本}** |
| 触发确定性 | X.X | {文字依据} | **{触发词列表数量 / 需参数数量}** |
| 结果确定性 | X.X | {文字依据} | **{输出类型：唯一/多选/报告}** |
| 强制程度 | X.X | {文字依据} | **{关键词统计：MUST=X, SHOULD=Y}** |
| 副作用可控 | X.X | {文字依据} | **{操作类型：只读/修改/dry-run}** |
| **总分（推荐度）** | **X.XX** | 计算过程（必须展示） | - |

## Hook 推荐

| 属性 | 值 |
|------|-----|
| **推荐级别** | {full/partial/none/activation_assist} |
| **核心理由** | {一句话说明} |
| **判定路径** | 规则X：{触发确定性条件}，{推荐度条件} |
```

## Hook 类型选择指南

### Event 选择优先级

1. **PostToolUse（首选）** - 验证写入内容、自动格式化，不干扰用户操作流程
2. **PreToolUse（次选）** - 阻止不合规操作、提前警告，可能打断用户思路
3. **UserPromptSubmit（慎用）** - **仅用于 activation_assist**，辅助激活触发不稳定的 skill
4. **SessionStart（特殊）** - 上下文注入类 skill，每次会话只执行一次

### Type 选择优先级

1. **command（首选）** - 有可执行脚本的功能，确定性高、可测试
2. **prompt（次选）** - 需要 Claude 判断的场景，依赖模型能力

### Matcher 指南

| 场景 | Matcher | Glob 示例 |
|------|---------|----------|
| 头文件操作 | Write\|Edit | *.h, *.hpp |
| 源文件操作 | Write\|Edit | *.cpp, *.cc |
| 测试文件 | Write\|Edit | *test*.cpp, *Test*.cpp |
| 任意文件修改 | Write\|Edit | * |
| Shell 命令 | Bash | - |
| 所有工具 | .* | - |
| **用户输入（activation_assist）** | .* | - |

## 不做什么

- 不修改原始 SKILL.md（除非用户明确要求添加 frontmatter hooks）
- 不生成与 Skill 语义重复的 Hook（如果 Skill 已能可靠触发的规则）
- 不为纯知识类内容生成 Hook

## 参考

- 判定框架和评分规则：`references/skill-hook-analysis-methodology.md`
- Hook 配置和脚本模板：`references/hook-templates.md`
