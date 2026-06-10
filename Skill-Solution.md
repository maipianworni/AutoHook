# Skill 共性问题解决方案：Meta-Skill 驱动的系统化治理

> **版本**：v1.0
> **日期**：2026-02-28
> **团队**：OpenClaw / Agentic OS

---

## 一、背景与问题定义

### 1.1 现状概述

在 OpenHarmony 生态中，`openharmony-skills` 为 AI 助手提供了结构化的代码审查指导能力。然而，随着 skill 数量增长和应用场景复杂化，一系列**共性痛点**逐渐显现，制约了 skill 体系的实际效果和规模化落地。

### 1.2 七大共性问题

#### 问题一：触发率低

Skill 的触发条件苛刻，需要用户 prompt 与 skill 的 `description` 高度匹配才能生效。实测数据显示：

| 触发方式 | 触发成功率 | 说明 |
|---------|-----------|------|
| Prompt Hooks | ~55% | 依赖自然语言匹配，容易遗漏 |
| Command Hooks | ~100% | 显式命令触发，但用户体验差 |

**核心矛盾**：自然语言触发的灵活性与可靠性之间存在根本性冲突。部分 skill 甚至无法通过 prompt 直接触发，导致 agent 无法利用 skill 能力执行更精确的任务。

#### 问题二：Skill 质量参差不齐

- 缺乏统一的质量标准和验证机制
- 不同开发者编写的 skill 在结构、粒度、指令清晰度上差异巨大
- 没有准入门槛和质量基线，导致低质量 skill 拉低整体效果

#### 问题三：Skill 间缺乏协调

- 多个 skill 同时存在时，可能产生**指令冲突**或**优先级混乱**
- 缺乏统一的调度机制来决定哪些 skill 应被激活、以何种顺序执行

#### 问题四：效果难以度量

- 没有系统性的评测闭环
- 无法回答"某个 skill 到底有没有用"这一关键问题
- 缺乏量化指标支撑决策

#### 问题五：Skill 可维护性差

- 当 API 更新、平台规范变化时，缺乏系统性更新机制
- Skill 容易腐化，长期不维护后与实际环境脱节
- 依赖人工排查，成本高且易遗漏

#### 问题六：Skill 缺乏可组合性

- 当前 skill 单独触发、独立执行，难以协同
- 无法将多个 skill 编排为一个完整的工作流
- 面对复杂任务时，用户需要手动逐一触发相关 skill

#### 问题七：Skill 的可观测性差

- 触发了什么 skill、执行效果如何，缺乏追踪手段
- 无法回溯问题，难以做归因分析
- 对 skill 体系的运行状态缺乏全局视野

### 1.3 问题全景总结

七大问题并非孤立存在，而是相互关联、相互放大：

```
触发率低 ──→ 效果难以度量 ──→ 质量无法保障
    ↑                              ↓
可观测性差 ←── 缺乏协调 ←── 可维护性差
                  ↑
            缺乏可组合性
```

这些问题的根源在于：**skill 体系缺乏一个系统性的治理层**。单独优化某个 skill 无法从根本上解决问题，需要一种全局性的方案。

---

## 二、总体思路——Meta-Skill 驱动的系统化方案

### 2.1 核心理念

> **不是一个个修 skill，而是用 meta-skill 来系统性地解决 skill 的共性问题。**

Meta-skill 是一种"管理 skill 的 skill"——它不直接完成业务任务，而是负责 skill 的组织、调度、评估和维护。通过引入 meta-skill 层，我们将 skill 治理从"人工逐一处理"升级为"自动化系统性治理"。

### 2.2 三大方向全局关系

```mermaid
graph TB
    MS[Meta-Skill 治理层]

    MS --> D1[方向一<br/>Skill-tree 路由]
    MS --> D2[方向二<br/>Auto-hook 自动化]
    MS --> D3[方向三<br/>自动化评估机制]

    D1 -->|解决| P1[触发率低]
    D1 -->|解决| P3[缺乏协调]
    D1 -->|解决| P6[缺乏可组合性]

    D2 -->|解决| P1_2[触发率低]
    D2 -->|解决| P5[可维护性差]

    D3 -->|解决| P2[质量参差不齐]
    D3 -->|解决| P4[效果难以度量]
    D3 -->|解决| P7[可观测性差]

    D3 -.->|反哺优化| D1
    D3 -.->|反哺优化| D2

    style MS fill:#4A90D9,color:#fff
    style D1 fill:#7BC67E,color:#fff
    style D2 fill:#F5A623,color:#fff
    style D3 fill:#D0021B,color:#fff
```

三大方向各自侧重不同的问题域，同时通过评估机制形成闭环，持续优化整个体系。

---

## 三、方向一：Skill-tree 路由

### 3.1 方案原理

Meta-skill（`skill-tree-expander`）将目标 skill **转化为 skill-tree**：

- 将 skill 中的各功能模块拆解为**叶节点**（子 skill）
- 通过**递归路由**逐步匹配用户意图
- 最终精确触发相关的子 skill

```mermaid
graph TD
    User[用户 Prompt] --> CLAUDE[CLAUDE.md 入口]
    CLAUDE -->|强制读取| ROOT[ROOT.md]
    ROOT -->|递归路由| R1[ROUTER.md - L1]
    R1 --> R2[ROUTER.md - L2]
    R2 --> S1[子 Skill A]
    R2 --> S2[子 Skill B]
    R1 --> R3[ROUTER.md - L3]
    R3 --> S3[子 Skill C]

    style User fill:#4A90D9,color:#fff
    style CLAUDE fill:#F5A623,color:#fff
    style ROOT fill:#7BC67E,color:#fff
```

### 3.2 核心组件

| 组件 | 职责 | 说明 |
|------|------|------|
| **CLAUDE.md** | 入口 | 在根目录生成，保证用户输入 prompt 后**强制读取** skill-tree 的 ROOT.md |
| **ROOT.md** | 路由起点 | 根据用户的**历史对话**和输入 prompt，启动递归路由 |
| **ROUTER.md** | 路由节点 | 负责定位**下一跳路由**，逐层缩小范围直至找到目标 skill |

工作流程：

```
用户输入 prompt
  → CLAUDE.md 强制加载 ROOT.md
    → ROOT.md 分析意图，选择路由方向
      → ROUTER.md 逐层路由
        → 命中目标子 skill，执行任务
```

### 3.3 已验证的测试结果

**测试环境**：
- 测试工程：`HarmonyOS_Samples/AVCodecVideo`
- 测试工具：Claude Code
- 模型：GLM-5
- 目标 skill：`openharmony-security-review`

**核心对比数据**：

| Prompt | 无 Skill-tree | 有 Skill-tree |
|--------|:------------:|:------------:|
| 审查安全漏洞 | ✅ 触发 | ✅ 触发 |
| 检查并发安全 | ❌ 未触发 | ✅ 触发 |
| 进行权限检查 | — | ✅ 触发 |
| 检查 IPC | — | ✅ 触发 |
| 检查日志 | — | ✅ 触发 |
| 进行综合安全检查 | — | ✅ 全部触发 |

**关键结论**：

- **无 skill-tree**：仅当 prompt 与 skill description 精确匹配时才触发（场景 1），其余场景依赖模型自身能力，skill 形同虚设
- **有 skill-tree**：所有测试场景均成功触发对应 skill，**触发率从约 55% 提升至接近 100%**
- 综合安全检查场景验证了 skill-tree 的**可组合性**——一次 prompt 触发所有相关子 skill

---

## 四、方向二：Auto-hook 自动化

### 4.1 框架性思路

Auto-hook 旨在通过 meta-skill 自动化地为 skill 生成配套的 hook 配置，从根本上解决触发率和可维护性问题。

```mermaid
graph LR
    A[目标 Skill] --> B[Meta-Skill 分析]
    B --> C{可行性判定}
    C -->|适合 hook| D[自动生成 Hook 配置]
    C -->|不适合| E[标记 & 反馈]
    D --> F[验证 & 部署]
    F --> G[运行时监控]
    G -->|效果数据| B

    style B fill:#F5A623,color:#fff
    style C fill:#D0021B,color:#fff
```

核心环节：

1. **自动分析 skill**：Meta-skill 解析目标 skill 的触发条件、适用场景
2. **生成配套 hook**：根据分析结果，自动生成 command hook 或 prompt hook 配置
3. **自动判定可行性**：并非所有 skill 都适合自动生成 hook，需要可行性评估
4. **效果反馈**：运行数据回流，持续优化生成策略

### 4.2 设计理念：避免过度承诺

Auto-hook 的设计遵循**保守原则**：

- 只为**高置信度**的场景自动生成 hook
- 不确定的场景标记为"需人工确认"，而非强行生成
- 宁可少生成，不可生成错误的 hook
- 通过评估机制逐步扩大自动化范围

> ⚠️ 此方向目前处于**规划阶段**，核心框架已确定，具体实现细节将在 skill-tree 路由方案充分验证后推进。

---

## 五、方向三：自动化评估机制

### 5.1 评估体系设计

评估机制分为两个层次：

```mermaid
graph TB
    subgraph 单 Skill 评估
        S1[触发成功率]
        S2[执行质量评分]
        S3[用户满意度]
    end

    subgraph 整体 Skill-tree 评估
        T1[路由准确率]
        T2[组合覆盖度]
        T3[端到端效果]
    end

    S1 & S2 & S3 --> AGG[聚合分析]
    T1 & T2 & T3 --> AGG
    AGG --> OPT[优化建议]
    OPT -->|反哺| DIR1[Skill-tree 路由优化]
    OPT -->|反哺| DIR2[Auto-hook 策略调优]

    style AGG fill:#4A90D9,color:#fff
    style OPT fill:#7BC67E,color:#fff
```

**单 Skill 有效性评估**：
- 触发成功率：skill 在实际使用中被正确触发的比例
- 执行质量评分：skill 执行结果的准确性和完整性
- 用户满意度：最终用户对 skill 输出的主观评价

**整体 Skill-tree 评估**：
- 路由准确率：用户意图是否被正确路由到目标 skill
- 组合覆盖度：复杂任务中 skill 组合的覆盖程度
- 端到端效果：从用户输入到最终输出的整体质量

### 5.2 评估闭环

评估机制的核心价值在于**反哺**前两个方向：

- **反哺 Skill-tree**：识别路由盲区，优化树结构和路由规则
- **反哺 Auto-hook**：基于触发数据，调整 hook 生成策略
- **反哺 Skill 本身**：为 skill 质量治理提供数据支撑

> ⚠️ 此方向目前处于**规划阶段**，评估指标和数据采集方案正在设计中。

---

## 六、路线图与下一步

### 6.1 三大方向并行推进

```mermaid
gantt
    title Meta-Skill 治理体系推进路线
    dateFormat  YYYY-MM
    axisFormat  %Y-%m

    section Skill-tree 路由
    初步验证（已完成）       :done, st1, 2026-01, 2026-02
    多 Skill 场景扩展       :active, st2, 2026-03, 2026-04
    生产环境试运行          :st3, 2026-04, 2026-06

    section Auto-hook 自动化
    框架设计               :ah1, 2026-03, 2026-04
    原型开发               :ah2, 2026-04, 2026-06
    小规模试点             :ah3, 2026-06, 2026-07

    section 自动化评估
    指标体系设计            :ae1, 2026-03, 2026-04
    数据采集管线            :ae2, 2026-05, 2026-06
    评估闭环打通            :ae3, 2026-06, 2026-08
```

### 6.2 当前进展

| 方向 | 阶段 | 状态 |
|------|------|------|
| Skill-tree 路由 | 初步验证 | ✅ 已完成，触发率显著提升 |
| Auto-hook 自动化 | 框架规划 | 📋 核心思路已确定 |
| 自动化评估 | 方案设计 | 📋 评估维度已梳理 |

### 6.3 近期目标

1. **Skill-tree 路由**：将方案扩展至更多 skill（如 `openharmony-code-style`、`openharmony-api-review` 等），验证方案的通用性
2. **Auto-hook 自动化**：完成框架设计文档，明确第一批试点 skill
3. **自动化评估**：确定核心评估指标，搭建最小可用的数据采集管线
4. **整体**：建立跨方向的协调机制，确保三个方向的产出能有效联动

---

> 本文档将随项目推进持续更新。
