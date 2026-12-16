---
name: hgyjy-interaction-design
description: 产品设计主流程的交互设计阶段。用于把 concept.json 的信息架构和任务流展开为页面清单、逐步交互、动作反馈、组件行为及正常/加载/空/错误/成功等状态规格，可选登记 prototype.html。用户说交互设计、页面流程、交互规格、异常状态、原型设计，或主流程需要自动补建交互设计时触发。缺前置阶段时自动回主流程补齐。
---

# 交互设计

## 输入与输出

- **必需输入**：`concept.json`、`analysis.json`，以及 `concept.json scenario_maps` 登记的全部场景旅程图和故事地图；概念阶段的草图/纸面原型、已有设计系统与平台规范可复用。
- **必需输出**：`interaction.json`、`interaction.md`。
- **可选输出**：用户要求可操作演示时生成 `prototype.html` 并登记；不得用原型替代结构化交互规格。
- **下游**：设计验证按任务流和状态规格设计测试，不以页面截图代替验证对象。

开始编写前阅读 [主流程契约的交互设计章节](../hgyjy-product-flow/references/contracts.md)。

## 前置检查

```bash
python3 ../hgyjy-product-flow/scripts/flow.py check --root . --target interaction_design
```

计划包含更早阶段时，返回 `hgyjy-product-flow` 依次补建，禁止跳过。

## 执行步骤

1. **确定平台与交互约束**：明确桌面/移动/Web/设备端、输入方式、分辨率或现场环境；未确认平台时给合理默认并标假设。
2. **展开页面清单**：从信息架构和任务流形成页面，每页写明目的与唯一主动作；避免一个页面承载多个竞争目标。
3. **覆盖全部概念任务流**：每条交互流用 `task_flow_id` 关联概念任务流；逐步写页面、用户动作、系统反馈与下一步。
4. **设计状态与恢复**：每页至少 normal，全局覆盖 loading/error；按业务补 empty/success/offline/no_permission/disabled。错误状态保留用户输入、说明失败环节并提供恢复动作。
5. **定义关键组件行为**：证据、确认、权限、高风险操作等组件写清行为，不只写视觉样式。
6. **检查需求覆盖**：按 `scenario_id` 逐场景核对所有故事地图的 must 特性在页面和流程中有落点，DoD 所需信息在界面上可获得；不能用另一个场景的同名特性替代。
7. **渲染并登记**：

```bash
python3 ../hgyjy-product-flow/scripts/render_artifact.py --input interaction.json --output interaction.md
python3 ../hgyjy-product-flow/scripts/flow.py complete --root . --stage interaction_design
```

## 质量纪律

- 交互步骤必须可执行、可观察：写“提交后显示检索进度并可取消”，不写“系统智能处理”。
- 不用一个通用错误提示覆盖所有异常；关键业务异常分别设计内容与恢复路径。
- 若概念任务流本身无法走通，停止细化并回流 `concept_design`，不要用页面技巧掩盖概念缺口。
