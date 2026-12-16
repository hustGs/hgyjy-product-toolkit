---
name: hgyjy-design-validation
description: 产品设计主流程的设计验证阶段。用于基于需求指标、故事地图、概念与交互规格制定测试用例和通过标准，组织多 Agent 或单 Agent 角色模拟的领域/产品/交互/技术/测试专家会审，主评审去重与冲突仲裁，并记录可用性测试、专家走查、访谈或日志证据，输出验证结论与分阶段返工清单。用户说设计验证、多Agent专家评审、专家会审、可用性测试、方案验证、设计走查、测试报告、验证返工，或主流程需要自动补建设计验证时触发。AI 会审不能冒充真实用户测试；没有真实执行证据时不能输出 passed/conditional。
---

# 设计验证

## 输入与输出

- **必需输入**：`analysis.json`、`concept.json`、`interaction.json`、`technical_design.json`，以及 `concept.json scenario_maps` 登记的全部场景旅程图和故事地图；概念/交互原型、可运行产品和真实验证证据按验证结论需要。技术专家会审继承模块、接口、数据结构、技术风险及 spike 结论。
- **必需输出**：`validation.json`、`validation.md`。
- **下游**：开放问题按 `related_stage` 回流，重开最早受影响阶段并触发下游过期检查。

开始编写前阅读 [主流程契约的设计验证章节](../hgyjy-product-flow/references/contracts.md)。

## 前置检查

```bash
python3 ../hgyjy-product-flow/scripts/flow.py check --root . --target design_validation
```

计划包含更早阶段时，返回 `hgyjy-product-flow` 依次补建，禁止跳过。

## 执行步骤

1. **确定验证目标**：优先验证高风险假设、must 特性、关键时刻和核心任务流，不把验证缩减为界面走查。
2. **定义通过标准**：继承分析阶段指标与目标；自动补建的指标明确为建议并保留开放问题。
3. **建立覆盖矩阵**：每张故事地图的每个 must 特性至少一个用例，每条交互任务流至少一个用例；用例必须写 `scenario_id`，并按“场景＋特性”判定覆盖，包含步骤、预期和指标。
4. **组织五角色专家会审**：默认覆盖领域、产品、交互、技术、测试专家，各角色基于同一版冻结工件独立审查并保留原始发现。有真实子 Agent 能力时并行/独立调度，提交前不得让评审者看到彼此结论，记录真实且唯一的 `agent_id`，标为 `multi_agent`；没有子 Agent 能力时依次模拟五角色，标为 `single_agent_roleplay`，不得伪造 Agent ID 或宣称独立评审。人工专家组用 `human_panel` 并记录参与者和证据。确实不需要会审时写 `not_applicable + rationale`，不得无理由跳过。
5. **主评审汇总与仲裁**：保留各角色原始发现，逐条执行 accept/merge/reject；合并去重后写入主 `findings`，用 `source_finding_ids` 回链。意见冲突必须记录双方来源、采用结论与仲裁理由，禁止静默取舍或多数投票代替论证。
6. **选择方法并记录证据**：可用性测试、人工专家走查、访谈、数据分析各回答不同问题；证据保留 `id/method/source/summary` 和关联用例，不编造参与者或结果。AI 会审登记为 `ai_expert_review`，其原始发现用 `artifact_refs` 指向审查依据，不伪装成用户证据。
7. **形成发现与分级**：问题分 blocker/major/minor，关联证据，指定 `related_stage`、修复建议与状态。来自会审的问题必须保留专家来源；被驳回的原始发现不得进入主问题清单。
8. **给出真实结论**：只有验证计划或 AI 会审时保持 `not_run`；有真实测试、观察、访谈、日志或人工走查证据后按结果选 `passed/conditional/failed`。只有 `ai_expert_review` 证据时禁止 `passed/conditional`，存在开放 blocker 不得 `passed`。
9. **渲染并登记**：

```bash
python3 ../hgyjy-product-flow/scripts/render_artifact.py --input validation.json --output validation.md
python3 ../hgyjy-product-flow/scripts/flow.py complete --root . --stage design_validation
```

## 返工闭环

- 多个开放问题指向不同阶段时，选择最早受影响阶段：

```bash
python3 ../hgyjy-product-flow/scripts/flow.py reopen --root . --stage interaction_design --reason "VF1：用户忽略适用范围"
python3 ../hgyjy-product-flow/scripts/flow.py check --root . --target design_validation
```

- 修复后重新登记各阶段，并新增复测证据；旧证据和旧结论不得删除或改写为通过。
- `not_run` 表示验证方案工件可交接，不表示主流程已验证通过。
