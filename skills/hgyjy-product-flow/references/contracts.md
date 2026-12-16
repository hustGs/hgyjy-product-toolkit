# 六阶段工件契约

## 目录

1. 通用约定
2. 需求发现：discovery.json
3. 需求分析：analysis.json
4. 概念设计：concept.json
5. 交互设计：interaction.json
6. 技术方案设计：technical_design.json
7. 设计验证：validation.json
8. project_flow.json 与自动补前置

## 1. 通用约定

- 六个阶段主工件都包含 `stage`、`project`、`assumptions`、`open_questions`。`assumptions`/`open_questions` 必须是数组，无内容写 `[]`。
- `project` 与 `project_flow.json` 的项目名一致；`stage` 使用固定英文 ID。
- 所有 ID 在同一工件内稳定且唯一；修订内容不改变 ID，便于溯源。
- 自动补建只填有上游依据的内容。推断写入 `assumptions`，未知且影响决策的问题写入 `open_questions`。
- JSON 是结构化事实源；对应 `.md` 用 `scripts/render_artifact.py` 生成，不手工维护第二份内容。
- 概念设计调用 journey/story Skill 时，必须遵守两者的脚本更新纪律；对发现阶段每个场景严格执行“一个场景 → 一张旅程图 → 一张故事地图”，每个场景内部先旅程后故事。

## 2. 需求发现：discovery.json

**输入**：项目名、简报与初始研究问题；已有用户访谈、现场观察、竞品资料、埋点数据、制度/需求文档。

**输出**：`discovery.json`、`discovery.md`。发现 JSON 必须显式包含四类研究组织 `research_plan`，以及用户画像 `personas`、使用场景清单 `scenarios`、JTBD `jtbd`、痛点清单 `pain_points`。用户旅程图移到概念设计阶段，不属于需求发现门槛。

```json
{
  "stage": "requirement_discovery",
  "project": "示例项目",
  "business_goal": "缩短工艺工程师定位缺陷的时间",
  "research_plan": {
    "user_interviews": {
      "status": "planned", "objective": "理解缺陷排查中的决策与信息缺口",
      "participants": ["不同经验层级的工艺工程师"], "guide": ["描述最近一次缺陷排查", "当时如何判断建议可信"],
      "evidence_ids": [], "rationale": ""
    },
    "field_observation": {
      "status": "planned", "objective": "观察真实工况输入、工具切换与绕行操作",
      "sites": ["工艺工位"], "observation_points": ["参数来源", "缺陷记录", "专家求助"],
      "evidence_ids": [], "rationale": ""
    },
    "competitor_analysis": {
      "status": "planned", "objective": "比较既有系统、人工专家与个人文档等替代方案",
      "targets": ["现有知识库", "人工专家", "个人文档"], "dimensions": ["检索效率", "出处", "适用范围"],
      "evidence_ids": [], "rationale": ""
    },
    "telemetry_analysis": {
      "status": "not_applicable", "objective": "分析任务漏斗与检索失败原因",
      "questions": ["检索后是否打开出处"], "events": ["search_submit", "source_open"],
      "data_window": "", "evidence_ids": [], "rationale": "新产品尚无埋点数据，先定义后续埋点方案"
    }
  },
  "personas": [{
    "name": "工艺工程师", "role": "LPBF工艺适配与缺陷排查",
    "context": "负责换粉、换机型与缺陷排查", "goals": ["快速找到可执行且可信的建议"],
    "behaviors": ["查个人笔记并向专家求助"], "evidence_ids": ["E1"], "evidence": "hypothesis"
  }],
  "scenarios": [{
    "id": "S1", "name": "首件缺陷排查", "actor": "工艺工程师",
    "trigger": "首件出现缺陷", "context": "需要在当前机型和粉末批次下定位原因",
    "goal": "获得可信建议并完成小试", "frequency": "unknown", "criticality": "high",
    "evidence_ids": ["E1"], "factuality": "hypothesis"
  }],
  "jtbd": [{
    "id": "J1", "persona": "工艺工程师", "scenario_id": "S1",
    "when": "首件出现缺陷且历史经验分散时", "want": "找到相似案例及原始依据",
    "so_that": "能在不盲目试错的条件下确定小试方向",
    "statement": "当首件出现缺陷且历史经验分散时，我想要找到相似案例及原始依据，以便能在不盲目试错的条件下确定小试方向。",
    "evidence_ids": ["E1"], "factuality": "hypothesis"
  }],
  "pain_points": [{
    "id": "PP1", "statement": "按工况找不到可复用的历史案例", "persona": "工艺工程师", "scenario_id": "S1",
    "severity": "unknown", "frequency": "unknown", "current_alternative": "询问专家或翻个人文档",
    "evidence_ids": ["E1"], "factuality": "hypothesis"
  }],
  "evidence": [{
    "id": "E1", "summary": "项目简报指出现场依赖个人经验", "source_type": "project_brief",
    "source": "用户提供的项目简报", "factuality": "fact"
  }],
  "opportunities": [{
    "id": "O1", "statement": "将历史案例与当前工况结构化匹配",
    "evidence_ids": ["E1"], "pain_ids": ["PP1"], "journey_stages": ["检索案例"]
  }],
  "scope": {"in": ["知识检索与试样验证"], "out": ["直接下发设备控制参数"]},
  "assumptions": ["画像、场景、JTBD与痛点均为待验证草稿"],
  "open_questions": ["现场可用的数据接口有哪些？"]
}
```

**研究门槛**：`research_plan` 必须包含 `user_interviews/field_observation/competitor_analysis/telemetry_analysis` 四项；状态只能为 `planned/in_progress/completed/not_applicable`，`completed` 必须有证据，`not_applicable` 必须有理由。

**产出门槛**：画像、场景、JTBD、痛点均至少一条；场景通常为数个，ID 必须唯一且只含字母、数字、下划线或连字符（以字母或数字开头），用于后续独立地图目录；场景与 JTBD/痛点的角色和场景引用必须一致；所有证据引用必须存在。JTBD 必须分别填写 `when/want/so_that`，痛点必须记录严重度、频率和当前替代方案，未知写 `unknown`。业务目标、机会点和范围内非空。`source_type` 建议用 `project_brief/interview/observation/competitor/telemetry/data/document/assumption`；`factuality` 只能为 `fact/hypothesis`。

**兼容**：读取旧草稿时可把 `target_users` 视为画像来源，但新产出必须写成 `personas`，并补齐场景、JTBD、痛点与研究计划。

## 3. 需求分析：analysis.json

**输入**：`discovery.json`、项目简报、业务约束与版本目标。本阶段不读取或生成用户旅程图、用户故事地图。

**输出**：`analysis.json`、`analysis.md`。`analysis.md` 即 PRD 骨架审阅稿，必须包含目标用户、核心价值主张、做什么/不做什么、需求优先级表和验收标准草案。

```json
{
  "stage": "requirement_analysis",
  "project": "示例项目",
  "baseline": {"discovery": "discovery.json", "version": "PRD-draft-R1"},
  "target_users": [{
    "persona": "工艺工程师", "priority": "primary",
    "needs": "在缺陷排查时快速获得可溯源、可小试验证的建议"
  }],
  "value_proposition": {
    "for_who": "负责工艺适配与缺陷排查的工艺工程师",
    "need": "历史经验分散，建议可信度和适用边界难以判断",
    "solution": "按当前工况组织相似案例、出处、适用范围与试样记录",
    "benefit": "减少无依据试错，并让验证结果沉淀为可复用经验",
    "differentiation": "相比通用问答，每条建议都有出处和适用范围；相比直接自动控制，保留人工确认"
  },
  "scope": {
    "in": ["带出处建议", "试样结果入库"],
    "out": ["闭环控制设备", "未经人工确认自动修改生产参数"]
  },
  "requirements": [{
    "id": "R1", "name": "带出处工艺建议", "target_user": "工艺工程师",
    "statement": "按工况返回相似案例和带出处、适用范围的调整建议",
    "value": "让用户先判断建议是否可信，再决定是否小试",
    "priority": "must", "release": "R1", "acceptance_ids": ["A1"]
  }],
  "acceptance": [{
    "id": "A1",
    "statement": "建议可追溯且对试点用户有帮助",
    "metric": "Top3 建议有用率；建议出处覆盖率",
    "target": "有用率≥70%；出处覆盖率=100%（建议目标，待确认）",
    "source": "R1；discovery.json PP1", "status": "draft"
  }],
  "decisions": [{"id": "D1", "decision": "先做知识辅助", "rationale": "降低直接控制设备的风险"}],
  "dependencies": ["历史案例文档可用"],
  "risks": [{"description": "旧案例字段不统一", "mitigation": "入库前结构化校验"}],
  "assumptions": [],
  "open_questions": ["70% 有用率是否作为正式验收线？"]
}
```

**门槛**：`target_users` 至少一条且引用发现阶段画像；核心价值主张五要素 `for_who/need/solution/benefit/differentiation` 完整；`scope.in` 与 `scope.out` 均非空，明确不做什么；`requirements` 至少一条并形成 MoSCoW 优先级表，每条关联目标用户、版本和至少一条验收草案；每条验收包含指标、目标值、来源且 `status=draft`。自动补建的建议目标必须标“待确认”并进入开放问题。

## 4. 概念设计：concept.json

**输入**：`discovery.json`、`analysis.json`，以及技术、合规、平台和成本约束。概念设计遍历发现阶段的全部场景，逐场景先调用 `hgyjy-user-journey` 构建唯一旅程图，再调用 `hgyjy-user-story` 从该旅程图导入唯一故事地图；禁止绕过旅程图、跨场景共用地图或一旅程拆多故事地图。

**输出**：产品架构文档 `concept.json/md`；每个场景的 `scenarios/<场景ID>/journey_map.json/html` 与 `scenarios/<场景ID>/story_map.json/html`；结构化概念原型 `concept_prototype`；可选输出可浏览的 `concept_prototype.html`。`concept.json scenario_maps` 是全部地图的登记台账。概念原型以草图、纸面原型或低保真线框表达，不替代交互设计规格。

```json
{
  "stage": "concept_design",
  "project": "示例项目",
  "design_goals": ["让用户先判断建议是否可信，再决定是否试样"],
  "principles": ["出处与适用范围先于参数建议", "高风险动作必须人工确认"],
  "concepts": [{
    "id": "C1", "name": "证据驱动工艺助手",
    "summary": "以工况为入口组织案例、建议与试样闭环",
    "pros": ["与现有工作流一致"], "cons": ["依赖案例治理"],
    "selected": true, "rationale": "优先解决可信度与经验复用"
  }],
  "scenario_maps": [{
    "scenario_id": "S1",
    "journey_map": "scenarios/S1/journey_map.json",
    "journey_html": "scenarios/S1/journey_map.html",
    "story_map": "scenarios/S1/story_map.json",
    "story_html": "scenarios/S1/story_map.html"
  }],
  "functional_architecture": [
    {"id": "FA1", "label": "证据驱动工艺助手", "parent": "", "purpose": "组织工艺知识与试样闭环", "requirement_ids": ["R1"]},
    {"id": "FA2", "label": "案例与建议", "parent": "FA1", "purpose": "按工况匹配案例并展示出处", "requirement_ids": ["R1"]}
  ],
  "information_architecture": [
    {"id": "N1", "label": "工作台", "parent": "", "purpose": "描述工况并继续未完成任务"},
    {"id": "N2", "label": "案例库", "parent": "N1", "purpose": "检索与维护历史经验"}
  ],
  "task_flows": [{
    "id": "T1", "name": "获取并验证工艺建议", "actor": "工艺工程师", "scenario_id": "S1",
    "trigger": "出现缺陷或换型",
    "steps": ["描述工况", "比较案例", "查看建议与出处", "记录试样", "沉淀经验"],
    "exceptions": ["无匹配案例", "证据冲突", "试样失败"],
    "source_journeys": ["描述工况", "检索案例", "获取建议"]
  }],
  "concept_prototype": {
    "format": "paper",
    "screens": [{
      "id": "CP1", "name": "建议详情草图", "purpose": "验证出处和适用范围是否先于参数建议被理解",
      "elements": ["顶部：当前工况与匹配案例", "中部：出处、版本和适用范围", "下部：参数候选与人工确认", "底部：创建试样记录"]
    }],
    "notes": ["仅验证信息组织与决策顺序，不规定最终视觉样式"]
  },
  "traceability": [{
    "scenario_id": "S1", "source": "带出处工艺建议",
    "concept_element": "C1/FA2/N2/T1/CP1",
    "validation_hint": "检查每条建议能否打开原始出处"
  }],
  "assumptions": [],
  "open_questions": []
}
```

**门槛**：至少一个概念且只能一个 `selected=true`；设计目标、原则、功能架构、信息架构、核心任务流、概念原型和溯源均非空；功能/信息节点父节点有效；全部分析阶段 `priority=must` 的需求进入功能架构。`scenario_maps` 与发现阶段场景 ID 集合必须完全一致，不多、不少、不重复，路径固定为 `scenarios/<场景ID>/`。每张旅程图完整，明确阶段×行动/触点/情绪/痛点/机会点与 Moments of Truth，`journey.scenario_id` 和角色与来源场景一致；每张故事地图由同目录旅程图导入，顶层 `scenario_id/source_journey` 匹配，原始需求八字段、特性五要素与 DoD 完整。每条核心任务流填写有效 `scenario_id`。所有故事地图的 `priority=must` 特性按 `scenario_id + traceability[].source` 进入溯源；概念原型至少一个草图页面，每页有目的和元素。

## 5. 交互设计：interaction.json

**输入**：`concept.json`、`analysis.json`、`scenario_maps` 登记的全部场景地图；已有设计系统、平台规范与原型可复用。

**输出**：`interaction.json`、`interaction.md`；用户要求可操作演示时另交付 `prototype.html`，并在 `prototype` 字段登记。

```json
{
  "stage": "interaction_design",
  "project": "示例项目",
  "platform": "桌面 Web；鼠标键盘；1366px 起",
  "pages": [
    {"id": "P1", "name": "工况工作台", "purpose": "输入工况并查看匹配程度", "primary_action": "检索案例"},
    {"id": "P2", "name": "建议详情", "purpose": "比较建议、出处和适用范围", "primary_action": "创建试样记录"}
  ],
  "flows": [{
    "id": "F1", "task_flow_id": "T1",
    "steps": [
      {"page_id": "P1", "action": "提交工况", "feedback": "显示匹配进度并给出取消入口", "next": "P2"},
      {"page_id": "P2", "action": "展开出处", "feedback": "定位到原始文档对应段落", "next": ""}
    ]
  }],
  "states": [
    {"page_id": "P1", "state": "normal", "content": "工况表单与历史草稿", "action": "填写并提交"},
    {"page_id": "P1", "state": "loading", "content": "检索进度与已用时间", "action": "可取消"},
    {"page_id": "P1", "state": "empty", "content": "无匹配案例及原因", "action": "放宽条件或新建案例"},
    {"page_id": "P1", "state": "error", "content": "保留输入并说明失败环节", "action": "重试或导出工况"},
    {"page_id": "P2", "state": "normal", "content": "建议、证据与适用范围", "action": "比较并创建试样"},
    {"page_id": "P2", "state": "success", "content": "试样记录已创建", "action": "继续记录结果"}
  ],
  "components": [{"name": "证据卡片", "behavior": "出处、版本、适用范围同屏可见"}],
  "traceability": [{"task_flow_id": "T1", "page_ids": ["P1", "P2"], "concept_element": "C1"}],
  "prototype": {"file": "prototype.html", "status": "optional"},
  "assumptions": [],
  "open_questions": []
}
```

**门槛**：平台非空；页面、交互流、状态非空；步骤中的页面引用有效；每页至少一种状态；全局至少覆盖 `normal/loading/error`；概念阶段每个 `task_flows[].id` 都被交互 `flows[].task_flow_id` 覆盖。`state` 可选 `normal/loading/empty/error/success/offline/no_permission/disabled`。无匹配、无权限、离线和失败恢复按业务实际补齐，不能用通用 toast 代替关键异常设计。

## 6. 技术方案设计：technical_design.json

**输入**：`analysis.json`、`concept.json`、`scenario_maps` 登记的全部场景地图、`interaction.json`；现有技术栈、遗留系统、接口文档、数据与部署约束。

**输出**：`technical_design.json`、`technical_design.md`。Markdown 同时包含概要设计、详细设计和技术选型记录。高风险技术假设先登记 spike／原型验证，再决定架构是否定稿；spike 证据不替代用户验证证据。

```json
{
  "stage": "technical_solution_design",
  "project": "示例项目",
  "baseline": {
    "analysis": "analysis.json", "concept": "concept.json", "interaction": "interaction.json"
  },
  "design_scope": ["按工况匹配历史案例并返回带出处建议"],
  "constraints": ["沿用现有 PostgreSQL；首期不闭环控制设备"],
  "risks": [{
    "id": "TR1", "statement": "历史案例字段不统一可能导致 Top3 建议有用率不足",
    "risk_level": "high", "mitigation": "先用脱敏样本比较检索与排序方案"
  }],
  "spikes": [{
    "id": "SP1", "risk_id": "TR1",
    "question": "结构化检索加规则排序能否达到建议有用率目标",
    "method": "离线 benchmark 原型",
    "plan": ["清洗脱敏样本", "统一评价口径", "与向量检索基线对比"],
    "success_criteria": ["Top3 建议有用率≥70%（建议目标，待确认）"],
    "decision_ids": ["TD1"], "status": "completed",
    "evidence": [{
      "source": "spikes/case-match-benchmark-2026-01-01.md",
      "summary": "在同一脱敏测试集上完成两种方案对比", "result": "pass"
    }],
    "decision_impact": "支持首期采用结构化检索加规则排序，并保留后续向量检索实验"
  }],
  "architecture": {
    "status": "final", "style": "模块化单体，检索服务独立模块",
    "rationale": "首期降低部署复杂度，同时保留检索模块独立演进边界",
    "modules": [
      {
        "id": "TM1", "name": "工艺工作台", "responsibility": "接收工况并展示建议、出处和适用范围",
        "dependencies": ["TM2"], "requirement_ids": ["R1"],
        "interface_ids": ["TI1"], "data_structure_ids": ["DS1"]
      },
      {
        "id": "TM2", "name": "案例匹配服务", "responsibility": "按工况检索并排序历史案例",
        "dependencies": [], "requirement_ids": ["R1"],
        "interface_ids": ["TI1"], "data_structure_ids": ["DS1"]
      }
    ]
  },
  "interfaces": [{
    "id": "TI1", "name": "案例匹配接口", "type": "internal_http",
    "provider": "TM2", "consumer": "TM1",
    "contract": "POST /v1/case-matches；按工况返回 Top3 案例及出处",
    "inputs": ["scenario_id:string", "machine_model:string", "powder_batch:string"],
    "outputs": ["matches:array", "source_refs:array", "applicability:string"],
    "errors": ["422 工况字段不完整", "503 检索服务不可用，保留用户输入"]
  }],
  "data_structures": [{
    "id": "DS1", "name": "工艺建议记录", "purpose": "保存建议、出处和适用边界",
    "storage": "PostgreSQL；来源数组使用 JSONB",
    "fields": [
      {"name": "suggestion_id", "type": "string", "required": true, "description": "建议稳定标识"},
      {"name": "scenario_id", "type": "string", "required": true, "description": "引用发现阶段场景 ID"},
      {"name": "source_refs", "type": "array<string>", "required": true, "description": "原始出处定位列表"}
    ],
    "invariants": ["source_refs 至少一条", "scenario_id 必须存在于 discovery.json"]
  }],
  "technology_decisions": [{
    "id": "TD1", "topic": "案例匹配引擎",
    "options": [
      {"name": "结构化检索+规则排序", "pros": ["出处明确", "适用范围可解释"], "cons": ["依赖字段治理"]},
      {"name": "通用向量检索", "pros": ["非结构化文本接入快"], "cons": ["适用边界解释较弱"]}
    ],
    "selected": "结构化检索+规则排序",
    "rationale": "SP1 在相同样本和口径下满足当前建议目标，且更符合出处与适用范围要求",
    "status": "selected"
  }],
  "assumptions": [],
  "open_questions": ["70% 有用率是否作为正式验收线？"]
}
```

**预研门槛**：`risks` 与 `spikes` 必须是数组；每个 `risk_level=high` 的风险至少关联一个 spike。spike 必须包含问题、方法、执行计划、量化成功标准、关联选型和状态；`completed` 必须有包含 `source/summary/result` 的真实证据及 `decision_impact`，结果只能为 `pass/fail/inconclusive`。关联 spike 未完成的选型不得为 `selected`；`architecture.status=final` 时，全部高风险关联 spike 必须完成，且所有技术选型必须为 `selected`。预研未完成时可登记 `draft` 工件，但不得宣称架构已定稿。

**设计门槛**：基线固定引用三个上游工件；模块至少一个，ID 唯一，依赖有效且无环，全部 must 需求分配到模块。接口至少一条，提供方/消费方引用有效模块或 `external`，并包含契约、输入、输出和错误语义。数据结构至少一个，每个字段包含名称、类型、布尔必填性和说明。每项关键选型至少比较两个候选，`selected` 必须匹配候选，状态为 `provisional/selected`。模块引用的需求、接口和数据结构必须存在。

## 7. 设计验证：validation.json

**输入**：`analysis.json`、`concept.json`、`scenario_maps` 登记的全部场景地图、`interaction.json`、`technical_design.json`；原型或可运行产品；访谈、可用性测试、专家走查、日志等证据。技术专家会审继承模块、接口、数据结构、技术风险与 spike 结论。专家会审使用同一版冻结工件，真实多 Agent 模式下各评审者在提交前不得读取其他评审者的发现。

**输出**：`validation.json`、`validation.md`。其中 `expert_review` 显式记录执行模式、五类专家独立发现、主评审去重与冲突仲裁；AI 会审不能冒充真实用户测试。

```json
{
  "stage": "design_validation",
  "project": "示例项目",
  "objectives": ["验证工艺工程师能否理解建议依据并完成试样记录"],
  "success_criteria": ["核心任务完成率≥80%（建议目标，待确认）", "无开放 blocker"],
  "test_cases": [{
    "id": "V1", "scenario_id": "S1", "feature": "带出处工艺建议", "task_flow_id": "T1",
    "steps": ["给定缺陷工况", "获取建议", "打开出处", "记录试样"],
    "expected": "无需协助完成，并能说明建议适用边界",
    "metric": "任务完成率、完成时长、出处查找成功率"
  }],
  "expert_review": {
    "mode": "single_agent_roleplay",
    "status": "completed",
    "rationale": "当前运行环境无子 Agent 能力，按五个角色依次模拟，不宣称独立多 Agent",
    "reviewers": [
      {
        "id": "ER-DOMAIN", "role": "domain", "name": "领域专家",
        "scope": ["工艺正确性", "适用边界"], "status": "completed",
        "independence": "roleplay", "summary": "发现适用范围展示不足",
        "findings": [{
          "id": "ERF-D1", "severity": "major", "description": "适用范围可能被参数建议掩盖",
          "artifact_refs": ["concept.json#task_flows", "interaction.json#pages"],
          "related_stage": "interaction_design", "recommendation": "把适用范围移到参数建议之前"
        }]
      },
      {
        "id": "ER-PRODUCT", "role": "product", "name": "产品专家",
        "scope": ["价值主张", "需求覆盖"], "status": "completed",
        "independence": "roleplay", "summary": "未发现新增问题", "findings": []
      },
      {
        "id": "ER-INTERACTION", "role": "interaction", "name": "交互专家",
        "scope": ["任务流", "异常状态"], "status": "completed",
        "independence": "roleplay", "summary": "未发现新增问题", "findings": []
      },
      {
        "id": "ER-TECHNICAL", "role": "technical", "name": "技术专家",
        "scope": ["可实现性", "数据与接口风险"], "status": "completed",
        "independence": "roleplay", "summary": "未发现新增问题", "findings": []
      },
      {
        "id": "ER-QA", "role": "qa", "name": "测试专家",
        "scope": ["用例覆盖", "可判定性"], "status": "completed",
        "independence": "roleplay", "summary": "未发现新增问题", "findings": []
      }
    ],
    "aggregation": {
      "summary": "主评审去重后采纳一项交互问题，尚未进行真实用户测试",
      "decisions": [{
        "action": "accept", "source_finding_ids": ["ERF-D1"],
        "target_finding_id": "VF1", "rationale": "依据明确且影响核心任务"
      }],
      "conflicts": []
    }
  },
  "evidence": [{
    "id": "VE-AI1", "method": "ai_expert_review", "source": "validation.json#expert_review",
    "summary": "单 Agent 五角色模拟会审记录", "result_ids": ["V1"]
  }],
  "findings": [{
    "id": "VF1", "severity": "major", "description": "适用范围可能被用户忽略",
    "evidence_ids": ["VE-AI1"], "source_finding_ids": ["ERF-D1"],
    "related_stage": "interaction_design", "recommendation": "把适用范围移到参数建议之前", "status": "open"
  }],
  "result": {"status": "not_run", "summary": "已完成 AI 设计会审，但尚无真实验证执行证据"},
  "assumptions": [],
  "open_questions": []
}
```

**会审模式与独立性门槛**：

- `multi_agent`：运行环境确实提供子 Agent 时使用；已完成评审的每个角色必须填写唯一、真实的 `agent_id`，`independence=independent_agent`。不得编造 ID；没有真实子 Agent 能力时降级为 `single_agent_roleplay`。
- `single_agent_roleplay`：同一 Agent 依次模拟五个角色，`independence=roleplay`，不得填写 `agent_id` 或宣称独立多 Agent。已完成 AI 会审必须在 `evidence` 登记 `method=ai_expert_review`。
- `human_panel`：人工专家组评审，`independence=human`，完成时填写 `participant_ref`，并登记 `human_expert_review` 或 `expert_walkthrough` 证据。
- 不适用时统一写 `mode=not_applicable`、`status=not_applicable`、非空 `rationale` 和空 `reviewers`，避免无意义会审。

非不适用会审默认且必须覆盖 `domain/product/interaction/technical/qa` 五类角色，每角色有独立范围、状态和原始发现数组。整体 `completed` 时五名评审者均须完成并写摘要；真实多 Agent 评审提交前不得共享彼此结论。原始发现必须包含 `artifact_refs`，指明审查依据，不能把模型意见伪装成用户事实。

**汇总与溯源门槛**：会审完成时 `aggregation` 必填。每条原始发现必须且只能在 `decisions` 中处置一次：`accept/reject` 各引用一条，`merge` 至少两条；接受或合并必须指向有效 `target_finding_id`，驳回不得指定主发现。主 `findings[].source_finding_ids` 必须与接受/合并决策的回链集合完全一致。意见冲突用 `conflicts` 记录至少两条来源发现、仲裁结论和理由，不能静默取舍。

**验证门槛**：目标、通过标准、用例非空；每条用例包含 `scenario_id`、特性、任务流、步骤、预期和指标；全部场景故事地图的 must 特性按“场景＋特性”覆盖，交互所有任务流均被覆盖。`evidence` 的 `id/method/summary/source` 均必填。`result.status`：

- `not_run`：只有计划或 AI 设计会审，尚无真实验证执行证据；允许完成“验证方案”交接，但不能宣称验证通过。
- `passed`：有非 AI 会审的真实验证证据且无开放 blocker；只有 `ai_expert_review` 证据时禁止此状态。
- `conditional`：有非 AI 会审的真实验证证据，带明确修订/复测条件；只有 `ai_expert_review` 证据时禁止此状态。
- `failed`：证据表明关键目标未达到。

问题 `severity` 为 `blocker/major/minor`；`related_stage` 必须是六阶段英文 ID 之一；`status` 为 `open/resolved/accepted`。证据、主发现和原始专家发现的 ID 均不得重复，证据引用必须有效。

## 8. project_flow.json 与自动补前置

`project_flow.json` 只能由 `scripts/flow.py` 修改。每阶段记录 `status`、完成时间、工件哈希、输入指纹；主流程据此判定：

1. 从目标阶段向前检查，不检查目标之后的阶段。
2. 有效 `completed` 跳过；其余状态进入 `execution_plan`。
3. 上游工件变化会使全部下游 `stale`；越级完成登记会被拒绝。
4. 已有工件不会仅因存在就通过；先执行字段与引用校验，再 `complete` 登记。
5. 验证发现问题后 `reopen` 最早受影响阶段，再从该阶段向后补建/修订。
6. 阶段“完成”表示工件达到交接门槛，不等于假设已证实，也不等于验证通过。
7. 概念设计工件指纹动态包含每个场景的旅程图和故事地图 JSON；新增场景会暴露缺失地图，任一地图修改会使概念阶段变为 `modified` 并传播到下游。
