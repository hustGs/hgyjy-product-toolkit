---
name: hgyjy-product-flow
description: 产品设计项目主流程编排器：需求发现 → 需求分析 → 概念设计 → 交互设计 → 技术方案设计 → 设计验证。用户从任一阶段进入、要求继续产品设计、补前置流程、检查项目缺什么、做完整产品设计流程、技术架构/概要设计/详细设计/技术选型/spike、组织多Agent专家会审或处理验证返工时触发。自动检查 project_flow.json 与各阶段工件，递归补建缺失或过期前置，复用 hgyjy-user-journey 与 hgyjy-user-story；高风险技术预研先于架构定稿；设计验证支持五类专家独立评审、汇总仲裁与来源回链；不得伪造访谈、spike、测试、子 Agent 执行或用户事实。
---

# hgyjy-product-flow：产品设计主流程

## 职责

把六个阶段组织为一个可追溯、可恢复的项目流程，而不是替代各阶段 Skill：

**需求发现 → 需求分析 → 概念设计 → 交互设计 → 技术方案设计 → 设计验证**

- 从任何阶段进入都先检查前置；只补缺失、未登记、已修改或已过期的阶段，不重做有效工件。
- 用 `project_flow.json` 记录项目、阶段状态、工件哈希和返工历史。禁止直接编辑该文件。
- 用阶段 JSON 保存结构化事实源，用 Markdown/HTML 提供审阅视图。
- 自动补前置是基于现有材料的草稿生成：未知内容写入 `assumptions` 或 `open_questions`，证据不足的旅程阶段标 `hypothesis`；不得编造访谈、现场观察、竞品核查、埋点数据、原型测试或验证通过结论。

## 阶段契约速览

| 阶段 / Skill | 必需输入 | 必需输出 | 交接门槛 |
|---|---|---|---|
| 需求发现 `hgyjy-requirement-discovery` | 项目名、简报、研究问题；已有访谈/观察/竞品/埋点资料可选 | `discovery.json/md`；画像、场景清单、JTBD、痛点清单 | 用户访谈、现场观察、竞品分析、埋点分析均有计划或不适用理由；四类产出与证据可溯源 |
| 需求分析 `hgyjy-requirement-analysis` | 发现工件、业务约束、版本目标 | `analysis.json/md`：PRD 骨架、需求优先级表、验收标准草案 | 目标用户与核心价值主张明确；范围外边界非空；需求有 MoSCoW 优先级、版本和验收草案 |
| 概念设计 `hgyjy-concept-design` | 发现与分析工件、设计约束 | `concept.json/md` 产品架构文档；每场景 `scenarios/<场景ID>/journey_map.json/html` 与 `story_map.json/html`；草图/纸面概念原型 | 每场景严格一旅程一故事；场景内部先旅程后故事；功能/信息架构与核心流程完整；must 需求与特性全部溯源；概念原型完整 |
| 交互设计 `hgyjy-interaction-design` | 选定概念、全部场景地图、架构、核心流程与概念原型 | `interaction.json`、`interaction.md`；高保真/可操作原型可选 | 页面、动作、反馈、异常状态完整；全部概念任务流被覆盖 |
| 技术方案设计 `hgyjy-technical-solution-design` | 需求与验收草案、全部场景地图、概念与交互规格、技术约束 | `technical_design.json/md`：概要设计、详细设计与技术选型记录 | 高风险先有 spike；模块无环且覆盖 must 需求；接口、数据结构完整；预研未完成不得定稿或选定关联技术 |
| 设计验证 `hgyjy-design-validation` | 验收草案、全部场景地图、概念与交互规格、技术方案、验证证据 | `validation.json`、`validation.md` | 每场景 must 特性和全部任务流有用例；五类专家会审有独立发现、处置与冲突仲裁；AI 会审不单独支撑通过；问题指定回流阶段 |

完整字段与示例见 [references/contracts.md](references/contracts.md)，编写任何阶段 JSON 前必须阅读对应章节。

## 主流程（必须按序执行）

### 1. 确定项目目录与目标阶段

- 项目目录是用户指定目录；未指定时使用当前工作目录。阶段主工件位于项目根目录；每个场景的地图位于其独立 `scenarios/<场景ID>/` 子目录。
- 用户只做某阶段时，以该阶段为目标；用户要求完整流程时，目标为 `design_validation`。
- 项目目录没有 `project_flow.json` 时，用用户请求和已有材料归纳项目名与简报后初始化；只有连项目对象都无法判断时才追问。

```bash
python3 scripts/flow.py init --root . --project "项目名" --brief "背景、目标用户、要解决的问题与约束"
```

### 2. 检查前置与变更传播

```bash
python3 scripts/flow.py check --root . --target interaction_design
# 机器可读结果
python3 scripts/flow.py check --root . --target interaction_design --json
```

按返回的 `execution_plan` 从左到右执行。状态含义：

- `missing`：工件不完整，补建。
- `unregistered`：工件已存在，先校验并登记，不覆盖。
- `in_progress`：读取现有内容并续做，不从头重写。
- `modified`：完成登记后工件变化，重新校验并登记。
- `stale`：上游已变化，保留仍有效的决策，更新受影响内容。
- `needs_rework`：按返工原因修订。
- `completed`：跳过。

### 3. 调用阶段 Skill 自动补建

对计划中的每个阶段：

1. 读取对应阶段 Skill 的 `SKILL.md`，再阅读本 Skill 的契约章节。
2. 读取项目简报和全部有效上游工件；能复用的内容直接复用，不重复向用户提问。
3. 调用对应阶段 Skill 生成或修订工件。只有概念设计复用 `hgyjy-user-journey` 与 `hgyjy-user-story`：遍历发现阶段的全部场景，为每个场景建立独立目录，严格执行“场景 → 一张旅程图 → 一张故事地图”，不得漏场景、共用地图或由一张旅程拆出多张故事地图；需求发现和需求分析不得把地图列为本阶段门槛。
4. 技术方案设计先登记技术风险并为每个高风险点建立 spike/原型验证，再完成模块、接口、数据结构和关键选型。没有真实执行证据时 spike 只能保持 `planned/in_progress`；高风险预研未完成时架构保持 `draft`，关联选型保持 `provisional`，不得编造 benchmark 或把架构标为 `final`。
5. 设计验证组织领域、产品、交互、技术、测试五类专家会审。运行环境有真实子 Agent 时才使用 `multi_agent` 并记录真实唯一 `agent_id`；否则明确降级为 `single_agent_roleplay`。主评审必须逐条处置原始发现、记录冲突仲裁并回链主发现；AI 会审不得冒充真实用户测试或单独支撑 `passed/conditional`。
6. 缺少用户事实不妨碍形成草稿，但必须标假设；需求发现没有真实研究材料时，四项研究保持 `planned`，或对有依据的不适用项填写 `not_applicable + rationale`，画像/场景/JTBD/痛点标 `hypothesis`。缺量化指标时，可提出带“建议目标·待确认”语义的开放问题，不得把建议值写成既定承诺。
7. 渲染阶段审阅稿，再执行完成登记。校验失败就修正当前阶段，禁止越级。

```bash
python3 scripts/render_artifact.py --input discovery.json --output discovery.md
python3 scripts/flow.py complete --root . --stage requirement_discovery
```

各阶段登记名为：`requirement_discovery`、`requirement_analysis`、`concept_design`、`interaction_design`、`technical_solution_design`、`design_validation`。

### 4. 汇总交付

向用户明确报告：目标阶段、自动补建了哪些阶段、复用了哪些工件、仍有哪些假设/开放问题。设计验证还要报告会审是真实多 Agent、单 Agent 角色模拟还是人工专家组；只完成计划或 AI 会审而尚无真实验证证据时，结论必须是 `not_run`，不能说“验证通过”。

## 验证返工与需求变更

- 验证问题按 `related_stage` 回流；多个问题指向不同阶段时，重开最早受影响阶段，再执行 `check` 让下游进入重建计划。
- 上游需求、范围、任务流变化时，不手改下游状态；修订上游工件后重新登记，哈希变化会使下游自动变为 `stale`。
- 手动重开：

```bash
python3 scripts/flow.py reopen --root . --stage concept_design --reason "验证发现核心任务流不可完成"
python3 scripts/flow.py check --root . --target design_validation
```

- 返工保留原需求来源、溯源 ID 与验证证据；只改受影响内容。删除用户已有工件或推翻已确认决策前必须说明并获确认。

## 跨工具路径

Kimi / Claude Code / OpenCode 可在 Skill 目录使用上述相对脚本路径，项目工件路径用 `--root` 指定。WorkBuddy 用全路径：

```bash
python3 "${CODEBUDDY_SKILL_DIR}/scripts/flow.py" check --root "/项目目录" --target design_validation
```
