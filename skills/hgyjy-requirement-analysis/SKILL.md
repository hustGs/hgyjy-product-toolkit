---
name: hgyjy-requirement-analysis
description: 产品设计主流程的需求分析阶段。基于 discovery.json 明确目标用户、核心价值主张和不做什么的边界，产出 PRD 骨架、MoSCoW 需求优先级表、验收标准草案及依赖风险。用户说需求分析、PRD骨架、目标用户、价值主张、范围边界、需求优先级、验收标准草案，或主流程需要自动补建需求分析时触发。本阶段不生成用户旅程图或用户故事地图，两者在概念设计阶段调用。
---

# 需求分析

## 输入与输出

- **必需输入**：`discovery.json`、项目简报、业务约束与版本目标。
- **必需输出**：`analysis.json`、`analysis.md`。其中 `analysis.md` 是 PRD 骨架审阅稿，包含目标用户、核心价值主张、范围边界、需求优先级表和验收标准草案。
- **下游**：概念设计读取目标用户、价值主张、must 需求、验收草案、依赖与风险，再调用旅程图和故事地图 Skills。

开始编写前阅读 [主流程契约的需求分析章节](../hgyjy-product-flow/references/contracts.md)。

## 前置检查

```bash
python3 ../hgyjy-product-flow/scripts/flow.py check --root . --target requirement_analysis
```

需求发现未完成时，返回 `hgyjy-product-flow` 执行补建计划。不得用提前绘制旅程图或故事地图代替需求分析。

## 执行步骤

1. **明确目标用户**：从发现阶段画像选择 `primary/secondary` 目标用户，写明核心需要；不得另造与发现证据无关的用户分类。
2. **提炼核心价值主张**：分别填写 `for_who/need/solution/benefit/differentiation`，说明为谁、解决什么需要、用什么机制、带来什么收益、相对现有替代方案为何更值得采用。
3. **划定边界**：继承并收敛 `scope.in`，同时让 `scope.out` 至少一条，明确本阶段不做什么。不得为追求方案完整而自动扩大范围。
4. **搭建 PRD 骨架**：每项需求使用稳定 `R#`，写名称、目标用户、需求陈述、用户价值、优先级、版本和验收引用。这里描述需求与价值，不提前展开页面方案。
5. **形成需求优先级表**：用 `must/should/could/wont` 标注 MoSCoW 优先级，并给出版本。优先级综合考虑用户价值、痛点严重度、证据强度和交付依赖，不仅凭情绪高低机械决定。
6. **编写验收标准草案**：每条需求至少关联一条验收；验收包含指标、目标值和来源，`status=draft`。自动补建可给“建议目标，待确认”，同时写入 `open_questions`，不得写成已批准指标。
7. **记录决策、依赖和风险**：关键取舍写理由；技术、数据、合规依赖与缓解措施显式化。
8. **渲染并登记**：

```bash
python3 ../hgyjy-product-flow/scripts/render_artifact.py --input analysis.json --output analysis.md
python3 ../hgyjy-product-flow/scripts/flow.py complete --root . --stage requirement_analysis
```

## 质量纪律

- 目标用户、核心价值主张和“不做什么”缺一不可；只有功能清单不算 PRD 骨架。
- 每个需求必须能关联目标用户、优先级、版本和验收草案；验收草案必须可观察或可测量。
- 需求分析不生成 `journey_map.json` 或 `story_map.json`。地图是概念设计阶段的体验与方案组织工具。
- 上游画像、JTBD 或痛点为假设时，下游需求仍须保留待验证语义，不因进入 PRD 自动变成事实。
