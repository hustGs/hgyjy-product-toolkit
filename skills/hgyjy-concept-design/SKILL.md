---
name: hgyjy-concept-design
description: 产品设计主流程的概念设计阶段，目标是确定产品长什么样、怎么组织。基于 discovery.json 和 analysis.json 选定产品概念，依次调用 hgyjy-user-journey 与 hgyjy-user-story 构建用户旅程图和用户故事地图，定义功能架构图、信息架构、核心流程图和草图/纸面概念原型，输出产品架构文档并建立需求溯源。用户说概念设计、产品概念、功能架构、信息架构、核心流程、旅程图、故事地图、概念原型，或主流程需要自动补建概念设计时触发。
---

# 概念设计

## 目标、输入与输出

- **目标**：确定“产品长什么样、怎么组织”，用体验旅程、功能与信息结构、核心流程和低保真原型表达选定概念。
- **必需输入**：`discovery.json`、`analysis.json`，以及技术、合规、平台和成本约束。
- **必需输出**：产品架构文档 `concept.json/md`；对 `discovery.json` 中每个场景分别输出 `scenarios/<场景ID>/journey_map.json/html` 和 `scenarios/<场景ID>/story_map.json/html`；`concept.json` 用 `scenario_maps` 逐场景登记两张地图，并包含结构化 `concept_prototype` 草图/纸面原型。
- **可选输出**：可浏览的 `concept_prototype.html`，但它不能替代结构化原型字段。
- **下游**：交互设计把选定概念、信息架构、核心流程和概念原型展开为页面、动作、反馈与异常状态。

开始编写前阅读 [主流程契约的概念设计章节](../hgyjy-product-flow/references/contracts.md)。

## 前置检查

```bash
python3 ../hgyjy-product-flow/scripts/flow.py check --root . --target concept_design
```

计划包含更早阶段时，返回 `hgyjy-product-flow` 依次补建，禁止跳过。

## 执行步骤

1. **提取设计约束**：从目标用户、核心价值主张、范围、需求优先级、验收草案、依赖和风险形成设计目标；区分用户目标与系统功能。
2. **比较并选定概念**：形成 2–3 个有真实取舍的候选概念，记录优缺点和选择理由，只能一个 `selected=true`。自动补建的未验证选择写入假设。
3. **逐场景构建用户旅程图**：遍历 `discovery.json` 的全部 `scenarios[]`，一个场景只建一张图。调用 `hgyjy-user-journey`，在 `journey.scenario_id` 写入对应场景 ID，角色必须与场景 `actor` 一致；按“阶段 × 目标/行动/触点/想法/情绪/痛点/机会点”构建旅程，定位 2–4 个关键时刻（Moments of Truth）。未知情绪留空，假设阶段标 `hypothesis`。不得用一张图装多个场景。
4. **逐旅程构建用户故事地图**：每个场景的旅程图完成后，立即在同目录调用 `hgyjy-user-story`，必须经 `import_journey.py` 生成导入草稿，再由 `update_map.py` 落盘。故事地图写入相同 `scenario_id` 和该旅程的 `source_journey`；一张旅程图只能导入一张故事地图，不按阶段拆成多图。保留 origin、type/status 和假设标记；用分析阶段的 PRD 优先级与版本校准地图，不得无依据提升或降低 must 需求。全部场景完成后再进入架构汇总。
5. **建立功能架构图**：用 `functional_architecture` 表达产品模块、子功能及其父子关系，每个节点写用途并关联 PRD 需求 ID。所有 must 需求必须进入功能架构。
6. **建立信息架构**：用 `information_architecture` 表达用户看到的内容/入口如何组织。功能架构回答“有什么能力”，信息架构回答“内容在哪里、如何找到”，两者不得混为一张表。
7. **定义核心流程图**：每条 `task_flows` 含 `scenario_id`、角色、触发、主步骤、异常和来源旅程；围绕各场景关键时刻检查决策点、无结果、输入不足、证据冲突和失败恢复，不机械复制故事地图骨干。
8. **制作概念原型**：用 `concept_prototype` 提供至少一个草图/纸面/线框页面，写清页面目的和主要元素，用于验证信息组织与决策顺序，不陷入高保真视觉细节。
9. **建立溯源**：每张故事地图的 must 特性都逐一进入 `traceability[]`，用 `scenario_id + source` 定位，映射到概念、功能/信息架构、任务流或原型，并给出验证提示；同名特性不能跨场景代替覆盖。
10. **渲染并登记**：

```bash
# 对每个场景 ID 分别执行；以 S1 为例
python3 ../hgyjy-user-journey/scripts/render_journey.py --input scenarios/S1/journey_map.json --output scenarios/S1/journey_map.html
python3 ../hgyjy-user-story/scripts/render_map.py --input scenarios/S1/story_map.json --output scenarios/S1/story_map.html
python3 ../hgyjy-product-flow/scripts/render_artifact.py --input concept.json --output concept.md
python3 ../hgyjy-product-flow/scripts/flow.py complete --root . --stage concept_design
```

## 质量纪律

- 概念设计不是高保真页面清单；此阶段解决体验策略、产品能力、信息组织、核心任务和概念原型。
- **对应关系硬性固定：一个场景 → 一张旅程图 → 一张故事地图**。二者均归概念设计，不得回写到需求发现或需求分析作为完成门槛；每个场景内部都先旅程后故事。
- 功能架构、信息架构和核心流程必须在 `concept.md` 中形成 Mermaid 图；概念原型至少一个结构化草图页面。
- 场景清单新增、删除或改 ID 后，必须同步增删或迁移对应地图与 `scenario_maps`，不得保留无来源地图。
- 任一场景缺图、错绑场景/角色/来源旅程，或未覆盖分析阶段 must 需求、任一故事地图 must 特性，都会阻断完成登记。
