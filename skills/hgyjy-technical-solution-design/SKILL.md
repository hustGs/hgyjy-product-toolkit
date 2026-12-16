---
name: hgyjy-technical-solution-design
description: 产品设计主流程的技术方案设计阶段。把产品规格翻译成技术架构，完成模块划分、接口定义、数据结构和关键技术选型；对高风险点先组织 spike、 benchmark 或原型验证，再定架构与选型，产出概要设计、详细设计文档和技术选型记录。用户说技术方案设计、技术架构、概要设计、详细设计、模块划分、接口定义、数据结构设计、技术选型、可行性预研、spike、技术原型验证，或主流程需要自动补建技术方案时触发。不得伪造 spike 执行与基准结果；高风险验证未完成时不得把架构标为 final。
---

# 技术方案设计

## 输入与输出

- **必需输入**：`analysis.json`、`concept.json`、`interaction.json`，以及全部场景地图；现有技术栈、遗留系统、接口文档、数据与部署约束按项目实际补充。
- **必需输出**：`technical_design.json`、`technical_design.md`。Markdown 同时包含概要设计、详细设计与技术选型记录；JSON 是唯一事实源。
- **下游**：设计验证继承模块、接口、数据结构、风险及 spike 结论；技术返工通过 `related_stage=technical_solution_design` 回流。

开始编写前阅读 [主流程契约的技术方案设计章节](../hgyjy-product-flow/references/contracts.md)。

## 前置检查

```bash
python3 ../hgyjy-product-flow/scripts/flow.py check --root . --target technical_solution_design
```

计划包含更早阶段时，返回 `hgyjy-product-flow` 依次补建，禁止跳过。

## 执行步骤

1. **固定设计基线**：读取需求优先级、验收草案、全部场景任务流、页面状态和异常规格，记录 `analysis/concept/interaction` 基线及技术约束。不得另造产品需求。
2. **先识别高风险点**：把未验证的性能、精度、实时性、算法效果、数据质量、外部接口、兼容性或安全假设登记到 `risks`；`risk_level=high` 的每项至少关联一个 spike。
3. **可行性预研先行**：每个 spike 写清要回答的问题、原型/实验方法、步骤、量化成功标准和受影响选型。只有真实执行并保留来源、结果和结论时才能标 `completed`；未执行只能 `planned/in_progress`，不得编造 benchmark 数据或原型证据。
4. **划分模块**：按业务职责和变化原因划分模块，记录依赖、关联需求、接口与数据结构；must 需求全部分配到模块。依赖引用必须有效且不得成环。
5. **定义接口**：明确提供方、消费方、类型、契约、输入、输出和错误语义；跨模块或外部系统交互不能只写“调用 API”。
6. **定义数据结构**：给出用途、存储位置、字段名、类型、必填性、说明和关键不变量；沿用上游场景 ID、需求 ID、任务流 ID 等稳定标识。
7. **记录技术选型**：每项关键选型至少比较两个候选，记录选择、理由和状态。关联 spike 未完成时选型只能为 `provisional`；`architecture.status=final` 时全部高风险 spike 必须完成，且所有选型必须为 `selected`。
8. **形成概要/详细设计**：概要设计说明架构风格、模块边界与依赖；详细设计落到接口、字段、错误语义、数据不变量和技术决策。高风险预研未完成时可登记草稿工件，但必须保持 `architecture.status=draft` 并保留开放问题。
9. **渲染并登记**：

```bash
python3 ../hgyjy-product-flow/scripts/render_artifact.py --input technical_design.json --output technical_design.md
python3 ../hgyjy-product-flow/scripts/flow.py complete --root . --stage technical_solution_design
```

## 证据与变更纪律

- spike 证据是技术验证记录，不替代设计验证阶段的用户测试；两者不得互相冒充。
- 阶段完成登记表示设计工件达到交接门槛，不表示高风险假设已经证实；以 `architecture.status` 区分草稿和定稿。
- 产品需求、核心流程或异常状态变化时，先更新上游工件，再检查技术方案及设计验证的过期传播。
