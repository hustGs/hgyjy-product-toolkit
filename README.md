# hgyjy-product-toolkit

hgyjy 产品工具包 —— 覆盖需求发现到设计验证的产品设计主流程，内置用户旅程图与用户故事地图（Kimi 自定义插件）。

> 当前版本：**v1.8.0**｜六阶段主流程｜每场景一旅程图一故事地图｜高风险 spike 先于架构定稿｜多 Agent 专家会审与证据边界

## 主流程

**需求发现 → 需求分析 → 概念设计 → 交互设计 → 技术方案设计 → 设计验证**

从任一阶段进入时，`hgyjy-product-flow` 先检查前置工件；缺失、未登记、修改、过期或待返工的阶段自动进入补建计划，有效工件直接复用。自动补建只生成有依据的建议稿，未知内容标为假设或开放问题，不伪造访谈、测试或通过结论。

| 阶段 | Skill | 输入 | 输出 | 关键交接门槛 |
|---|---|---|---|---|
| 需求发现 | `hgyjy-requirement-discovery` | 项目简报、研究问题；访谈/观察/竞品/埋点资料可选 | `discovery.json/md` | 四项研究均已规划或说明不适用；画像、场景、JTBD、痛点齐备且可溯源 |
| 需求分析 | `hgyjy-requirement-analysis` | 发现工件、业务约束、版本目标 | `analysis.json/md`：PRD 骨架、需求优先级表、验收标准草案 | 目标用户、核心价值主张、范围外边界明确；需求有 MoSCoW 优先级、版本与验收草案 |
| 概念设计 | `hgyjy-concept-design` | 发现与分析工件、技术与业务约束 | `concept.json/md` 产品架构文档、每场景 `scenarios/<场景ID>/journey_map.json/html` 与 `story_map.json/html`、草图/纸面概念原型 | 一个场景→一张旅程图→一张故事地图；功能架构、信息架构、核心流程与概念原型完整；must 需求/特性全部溯源 |
| 交互设计 | `hgyjy-interaction-design` | 选定概念、全部场景地图、架构、核心流程、概念原型与设计规范 | `interaction.json/md`；`prototype.html` 可选 | 页面、动作、反馈、异常状态完整；全部任务流被覆盖 |
| 技术方案设计 | `hgyjy-technical-solution-design` | 产品规格、验收草案、全部场景地图、交互规格与技术约束 | `technical_design.json/md`：概要设计、详细设计、技术选型记录 | 高风险先做 spike；模块、接口、数据结构完整；预研未完成不得定稿 |
| 设计验证 | `hgyjy-design-validation` | 验收草案、关键时刻、概念与交互规格、技术方案、原型/产品、验证证据 | `validation.json/md` | must 特性与任务流有用例；五类专家会审可溯源；AI 会审不单独支撑通过；问题指定回流阶段 |

需求发现固定组织四类研究：用户访谈、现场观察、竞品分析、数据埋点分析；不适用必须写明理由，已完成必须关联证据。综合产出固定为用户画像、使用场景清单、JTBD 用户任务陈述和痛点清单。无真实材料时只能生成研究计划与 `hypothesis` 草稿。

需求分析形成 PRD 骨架，必须回答目标用户是谁、核心价值主张是什么、不做什么，并给出 MoSCoW 需求优先级表和验收标准草案。概念设计负责确定“产品长什么样、怎么组织”，统一调用用户旅程图与用户故事地图 Skills，输出功能架构图、信息架构图、核心流程图和草图/纸面概念原型。

技术方案设计把产品规格翻译成技术架构，产出模块划分、接口定义、数据结构、概要/详细设计与技术选型记录。每个高风险点必须先建立 spike／原型验证；无真实执行证据不得标为完成，高风险预研未完成时架构只能为 `draft`，关联选型只能为 `provisional`。

设计验证内置五角色专家会审：领域、产品、交互、技术、测试专家分别保留原始发现，主评审逐条接受、合并或驳回，并记录冲突仲裁和主发现回链。运行环境确有子 Agent 时标为 `multi_agent`；否则只能标为 `single_agent_roleplay`，也支持人工专家组或有理由的不适用。`ai_expert_review` 只是设计审查证据，不能单独支撑 `passed/conditional`。

完整字段契约见 `skills/hgyjy-product-flow/references/contracts.md`。

## 组成

| Skill | 用途 | 状态/工件 |
|---|---|---|
| `hgyjy-product-flow` | 六阶段编排、自动补前置、工件门槛、变更传播与返工 | `project_flow.json` |
| `hgyjy-user-story` | 原始需求 → 旅程骨干 → 功能特性，MoSCoW 优先级 + 版本泳道 | `story_map.json` |
| `hgyjy-user-journey` | 角色×场景体验旅程，事实/假设分标，情绪曲线 + 关键时刻 | `journey_map.json` |
| 六个阶段 Skill | 分别执行发现、分析、概念、交互、技术方案、验证 | 见主流程表 |

用户旅程图与用户故事地图统一由概念设计阶段调用。发现阶段的每个场景都有独立目录和一对地图：**一个场景 → 一张旅程图 → 一张故事地图**；每个场景内部先旅程后故事，一张旅程不得按阶段拆成多张故事地图。`concept.json scenario_maps` 登记全部映射，缺图、错绑或漏场景均不能完成登记。主流程自动模式下可审阅并应用导入草稿，但保留来源、待验证状态和摘要。

## 常用命令

在 `skills/hgyjy-product-flow/` 下执行，或用脚本全路径：

```bash
# 初始化项目（project_flow.json 只能由 flow.py 修改）
python3 scripts/flow.py init --root /path/to/project --project "项目名" --brief "背景、用户、问题与约束"

# 从交互设计进入，检查需要补哪些前置
python3 scripts/flow.py check --root /path/to/project --target interaction_design

# 检查技术方案设计前置；完整流程目标使用 design_validation
python3 scripts/flow.py check --root /path/to/project --target technical_solution_design

# 阶段工件完成后校验并登记；前置未完成会拒绝越级
python3 scripts/flow.py complete --root /path/to/project --stage concept_design
python3 scripts/flow.py complete --root /path/to/project --stage technical_solution_design

# 阶段 JSON 渲染为 Markdown 审阅稿
python3 scripts/render_artifact.py --input /path/to/project/concept.json --output /path/to/project/concept.md
python3 scripts/render_artifact.py --input /path/to/project/technical_design.json --output /path/to/project/technical_design.md

# 验证发现问题，重开上游并传播到下游
python3 scripts/flow.py reopen --root /path/to/project --stage concept_design --reason "核心任务流验证失败"
```

阶段状态：`missing`（缺失）、`unregistered`（已有工件待校验登记）、`modified`（登记后修改）、`stale`（上游变化）、`needs_rework`（待返工）、`completed`（有效完成）。完成表示工件达到交接门槛，不等于假设已证实或验证通过；无验证证据时结论只能是 `not_run`。

## 使用

**Kimi**：插件页 → **自定义** → **我创建的** 中安装。可说「按完整产品设计主流程分析这个需求」「我要做交互设计，自动补前置」「检查项目缺哪些阶段」。

**Claude Code / OpenCode / WorkBuddy**（SKILL.md 遵循 Agent Skills 开放标准）：

```bash
bash install.sh                  # claude-code + opencode + workbuddy，全局符号链接
bash install.sh workbuddy --copy # 拷贝模式
bash install.sh all --project    # 装到当前项目
```

| 工具 | 全局发现路径 | 项目级 |
|------|-------------|--------|
| Claude Code | `~/.claude/skills/<name>/` | `.claude/skills/<name>/` |
| OpenCode | `~/.config/opencode/skills/<name>/`（兼容 `~/.claude/skills/`） | `.opencode/skills/<name>/`（兼容 `~/.claude/skills/`） |
| WorkBuddy | `~/.workbuddy/skills/<name>/` | `.workbuddy/skills/<name>/` |

WorkBuddy 也可在技能面板上传各 skill 目录的 zip。OpenCode / WorkBuddy 添加后需重启会话；WorkBuddy 执行脚本用 `${CODEBUDDY_SKILL_DIR}` 全路径。Kimi 侧通过插件页「版本历史」切换，其余工具用 `git pull` 或重装。

## 版本管理

- manifest `version` 是唯一发布版本号，必须与 git tag 一致，CI 强制校验。
- 发布：改 `version` → 打同号 tag → CI 打包 `.kplugin` 并创建 Release（GitHub / GitLab 行为一致，manifest 位于包根部）。
- 插件新版本用 `publish_user_plugin` 发布后在插件页切换。

## 目录结构

```
kimi.plugin.json
locales/en-US.json
skills/hgyjy-product-flow/       # 主流程、依赖状态、校验与渲染脚本、六阶段契约
skills/hgyjy-requirement-*/      # 需求发现与需求分析
skills/hgyjy-concept-design/
skills/hgyjy-interaction-design/
skills/hgyjy-technical-solution-design/
skills/hgyjy-design-validation/
skills/hgyjy-user-journey/
skills/hgyjy-user-story/
ci/validate.py
.gitlab-ci.yml
.github/workflows/ci.yml
```

项目产物中的地图按场景隔离：`scenarios/S1/journey_map.json(html)` 与 `scenarios/S1/story_map.json(html)`；有几个场景就有几组独立目录。
