# Skill Hook 可行性分析标准与流程

基于对 10 个 skill 的深度分析，总结出以下分析标准、流程和判定规则。

---

## 一、核心判定标准

### 1. 五维评估模型

对每个 skill 从 5 个维度评估，每个维度 0-1 分：

| 维度 | 评估问题 | 高分信号 | 低分信号 |
|------|---------|---------|---------|
| **自动化可行性** | 能否用脚本自动执行？ | 有可执行脚本、规则明确 | 需要语义理解、专家判断 |
| **触发确定性** | 触发条件是否明确？ | 特定文件类型、操作类型 | 需要用户指定参数、路径 |
| **结果确定性** | 执行结果是否确定？ | 非对即错、格式化输出 | 需要人工决策、多种可能 |
| **强制程度** | 是否必须执行？ | "MUST"、"FORBIDDEN" | "建议"、"参考"、"可选" |
| **副作用可控** | 执行后是否有风险？ | 只读检查、可回滚 | 修改文件、不可逆操作 |

**判定公式**：
```
Hook 推荐度 = (自动化可行性 × 0.3) + (触发确定性 × 0.2) + (结果确定性 × 0.2)
              + (强制程度 × 0.2) + (副作用可控 × 0.1)

推荐级别判定（按优先级顺序检查，**每个规则的生效条件已标明完整范围**）：

1. 触发确定性 = 0 → none（主动调用型）
   理由：用户必须显式调用，无法自动触发
   生效范围：触发确定性 = 0，推荐度任意

2. 推荐度 < 0.4 → none
   理由：综合评分过低，不适合任何形式的自动化
   生效范围：触发确定性 > 0，推荐度 < 0.4

3. 触发确定性 **< 0.5** 且 推荐度 >= 0.4 → activation_assist
   理由：有价值但触发不稳定（确定性严格小于 0.5），需在用户输入时辅助激活
   生效范围：0 < 触发确定性 < 0.5，推荐度 >= 0.4
   注意：即使推荐度 >= 0.7，因触发不稳定仍走此规则

4. 推荐度 >= 0.7 → full
   理由：综合表现优秀，适合完全自动化
   生效范围：触发确定性 >= 0.5，推荐度 >= 0.7

5. 其他情况 → partial
   理由：有部分自动化潜力，适合部分场景
   生效范围：触发确定性 >= 0.5，0.4 <= 推荐度 < 0.7

判定矩阵（完整覆盖）：
┌─────────────────────────────────────────────────────────────────────────┐
│                    │ 推荐度 < 0.4 │ 0.4 <= 推荐度 < 0.7 │ 推荐度 >= 0.7 │
├─────────────────────────────────────────────────────────────────────────┤
│ 触发确定性 = 0     │ none (规则1) │ none (规则1)        │ none (规则1)  │
│ 0 < 触发确定性 < 0.5│ none (规则2) │ activation_assist   │ activation_   │
│                    │             │ (规则3)             │ assist (规则3)│
│ 触发确定性 >= 0.5  │ none (规则2) │ partial (规则5)     │ full (规则4)  │
└─────────────────────────────────────────────────────────────────────────┘
**关键点**：
- 0.5 本身不属于 activation_assist，触发确定性 = 0.5 时走 partial/full 路径
- 规则3优先于规则4：触发不稳定时，即使高分也不自动 hook
```

### 2. 各维度量化评分规则（改进版）

> **重要**：以下评分必须严格参照锚点，避免主观判断。评分时先确定锚点区间，再在区间内微调。

#### 自动化可行性评分

| 分数 | 锚点 | 必要条件（ALL） | 典型案例 |
|------|------|----------------|---------|
| **1.0** | 完全自动化 | 有脚本 + 规则100%明确 + 有dry-run | cpp-include-sorter |
| **0.9** | 高度自动化 | 有脚本 + 规则100%明确 | 语法检查脚本 |
| **0.8** | 可自动化 | 有脚本 + 规则>80%明确 | 代码格式化工具 |
| **0.6** | 部分自动化 | 无脚本但>50%规则可正则检测 | 命名规范检查 |
| **0.5** | 混合模式 | 无脚本 + 30-50%规则可检测 | 日志覆盖分析 |
| **0.4** | 需简单语义 | 无脚本 + <30%规则可检测 | 代码风格建议 |
| **0.3** | 需语义理解 | 需理解业务逻辑 | 测试生成 |
| **0.2** | 需专家判断 | 需多轮分析 | 安全审查 |
| **0.1** | 需创意/迭代 | 需设计+迭代验证 | skill创建 |
| **0** | 完全手动 | 需人类专家全程参与 | 架构评估 |

**量化计算方法**（避免主观判断）：
```
可检测规则占比 = (可用正则/脚本检测的规则数) / (总规则数)

评分映射：
- 有脚本且规则100%明确 → 0.9-1.0
- 有脚本且规则>80%明确 → 0.8
- 无脚本，可检测占比 > 50% → 0.6
- 无脚本，可检测占比 30-50% → 0.5
- 无脚本，可检测占比 < 30% → 0.3-0.4
- 需语义理解/专家判断 → 0.1-0.2

示例计算：
- openharmony-cpp: 总规则约15条，可正则检测约9条（#pragma once、命名规范、头文件保护等）
  可检测占比 = 9/15 = 60% → 0.6（而非主观的0.5或0.6）
```

#### 触发确定性评分

| 分数 | 锚点 | 判断依据 | 典型案例 |
|------|------|---------|---------|
| **1.0** | 纯文件类型 | 只需匹配 `*.h` 或 `*.cpp` | 头文件格式化 |
| **0.9** | 文件类型+操作 | 匹配 `*.cpp` + `Write\|Edit` | 源文件检查 |
| **0.8** | 文件类型+简单模式 | 匹配 `*Service.cpp` | 服务代码检查 |
| **0.7** | 需表达意图+文件类型 | 用户说"生成测试" + 匹配文件 | 单元测试生成 |
| **0.6** | 需明确关键词触发 | skill description 中有**明确触发词列表** | oh-ut-generator |
| **0.5** | 需表达意图（模糊） | 用户可能提及相关词汇，无明确触发词 | 头文件优化 |
| **0.4** | 需指定1个参数 | 需用户指定路径/名称 | 目录扫描 |
| **0.3** | 需指定1个参数+意图 | 需路径 + 明确请求 | 代码分析 |
| **0.2** | 需指定2+参数 | 需路径 + 产品名 + ... | 编译分析 |
| **0.1** | 需外部文档 | 需用户提供文档（PRD等） | 设计文档生成 |
| **0** | 主动调用 | 必须用户显式 `/skill-name` | skill创建 |

**0.5 vs 0.6 区分标准**（关键边界）：
```
检查 skill description 中是否有明确的触发关键词列表：
- 有明确列表（如 "generate.*test|生成.*测试|HWTEST_F"）→ 0.6
- 无明确列表，仅模糊描述（如 "用户请求优化"）→ 0.5

示例：
- oh-ut-generator: description 中有 "generate.*test|单元测试|HWTEST_F" → 0.6
- header-optimization: description 中仅 "optimize header|优化头文件" 无完整列表 → 0.5
```

**判定决策树**：
```
触发确定性判断：
├─ 能否仅凭文件类型触发？
│   ├─ 是 → 0.9-1.0（具体值取决于是否需要操作类型）
│   └─ 否 → 需要更多信息吗？
│       ├─ 不需要，检查是否有明确触发词列表
│       │   ├─ 有明确列表 → 0.6
│       │   └─ 无明确列表 → 0.5
│       ├─ 需要用户指定1个参数 → 0.3-0.4
│       ├─ 需要用户指定2+参数 → 0.1-0.2
│       └─ 必须显式调用 → 0
```

#### 结果确定性评分

| 分数 | 锚点 | 判断依据 | 典型案例 |
|------|------|---------|---------|
| **1.0** | 非对即错 | 语法检查、编译检查 | 语法分析器 |
| **0.9** | 格式化输出 | 只有一种正确输出 | 代码格式化 |
| **0.8** | 有明确阈值 | 覆盖率>75%即通过 | 测试覆盖率 |
| **0.7** | 有明确规则 | 规则明确但有边界情况 | 命名检查 |
| **0.6** | 多种合理结果 | 有2-3种合理输出 | 代码重构建议 |
| **0.5** | 需简单判断 | 输出供参考，需简单决策 | 日志覆盖报告 |
| **0.4** | 需人工决策 | 输出供参考，需专家决策 | 性能分析报告 |
| **0.3** | 需深度评估 | 需要多维度分析 | 安全漏洞评估 |
| **0.2** | 需专家级评估 | 需要安全专家判断 | 线程安全审查 |
| **0.1** | 需多轮迭代 | 输出需反复修订 | 架构设计文档 |

#### 强制程度评分

| 分数 | 锚点 | 关键词检测 | 典型案例 |
|------|------|-----------|---------|
| **1.0** | 绝对强制 | MUST/FORBIDDEN + 核心规则 + 违反有严重后果 | 安全规范（禁止硬编码密钥） |
| **0.9** | 强制 | MUST/FORBIDDEN + 核心规则 | #pragma once is FORBIDDEN |
| **0.8** | 较强 | MUST/FORBIDDEN + 部分规则 | 必须使用#ifndef guards |
| **0.7** | 中强 | MUST + 非核心规则 | 错误路径必须有LOGE |
| **0.6** | 推荐（强） | SHOULD/RECOMMENDED + 明确场景 | 应使用智能指针 |
| **0.5** | 推荐 | SHOULD/RECOMMENDED | 建议添加日志 |
| **0.4** | 建议 | "建议"、"参考" | 建议代码风格 |
| **0.3** | **纯格式化工具** | 无强制词 + 修改格式不改变语义 | #include排序、代码格式化 |
| **0.2** | 可选 | MAY/OPTIONAL | 可选功能 |
| **0.1** | 无强制 | 无任何强制词 + 非格式化工具 | 分析报告生成 |
| **0** | 完全可选 | 明确标注"可选" | 完全可选的辅助功能 |

**工具类 skill 评分特别说明**：
```
纯格式化工具（如 cpp-include-sorter）→ 固定 0.3
理由：
- 无强制规范要求（不同于编码规范）
- 修改仅影响格式，不影响语义
- 用户可完全跳过使用
- 但有一定价值（提高可读性），不应为 0

非格式化工具类（如分析报告生成）→ 0.1
```

**关键词检测代码**：
```python
def detect_enforcement_level(content, is_formatting_tool=False):
    has_forbidden = any(term in content for term in ["MUST", "FORBIDDEN", "NEVER", "禁止", "必须"])
    has_should = any(term in content for term in ["SHOULD", "RECOMMENDED", "建议", "推荐"])
    has_may = any(term in content for term in ["MAY", "OPTIONAL", "可选"])

    if has_forbidden and is_core_rule(content):
        return 0.9  # 强制
    elif has_forbidden:
        return 0.8  # 较强
    elif has_should:
        return 0.5  # 推荐
    elif is_formatting_tool:
        return 0.3  # 纯格式化工具
    elif has_may:
        return 0.2  # 可选
    else:
        return 0.1  # 无强制
```

#### 副作用可控评分

| 分数 | 锚点 | 操作类型 | 回滚能力 | 典型案例 |
|------|------|---------|---------|---------|
| **1.0** | 无风险 | 只读检查/输出报告 | N/A | 代码分析报告 |
| **0.9** | 极低风险 | 只读+生成文件 | 直接删除 | 生成测试文件 |
| **0.8** | 极低风险 | 有dry-run预览 | dry-run验证 | 代码格式化（有dry-run） |
| **0.7** | 低风险 | 格式化修改 | git可回滚 | #include排序 |
| **0.6** | 低风险 | 添加内容 | git可回滚 | 添加日志语句 |
| **0.5** | 中风险 | 修改文件内容 | git可回滚 | 代码重构 |
| **0.4** | 中风险 | 修改+需确认 | 需用户确认 | 批量替换 |
| **0.3** | 较高风险 | 修改多文件 | 需仔细回滚 | 大规模重构 |
| **0.2** | 高风险 | 删除内容 | 可能无法恢复 | 删除代码 |
| **0.1** | 极高风险 | 删除文件 | 需备份恢复 | 清理脚本 |
| **0** | 不可逆 | 不可逆操作 | 无法回滚 | 发布操作 |

### 3. 类别推断规则

类别由五维评分的特征分布自动推断，无需单独计算"置信度"：

| 类别 | 五维特征组合 | 典型推荐度 | Hook 倾向 |
|------|-------------|-----------|----------|
| **强制规范类** | 强制程度 ≥ 0.7 + 有明确规则 | 0.6-0.8 | 强烈建议 |
| **质量校验类** | 自动化 ≥ 0.7 + 触发明确 + 低风险 | 0.6-0.8 | 建议 |
| **触发不稳定类** | 推荐度 0.4-0.7 + 触发 < 0.5 | 0.4-0.6 | activation_assist |
| **上下文注入类** | 需会话开始时加载 | - | SessionStart |
| **一次性任务类** | 触发确定性 < 0.3 + 需用户参数 | < 0.4 | 不建议 |
| **深度分析类** | 自动化 < 0.3 + 需专家判断 | < 0.4 | 不建议 |

---

## 二、分析流程

### Step 1: 读取 SKILL.md 并提取关键信息

```yaml
提取项:
  - name: skill 名称
  - description: 触发条件描述
  - 强制词: ["MUST", "ALWAYS", "FORBIDDEN", "NEVER", "REQUIRED"]
  - 可执行脚本: scripts/ 目录下的文件
  - 触发关键词: description 中列出的触发短语
```

### Step 2: 判断 skill 类别

```
决策树：

有可执行脚本？
├─ 是 → 检查是否需要用户参数
│   ├─ 不需要 → Validation 或 Enforcement 类
│   └─ 需要 → Task/Command 类
└─ 否 → 检查内容类型
    ├─ 强制规范 → Enforcement 类
    ├─ 参考知识 → Reference 类
    └─ 生成内容 → Task/Command 类
```

### Step 3: 评估自动化可行性

**关键问题**：skill 的核心功能能否用脚本/命令自动执行？

参照"各维度量化评分规则"中的**自动化可行性评分**表进行评分。

### Step 4: 评估触发条件

**关键问题**：何时应该触发这个 skill？

参照"各维度量化评分规则"中的**触发确定性评分**表进行评分。

### Step 5: 评估强制程度

**关键词检测**：

```python
FORBIDDEN_TERMS = [
    "MUST", "ALWAYS", "REQUIRED", "MANDATORY",
    "FORBIDDEN", "NEVER", "PROHIBITED", "禁止", "必须"
]

RECOMMENDED_TERMS = [
    "SHOULD", "RECOMMENDED", "PREFER", "建议", "推荐"
]

OPTIONAL_TERMS = [
    "MAY", "OPTIONAL", "CAN", "可选"
]
```

参照"各维度量化评分规则"中的**强制程度评分**表进行评分。

### Step 6: 评估副作用风险

参照"各维度量化评分规则"中的**副作用可控评分**表进行评分。

### Step 7: 输出判定报告
根据五维评分，按照第七节模板输出报告。

---

## 三、判定信号清单

### ✅ 适合生成 Hook 的信号

**自动化信号**：
- [ ] 有可执行的 Python/Bash 脚本
- [ ] 脚本接受文件路径作为参数
- [ ] 脚本有 `--in-place` 或类似原地修改选项
- [ ] 规则可以用正则表达式描述
- [ ] **脚本适配性**：
  - 脚本读取 stdin JSON → 可直接作为 Hook 使用
  - 脚本需要目录参数 → 在 command 中传递参数（如 `python script.py .`）
  - 脚本需要文件路径参数 → 需编写包装脚本读取 stdin

**强制规范信号**：
- [ ] 使用 "MUST"、"FORBIDDEN" 等强制词
- [ ] 描述中有明确的 "always"、"never" 要求
- [ ] 有明确的错误/正确代码示例对比

**触发确定信号**：
- [ ] 基于文件类型触发（*.h, *.cpp）
- [ ] 基于工具类型触发（Write, Edit）
- [ ] 基于内容模式触发（特定代码模式）

**低风险信号**：
- [ ] 只读检查，不修改文件
- [ ] 修改可通过 git 轻松回滚
- [ ] 有 `--dry-run` 预览模式

### ❌ 不适合生成 Hook 的信号

**需要用户输入**：
- [ ] 需要指定文件/目录路径
- [ ] 需要指定产品名、版本号等参数
- [ ] 需要用户提供外部文档（如 PRD）

**需要语义理解**：
- [ ] 需要理解业务逻辑
- [ ] 需要判断代码意图
- [ ] 需要多轮分析才能得出结论

**专家级判断**：
- [ ] 涉及安全漏洞评估
- [ ] 涉及多线程/并发分析
- [ ] 涉及架构设计评估

**主动调用型**：
- [ ] 描述中明确 "Use when user asks to..."
- [ ] 功能是生成内容而非检查内容
- [ ] 输出结果需要人工决策

---

## 四、Hook 类型选择指南

### Event 选择优先级

```
1. PostToolUse（首选）
   - 适用：验证写入内容、自动格式化
   - 优点：不干扰用户操作流程
   - 示例：代码格式化、语法检查、include 排序

2. PreToolUse（次选）
   - 适用：阻止不合规操作、提前警告
   - 缺点：可能打断用户思路
   - 示例：危险文件修改拦截、路径规范检查

3. UserPromptSubmit（慎用）
   - 适用：激活触发不稳定的 skill
   - 缺点：增加响应延迟
   - 示例：Skill 激活辅助、上下文提示

4. SessionStart（特殊场景）
   - 适用：上下文注入类 skill
   - 缺点：每次会话只执行一次
   - 示例：环境检查、项目规范加载

5. AgentStart（Agent 相关）
   - 适用：Agent 初始化、状态记录
   - 示例：创建工作目录、记录启动状态

6. AgentComplete（Agent 相关）
   - 适用：Agent 结果处理、资源清理
   - 示例：结果总结、状态更新、临时文件清理
```

### Type 选择优先级

```
1. command（首选）
   - 适用：有可执行脚本的功能
   - 优点：确定性高、可测试

2. prompt（次选）
   - 适用：需要 Claude 判断的场景
   - 缺点：依赖模型能力，可能不稳定
```

### Matcher 选择指南

| 场景 | Matcher | Glob 示例 |
|------|---------|----------|
| 头文件操作 | Write\|Edit | *.h, *.hpp |
| 源文件操作 | Write\|Edit | *.cpp, *.cc |
| 测试文件 | Write\|Edit | *test*.cpp, *Test*.cpp |
| 任意文件修改 | Write\|Edit | * |
| Shell 命令 | Bash | - |
| 所有工具 | .* | - |

### Hook Command 配置最佳实践

#### 模式 1: 读取 Stdin JSON（推荐）

Hook 从 stdin 接收 JSON 输入，脚本自行解析文件路径：

```json
{"hooks": {"PostToolUse": [{"matcher": "Write|Edit", "hooks": [{"type": "command", "command": "bash ./.claude/hooks/myskill/scripts/check.sh"}]}]}}
```

```bash
#!/bin/bash
INPUT=$(cat)
FILEPATH=$(echo "$INPUT" | jq -r '.tool_params.file_path // ""')
# 处理 FILEPATH...
```

#### 模式 2: 传递目录参数

独立脚本不接受 stdin，需要传递目录参数：

```json
{"hooks": {"PostToolUse": [{"matcher": "Write|Edit", "hooks": [{"type": "command", "command": "python ./.claude/skills/myskill/script.py ."}]}]}}
```

**注意**:
- 脚本会扫描整个目录，可能处理不必要的文件
- 适用于设计为批量处理或目录操作的脚本
- 考虑性能影响

#### 模式 3: 编写包装脚本

为不接受 stdin 的独立脚本编写包装层：

```json
{"hooks": {"PostToolUse": [{"matcher": "Write|Edit", "hooks": [{"type": "command", "command": "bash ./.claude/hooks/myskill/scripts/wrapper.sh"}]}]}}
```

```bash
#!/bin/bash
# wrapper.sh - 读取 stdin 并调用原始脚本
INPUT=$(cat)
FILEPATH=$(echo "$INPUT" | jq -r '.tool_params.file_path // ""')
python ./.claude/skills/myskill/script.py "$FILEPATH"
```

---

## 五、案例分析

### 案例 A：cpp-include-sorter

**分析过程**：
1. ✅ 有可执行脚本 `sort_includes.py`
2. ✅ 脚本接受文件路径参数
3. ✅ 有 `--dry-run` 预览模式
4. ⚠️ 规则可能不适用于所有项目
5. ✅ 修改可 git 回滚

**五维评分**：
| 维度 | 分数 | 依据 | **量化依据** |
|------|------|------|-------------|
| 自动化可行性 | 1.0 | 有脚本 + 规则100%明确 + 有 dry-run | **有脚本** |
| 触发确定性 | 0.9 | 基于 *.h/*.cpp 文件类型 + Write\|Edit | **纯文件类型** |
| 结果确定性 | 0.9 | 格式化输出，结果确定 | **输出唯一** |
| 强制程度 | 0.3 | 非强制，纯格式化工具 | **MUST=0, 纯格式化** |
| 副作用可控 | 0.8 | 有 dry-run，git 可回滚 | **dry-run可用** |

**计算**：`1.0×0.3 + 0.9×0.2 + 0.9×0.2 + 0.3×0.2 + 0.8×0.1 = 0.30 + 0.18 + 0.18 + 0.06 + 0.08 = 0.80`

**总分**：0.80 → **full**（规则4：触发确定性=0.9 >= 0.5，推荐度=0.80 >= 0.7）

### 案例 B：compile-analysis

**分析过程**：
1. ✅ 有可执行脚本
2. ❌ 必须用户指定源文件路径
3. ❌ 必须用户指定产品名
4. ❌ 输出报告供人工决策
5. ❌ 触发条件是用户主动请求

**五维评分**：
| 维度 | 分数 | 依据 | **量化依据** |
|------|------|------|-------------|
| 自动化可行性 | 0.8 | 有脚本，规则明确 | **有脚本** |
| 触发确定性 | 0.2 | 需用户指定路径 + 产品名 | **需参数=2** |
| 结果确定性 | 0.5 | 输出报告供人工决策 | **输出报告** |
| 强制程度 | 0.1 | 分析工具，非强制 | **MUST=0** |
| 副作用可控 | 0.9 | 只读检查 | **只读** |

**计算**：`0.8×0.3 + 0.2×0.2 + 0.5×0.2 + 0.1×0.2 + 0.9×0.1 = 0.24 + 0.04 + 0.10 + 0.02 + 0.09 = 0.49`

**判定路径**：
- 触发确定性 = 0.2 < 0.5
- 推荐度 = 0.49 >= 0.4
- → **activation_assist**（规则3：0 < 触发确定性 < 0.5，推荐度 >= 0.4）

### 案例 C：openharmony-cpp

**分析过程**：
1. ⚠️ 无可执行脚本，但有明确规则
2. ✅ 有 FORBIDDEN 词汇（#pragma once is FORBIDDEN）
3. ✅ 部分规则可用正则检测（约60%）
4. ❌ 部分规则需要语义判断
5. ✅ 检查操作无副作用

**五维评分**：
| 维度 | 分数 | 依据 | **量化依据** |
|------|------|------|-------------|
| 自动化可行性 | 0.6 | 无脚本但>50%规则可正则检测 | **可检测占比≈60%** |
| 触发确定性 | 0.8 | 基于 *.h/*.cpp 文件类型 | **纯文件类型** |
| 结果确定性 | 0.7 | 部分规则明确，部分需判断 | **输出多选** |
| 强制程度 | 0.9 | 有 FORBIDDEN，核心规则 | **FORBIDDEN=1** |
| 副作用可控 | 1.0 | 只读检查 | **只读** |

**计算**：`0.6×0.3 + 0.8×0.2 + 0.7×0.2 + 0.9×0.2 + 1.0×0.1 = 0.18 + 0.16 + 0.14 + 0.18 + 0.10 = 0.76`

**判定路径**：
- 触发确定性 = 0.8 >= 0.5
- 推荐度 = 0.76 >= 0.7
- → **full**（规则4：触发确定性 >= 0.5，推荐度 >= 0.7）

### 案例D： header-optimization

**五维评分**：
| 维度 | 分数 | 依据 | **量化依据** |
|------|------|------|-------------|
| 自动化可行性 | 0.5 | 无脚本，部分规则可检测 | **可检测占比≈50%（前向声明、include移除）** |
| 触发确定性 | 0.5 | 需用户表达优化意图 | **无明确触发词列表，模糊意图** |
| 结果确定性 | 0.6 | 多种合理重构方案 | **输出多选** |
| 强制程度 | 0.5 | 推荐级别 | **SHOULD=1（应该优化）** |
| 副作用可控 | 0.6 | 修改文件但可git回滚 | **修改文件** |
`
**计算**： `0.5×0.3 + 0.5×0.2 + 0.6×0.2 + 0.5×0.2 + 0.6×0.1 = 0.53`

**判定路径**
- 触发确定性 = 0.5 >= 0.5
 推荐度 = 0.53 < 0.7
- → **partial**（规则5：触发确定性 >= 0.5，0.4 < 推荐度 < 0.7）

---

## 六、快速决策流程图

> **注意**：本流程图是七步法的**简化预筛选工具**，用于快速判断。最终判定仍需完成完整的五维评分计算。

```
                    开始分析 Skill
                          │
                          ▼
            ┌─────────────────────────┐
            │ Q1: 有可执行脚本？        │
            └─────────────────────────┘
                          │
              ┌───────────┴───────────┐
              │                       │
             是                       否
              │                       │
              ▼                       ▼
    ┌─────────────────────┐  ┌─────────────────────────┐
    │ Q2: 需要用户参数？    │  │ Q3: 有强制规范？          │
    │ （路径/名称/文档等）  │  │ （MUST/FORBIDDEN）       │
    └─────────────────────┘  └─────────────────────────┘
              │                         │
        ┌─────┴─────┐             ┌─────┴─────┐
        │           │             │           │
       是           否            是           否
        │           │             │           │
        ▼           │             ▼           ▼
  ┌───────────┐     │          partial      none
  │Q2.1:参数数│     │        (prompt hook) (纯参考知识)
  │量？       │     │
  └───────────┘     │
        │           │
   ┌────┴────┐      │
   │         │      │
  2+个      1个     │
   │         │      │
   ▼         │      │
  none       │      │
   │         │      │
   │     ┌───┘      │
   │     │          │
   └─────┴──────────┘
              │
              ▼
            ┌─────────────────────────┐
            │ Q4: 触发条件明确？        │
            │ （文件类型/操作类型）     │
            └─────────────────────────┘
                          │
              ┌───────────┴───────────┐
              │                       │
             是                       否
              │                       │
              │                       ▼
              │              ┌─────────────────────┐
              │              │ 触发确定性 < 0.5？    │
              │              │ （触发不稳定类）      │
              │              └─────────────────────┘
              │                    │
              │            ┌───────┴───────┐
              │            │               │
              │           是               否
              │            │               │
              │            ▼               ▼
              │    activation_assist      none
              │
              ▼
            ┌─────────────────────────┐
            │ Q5: 副作用风险？          │
            └─────────────────────────┘
                          │
              ┌───────────┼───────────┐
              │           │           │
           低风险       中风险      高风险
              │           │           │
              ▼           ▼           ▼
           继续       partial      none
                    (需确认)    (不可逆操作)
              │
              ▼
    ┌─────────────────────────────────────┐
    │ 计算五维评分（核心判定）              │
    │                                     │
    │ 推荐度 = (自动化×0.3) + (触发×0.2)   │
    │         + (结果×0.2) + (强制×0.2)   │
    │         + (副作用×0.1)              │
    │                                     │
    │ ┌─────────────────────────────────┐ │
    │ │ 推荐度 ≥ 0.7  → full            │ │
    │ │ 推荐度 0.4-0.7 → partial        │ │
    │ │ 推荐度 < 0.4  → none            │ │
    │ │ 推荐度 0.4-0.7 且 触发<0.5      │ │
    │ │   → activation_assist          │ │
    │ └─────────────────────────────────┘ │
    └─────────────────────────────────────┘
```

### Q2.1 参数数量判定细则

| 参数数量 | 判定 | 理由 | 典型案例 |
|---------|------|------|---------|
| 0 个 | 继续 Q4 | 无参数依赖，触发较稳定 | cpp-include-sorter |
| 1 个 | 继续 Q4 | 单参数可能导致触发不稳定，走 activation_assist 路径 | code-checker（路径） |
| 2+ 个 | none | 复杂度太高，不适合自动化 | compile-analysis（路径+产品名） |

### 流程图与七步法对应关系

| 流程图问题 | 对应七步法步骤 | 说明 |
|-----------|--------------|------|
| Q1: 有可执行脚本？ | Step 2 | 类别判断的第一分支 |
| Q2: 需要用户参数？ | Step 2 + Step 4 | 判断是否 Task/Command 类 |
| Q2.1: 参数数量？ | Step 4 | 细分参数复杂度；1个参数可能走 activation_assist |
| Q3: 有强制规范？ | Step 5 | 评估强制程度（无脚本分支） |
| Q4: 触发条件明确？ | Step 4 | 评估触发确定性；否分支可产出 activation_assist |
| Q5: 副作用风险？ | Step 6 | 评估副作用可控性；低/中/高三档 |
| 五维评分计算 | Step 1-6 综合 | 最终判定的核心依据 |

---

## 七、输出模板

完成七步分析后，使用以下**统一模板**输出报告：

```markdown
# Skill Hook 分析报告：{skill-name}

## 基本信息

| 属性 | 值 |
|------|-----|
| **名称** | {name} |
| **类别** | {category（由五维特征推断）} |

## 五维评分（必须包含量化依据）

| 维度 | 分数 | 依据 | **量化依据** |
|------|------|------|-------------|
| 自动化可行性 | X.X | {文字依据} | **{可检测规则占比 / 有无脚本}** |
| 触发确定性 | X.X | {文字依据} | **{触发词列表数量 / 需参数数量}** |
| 结果确定性 | X.X | {文字依据} | **{输出类型：唯一/多选/报告}** |
| 强制程度 | X.X | {文字依据} | **{关键词统计：MUST=X, SHOULD=Y}** |
| 副作用可控 | X.X | {文字依据} | **{操作类型：只读/修改/dry-run}** |
| **总分（推荐度）** | **X.XX** | 计算过程（必须展示） | - |

**量化依据填写规范**：
- 自动化可行性：填写"可检测规则占比=X%"或"有脚本"或"无脚本"
- 触发确定性：填写"触发词数量=X"或"需参数数量=X"或"纯文件类型"
- 结果确定性：填写"输出唯一"或"输出多选"或"输出报告"
- 强制程度：填写"MUST=X, SHOULD=Y, FORBIDDEN=Z"等关键词统计
- 副作用可控：填写"只读"或"修改文件"或"dry-run可用"

## Hook 推荐

| 属性 | 值 |
|------|-----|
| **推荐级别** | {full/partial/none/activation_assist} |
| **核心理由** | {一句话说明} |
| **判定路径** | 规则X：{触发确定性条件}，{推荐度条件} |

## 建议 Hook 配置

```yaml
hooks:
  - event: {PreToolUse|PostToolUse|UserPromptSubmit|SessionStart}
    matcher: "{工具匹配模式}"
    glob: "{文件匹配模式}"
    type: {command|prompt}
    command: "{可执行命令（如适用）}"
    prompt: "{提示词（如适用）}"
    purpose: "{用途说明}"
```

## 不适合 Hook 的内容

| 内容 | 原因 |
|------|------|
| {内容1} | {具体原因} |
| {内容2} | {具体原因} |

## 分析结论

{总结性描述，包括：
- 该 skill 的核心价值
- Hook 化的主要收益
- 潜在风险或限制
- 使用建议}
```

**输出模板示例**（cpp-include-sorter）：
```markdown
## 五维评分（必须包含量化依据）

| 维度 | 分数 | 依据 | **量化依据** |
|------|------|------|-------------|
| 自动化可行性 | 1.0 | 有脚本 + 规则100%明确 + 有 dry-run | **有脚本(sort_includes.py)** |
| 触发确定性 | 0.9 | 基于 *.h/*.cpp 文件类型 + Write\|Edit | **纯文件类型, 无参数** |
| 结果确定性 | 0.9 | 格式化输出，结果唯一确定 | **输出唯一** |
| 强制程度 | 0.3 | 非强制，格式化工具 | **MUST=0, SHOULD=0, 纯格式化工具** |
| 副作用可控 | 0.8 | 有 dry-run 预览，git 可回滚 | **dry-run可用** |
| **总分（推荐度）** | **0.78** | 1.0×0.3 + 0.9×0.2 + 0.9×0.2 + 0.3×0.2 + 0.8×0.1 | - |

## Hook 推荐

| 属性 | 值 |
|------|-----|
| **推荐级别** | **full** |
| **核心理由** | 有可执行脚本+dry-run+规则明确，完全适合自动化 |
| **判定路径** | 规则4：触发确定性=0.9 >= 0.5，推荐度=0.78 >= 0.7 |
```

---

## 八、结构化数据格式（可选）

如需将分析结果存储为机器可读格式，使用以下 YAML 结构：

```yaml
skill_analysis:
  name: <skill-name>
  category: <由五维特征推断的类别>

  five_dimension_scores:
    automation_feasibility:
      score: <0-1>
      evidence: <依据>
    trigger_certainty:
      score: <0-1>
      evidence: <依据>
    result_certainty:
      score: <0-1>
      evidence: <依据>
    enforcement_level:
      score: <0-1>
      evidence: <依据>
    side_effect_control:
      score: <0-1>
      evidence: <依据>
    total: <计算总分>
    calculation: "<展示计算过程>"

  hook_recommendation: <full|partial|none|activation_assist>
  rationale: <一句话核心理由>

  proposed_hooks:
    - event: <PreToolUse|PostToolUse|UserPromptSubmit|SessionStart>
      matcher: <工具匹配模式>
      glob: <文件匹配模式>
      type: <command|prompt>
      command: <命令（如适用）>
      prompt: <提示词（如适用）>
      purpose: <用途说明>
      priority: <high|medium|low>

  not_hooked:
    - content: <不适合 hook 的内容>
      reason: <原因>
```

---

## 九、activation_assist 特殊处理

当推荐级别为 **activation_assist** 时，生成的是**辅助激活 Hook**，而非功能性 Hook。这类 Hook 的目标是提升 skill 的触发可靠性，而非直接执行 skill 功能。

### 9.1 activation_assist 适用场景

| 条件 | 触发确定性 | 推荐度 | 典型案例 |
|------|-----------|--------|---------|
| **有价值但触发不稳定** | < 0.5 | >= 0.4 | 编译分析、测试生成 |
| **需表达意图** | 0.3-0.5 | 0.4-0.6 | 头文件优化 |
| **部分触发词明确** | 0.4-0.5 | 0.5-0.7 | 性能分析 |

### 9.2 两种实现模式

#### 模式 A：Forced Eval（推荐，无外部依赖）

**原理**：通过 UserPromptSubmit Hook 注入强制评估指令，让 Claude 在每次响应用户请求前评估目标 skill 的相关性。

**优势**：
- 无需外部 API 调用
- 无额外延迟
- 实现简单
- 成本为零

**限制**：
- 依赖 Claude 自身的判断能力
- 可能有误判

**配置模板**：
```json
{
  "hooks": {
    "UserPromptSubmit": [
      {
        "hooks": [
          {
            "type": "prompt",
            "priority": "medium",
            "prompt": "ACTIVATION CHECK: Before responding, evaluate if \"{skill-name}\" is relevant:\n\nSkill Purpose: {description}\nTrigger Keywords: {keywords}\nCurrent Task: {context}\n\nIf relevant, activate with \"/{skill-name}\" before implementation."
          }
        ]
      }
    ]
  }
}
```

#### 模式 B：LLM Eval（更精确，需 API Key）

**原理**：使用轻量级 LLM（如 Claude Haiku）进行预评估，根据用户输入和 skill 描述判断是否应激活。

**优势**：
- 更精确的判断
- 可调整阈值
- 可记录评估日志

**限制**：
- 需要 ANTHROPIC_API_KEY
- 每次请求增加约 100-300ms 延迟
- 每次请求约 $0.0004 成本

**脚本模板位置**：
```
templates/activation_eval.sh.template
```

**模板核心逻辑**：
```bash
#!/bin/bash
# Usage: activation_eval.sh <skill-name> <skill-description>
# Environment: ANTHROPIC_API_KEY must be set

SKILL_NAME="${1:-}"
SKILL_DESCRIPTION="${2:-}"
USER_PROMPT=$(cat)  # 从 stdin 读取用户输入

# 调用 Claude Haiku API 评估相关性
RESPONSE=$(curl -s https://api.anthropic.com/v1/messages \
    -H "x-api-key: $ANTHROPIC_API_KEY" \
    -d "{
        \"model\": \"claude-3-haiku-20240307\",
        \"max_tokens\": 100,
        \"messages\": [{
            \"role\": \"user\",
            \"content\": \"Should '$SKILL_NAME' be activated?\\nSkill: $SKILL_DESCRIPTION\\nUser: $USER_PROMPT\\nAnswer YES or NO:\"
        }]
    }")

# 如返回 YES，输出激活建议
if echo "$RESPONSE" | grep -qi "YES"; then
    echo "=== SKILL ACTIVATION RECOMMENDED ==="
    echo "Action: Activate with '/${SKILL_NAME}'"
fi
```

**完整模板**：参见 `templates/activation_eval.sh.template`

**配置模板**：
```json
{
  "hooks": {
    "UserPromptSubmit": [
      {
        "hooks": [
          {
            "type": "command",
            "priority": "low",
            "command": "bash ./.claude/hooks/{skill-name}-hooks/scripts/activation_eval.sh \"{skill-name}\" \"{description}\""
          }
        ]
      }
    ]
  }
}
```

### 9.3 模式选择决策树

```
activation_assist 判定后
    │
    ├─ skill 数量 < 10？
    │   ├─ 是 → Forced Eval（模式 A）
    │   └─ 否 → 继续判断
    │
    ├─ 有 ANTHROPIC_API_KEY？
    │   ├─ 是 → LLM Eval（模式 B）
    │   └─ 否 → Forced Eval（模式 A）
    │
    └─ 对触发准确率要求极高？
        ├─ 是 → LLM Eval（模式 B）
        └─ 否 → Forced Eval（模式 A）
```

### 9.4 activation_assist 输出格式

当推荐级别为 activation_assist 时，分析报告应包含额外章节：

```markdown
## 辅助激活策略

| 属性 | 值 |
|------|-----|
| **推荐模式** | {Forced Eval / LLM Eval} |
| **模式理由** | {选择该模式的原因} |
| **Event** | UserPromptSubmit |
| **预计延迟** | {约 50-100ms / 约 200-400ms} |
| **外部依赖** | {无 / 需 ANTHROPIC_API_KEY} |

### 激活评估提示词

```
ACTIVATION CHECK: Before responding, evaluate if "{skill-name}" is relevant:

Skill Purpose: {skill-description}
Trigger Keywords: {keyword-list}
Current Context: {user-input-summary}

Decision: YES / NO
- If YES: Activate with "/{skill-name}" before implementation
- If NO: Proceed with normal response
```

### 预期效果

- **提升触发率**：从当前约 {X}% 提升至约 {Y}%
- **副作用**：每次请求增加约 {Z}ms 延迟
- **禁用方式**：从 settings.json 删除对应的 UserPromptSubmit hook
```

### 9.5 activation_assist 的 YAML 结构

```yaml
skill_analysis:
  # ... 基础字段 ...

  hook_recommendation: activation_assist
  rationale: 触发不稳定但有价值，需要辅助激活

  activation_assist_config:
    mode: forced_eval  # 或 llm_eval
    reason: 无外部依赖，实现简单
    event: UserPromptSubmit
    estimated_latency_ms: 50
    external_dependencies: []

  activation_prompt_template: |
    ACTIVATION CHECK: Before responding, evaluate if "{skill_name}" is relevant:
    - Skill Purpose: {skill_description}
    - Trigger Keywords: {trigger_keywords}
    - Current Task: {user_context}

    Decision: YES/NO
    - If YES: Activate with "/{skill_name}" before implementation
    - If NO: Proceed with normal response

  expected_improvement:
    current_trigger_rate: 0.30  # 30%
    projected_trigger_rate: 0.70  # 70%
    latency_impact_ms: 50
```

### 9.6 模板文件引用

生成 activation_assist 类型 Hook 时，使用以下模板文件：

| 模板文件 | 用途 | 使用场景 |
|---------|------|---------|
| `templates/activation_eval.sh.template` | LLM Eval 模式脚本 | 模式 B：需 API Key |

**模板使用流程**：

1. **复制模板到目标目录**：
   ```bash
   cp templates/activation_eval.sh.template .claude/hooks/{skill-name}-hooks/scripts/activation_eval.sh
   ```

2. **替换占位符**：
   - `{skill-name}` → 目标 skill 名称
   - `{description}` → skill 描述

3. **配置 settings-patch.json**：
   ```json
   {
     "hooks": {
       "UserPromptSubmit": [{
         "hooks": [{
           "type": "command",
           "command": "bash ./.claude/hooks/{skill-name}-hooks/scripts/activation_eval.sh \"{skill-name}\" \"{description}\""
         }]
       }]
     }
   }
   ```

**模板目录结构**：
```
hook-from-skill/
├── templates/
│   └── activation_eval.sh.template   # LLM Eval 脚本模板
├── scripts/
│   └── merge_settings.py             # 配置合并工具
└── references/
    └── skill-hook-analysis-methodology.md
```

## 十一、注意事项

1. **保守原则**：宁可少生成，不可生成错误的 hook
2. **用户优先**：任何 hook 都应该有开关让用户禁用
3. **渐进部署**：新 hook 先设为低优先级，验证后再提升
4. **定期审视**：hook 配置应随 skill 更新而重新评估
5. **文档同步**：生成 hook 后应更新 skill 文档说明其自动化行为
6. **量化优先**：所有评分必须参照量化规则表，**必须填写量化依据列**
7. **计算验证**：输出总分前必须验证计算过程正确
8. **边界明确**：activation_assist 判定使用严格小于 `< 0.5`，0.5 本身走 partial
9. **工具类评分**：纯格式化工具强制程度固定为 0.3，非格式化工具类为 0.1
10. **触发词检查**：触发确定性 0.5 vs 0.6 的区分必须检查 skill description 中是否有明确触发词列表

---

## 十二、版本更新日志

### v1.4 (2026-03-16)

**修复问题**：
1. 修复快速决策流程图中 Q2 分支的逻辑缺陷
   - 原问题：Q2 "需要用户参数？→ 是" 直接指向 `none`，与实际判定不符
   - 典型案例：code-checker 需要 1 个参数（路径），但推荐级别是 `activation_assist` 而非 `none`
2. 新增 Q2.1 细分节点，按参数数量区分：
   - 0 个参数 → 继续 Q4（触发较稳定）
   - 1 个参数 → 继续 Q4（可能走 activation_assist 路径）
   - 2+ 个参数 → none（复杂度太高）

**新增内容**：
- 新增 "Q2.1 参数数量判定细则" 表格，明确各参数数量的判定逻辑和典型案例
- 更新 "流程图与七步法对应关系" 表格，增加 Q2.1 和 Q4 的详细说明

**改进效果**：
- 流程图与五维评分判定逻辑保持一致
- 避免将有价值的单参数 skill（如 code-checker）误判为 none

### v1.3 (2026-03-14)

**新增功能**：
1. 新增第九章"activation_assist 特殊处理"，详细说明触发不稳定类 skill 的 Hook 生成方案
2. 新增两种实现模式：
   - 模式 A：Forced Eval（推荐，无外部依赖）
   - 模式 B：LLM Eval（更精确，需 API Key）
3. 新增 activation_assist 专用输出格式和 YAML 结构

**改进效果**：
- 明确 activation_assist 与 full/partial 的区别
- 提供模式选择决策树，便于根据场景选择合适方案
- 添加预期效果评估（触发率提升、延迟影响）

### v1.2 (2026-03-12)

**修复问题**：
1. 明确每个判定规则的**完整生效范围**，避免优先级顺序带来的隐含条件歧义
2. 规则4的生效条件改为"触发确定性 >= 0.5 且 推荐度 >= 0.7"
3. 规则5的生效条件改为"触发确定性 >= 0.5 且 0.4 <= 推荐度 < 0.7"
4. 新增**判定矩阵**表格，完整覆盖所有触发确定性和推荐度组合
5. 判定路径格式统一为"规则X：{触发确定性条件}，{推荐度条件}"
6. 删除案例C的过时注释（原partial判定已不符合新规则）

**改进效果**：
- 消除规则3和规则4条件重叠造成的歧义
- 明确"触发不稳定优先于高分"的设计原则
- 判定路径更易理解和追溯

### v1.1 (2026-03-12)

**修复问题**：
1. 统一 activation_assist 判定阈值为 `< 0.5`（严格小于）
2. 增加触发确定性 0.6 锚点，区分"有明确触发词列表"和"模糊意图"
3. 增加纯格式化工具的强制程度评分标准（固定 0.3）
4. 增加自动化可行性的量化计算方法（可检测规则占比）
5. 输出模板增加"量化依据"列，强制填写
6. 案例分析更新为符合新规则的示例

**改进效果**：
- 消除 0.4 vs 0.5 边界的判定歧义
- 明确工具类 skill 的评分标准
- 提高评分可重复性和一致性
