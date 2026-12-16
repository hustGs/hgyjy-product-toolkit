#!/usr/bin/env python3
"""把六阶段 JSON 工件确定性渲染为 Markdown 审阅稿。"""

import argparse
import json


def load(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def bullets(items):
    if not items:
        return ["- 无"]
    result = []
    for item in items:
        if isinstance(item, dict):
            summary = item.get("statement") or item.get("summary") or item.get("description") or item.get("decision") or item.get("name") or item.get("id") or json.dumps(item, ensure_ascii=False)
            result.append(f"- {summary}")
        else:
            result.append(f"- {item}")
    return result


def table(headers, rows):
    def clean(value):
        if isinstance(value, (list, dict)):
            value = json.dumps(value, ensure_ascii=False)
        return str(value if value is not None else "").replace("|", "\\|").replace("\n", "<br>")
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    lines += ["| " + " | ".join(clean(v) for v in row) + " |" for row in rows]
    return lines or ["无"]


def discovery(data):
    def inline(value):
        if isinstance(value, list):
            return "、".join(str(v) for v in value)
        if isinstance(value, dict):
            return json.dumps(value, ensure_ascii=False)
        return str(value if value is not None else "")

    lines = ["## 业务目标", "", data.get("business_goal", ""), "", "## 研究组织", ""]
    methods = (
        ("user_interviews", "用户访谈"),
        ("field_observation", "现场观察"),
        ("competitor_analysis", "竞品分析"),
        ("telemetry_analysis", "数据埋点分析"),
    )
    field_labels = {
        "participants": "招募/样本", "guide": "访谈提纲", "sites": "观察场景/地点",
        "observation_points": "观察点", "targets": "竞品/替代方案", "dimensions": "比较维度",
        "questions": "分析问题", "events": "事件/指标", "data_window": "数据窗口",
    }
    plan = data.get("research_plan", {})
    if not isinstance(plan, dict):
        plan = {}
    research_rows = []
    for key, label in methods:
        item = plan.get(key, {})
        if not isinstance(item, dict):
            item = {}
        details = []
        for field, value in item.items():
            if field in ("status", "objective", "evidence_ids", "rationale") or value in (None, "", []):
                continue
            details.append(f"{field_labels.get(field, field)}：{inline(value)}")
        research_rows.append((label, item.get("status", "未登记"), item.get("objective"),
                              "；".join(details), inline(item.get("evidence_ids", [])), item.get("rationale")))
    lines += table(["方法", "状态", "研究目标", "执行安排", "证据", "不适用理由"], research_rows)

    personas = data.get("personas")
    old_personas = not isinstance(personas, list) and isinstance(data.get("target_users"), list)
    if old_personas:
        personas = data.get("target_users")
        lines += ["", "> 旧格式草稿：`target_users` 仅作为画像来源；完成登记前须补齐 `research_plan/personas/scenarios/jtbd/pain_points`。"]
    if not isinstance(personas, list):
        personas = []
    lines += ["", "## 用户画像", ""]
    lines += table(["画像", "角色", "处境", "目标", "行为特征", "证据", "属性"], [
        (p.get("name"), p.get("role"), p.get("context"), p.get("goals"), p.get("behaviors"),
         p.get("evidence_ids"), p.get("evidence")) for p in personas
    ])
    lines += ["", "## 使用场景清单", ""]
    lines += table(["ID", "场景", "画像", "触发", "环境/处境", "目标", "频率", "关键程度", "证据", "属性"], [
        (s.get("id"), s.get("name"), s.get("actor"), s.get("trigger"), s.get("context"), s.get("goal"),
         s.get("frequency"), s.get("criticality"), s.get("evidence_ids"), s.get("factuality"))
        for s in data.get("scenarios", []) if isinstance(s, dict)
    ])
    lines += ["", "## JTBD（用户任务陈述）", ""]
    lines += table(["ID", "画像", "场景", "当……时", "我想要……", "以便……", "任务陈述", "证据", "属性"], [
        (j.get("id"), j.get("persona"), j.get("scenario_id"), j.get("when"), j.get("want"), j.get("so_that"),
         j.get("statement"), j.get("evidence_ids"), j.get("factuality"))
        for j in data.get("jtbd", []) if isinstance(j, dict)
    ])
    lines += ["", "## 痛点清单", ""]
    lines += table(["ID", "痛点", "画像", "场景", "严重度", "频率", "当前替代方案", "证据", "属性"], [
        (p.get("id"), p.get("statement"), p.get("persona"), p.get("scenario_id"), p.get("severity"),
         p.get("frequency"), p.get("current_alternative"), p.get("evidence_ids"), p.get("factuality"))
        for p in data.get("pain_points", []) if isinstance(p, dict)
    ])
    lines += ["", "## 证据台账", ""]
    lines += table(["ID", "摘要", "来源类型", "来源", "属性"], [(e.get("id"), e.get("summary"), e.get("source_type"), e.get("source"), e.get("factuality")) for e in data.get("evidence", [])])
    lines += ["", "## 机会点", ""]
    lines += table(["ID", "机会点", "关联痛点", "证据", "旅程阶段"], [(o.get("id"), o.get("statement"), o.get("pain_ids"), o.get("evidence_ids"), o.get("journey_stages")) for o in data.get("opportunities", [])])
    scope = data.get("scope", {})
    lines += ["", "## 范围", "", "### 范围内", ""] + bullets(scope.get("in")) + ["", "### 范围外", ""] + bullets(scope.get("out"))
    return lines


def mermaid_tree(nodes):
    nodes = [n for n in nodes if isinstance(n, dict) and n.get("id")]
    aliases = {n.get("id"): f"N{i}" for i, n in enumerate(nodes)}
    lines = ["```mermaid", "flowchart TD"]
    for node in nodes:
        label = str(node.get("label", node.get("id"))).replace('"', "'").replace("\n", " ")
        lines.append(f'    {aliases[node.get("id")]}["{label}"]')
    for node in nodes:
        parent = node.get("parent")
        if parent in aliases:
            lines.append(f"    {aliases[parent]} --> {aliases[node.get('id')]}")
    lines.append("```")
    return lines


def mermaid_flow(steps):
    lines = ["```mermaid", "flowchart LR"]
    for i, step in enumerate(steps):
        label = str(step).replace('"', "'").replace("\n", " ")
        lines.append(f'    S{i}["{label}"]')
        if i:
            lines.append(f"    S{i - 1} --> S{i}")
    lines.append("```")
    return lines


def analysis(data):
    lines = ["## PRD 骨架", "", "### 基线", "", f"需求发现：{data.get('baseline', {}).get('discovery', '')}；版本：{data.get('baseline', {}).get('version', '未指定')}", ""]
    lines += ["### 目标用户", ""]
    lines += table(["画像", "优先级", "核心需要"], [(u.get("persona"), u.get("priority"), u.get("needs")) for u in data.get("target_users", [])])
    value = data.get("value_proposition", {})
    lines += ["", "### 核心价值主张", ""]
    lines += table(["要素", "内容"], [
        ("目标用户", value.get("for_who")), ("用户需要", value.get("need")),
        ("产品方案", value.get("solution")), ("核心收益", value.get("benefit")),
        ("差异/替代优势", value.get("differentiation")),
    ])
    scope = data.get("scope", {})
    lines += ["", "### 边界：做什么", ""] + bullets(scope.get("in")) + ["", "### 边界：不做什么", ""] + bullets(scope.get("out"))
    lines += ["", "## 需求优先级表", ""]
    lines += table(["ID", "需求", "目标用户", "需求陈述", "价值", "优先级", "版本", "验收草案"], [
        (r.get("id"), r.get("name"), r.get("target_user"), r.get("statement"), r.get("value"),
         r.get("priority"), r.get("release"), r.get("acceptance_ids")) for r in data.get("requirements", [])
    ])
    lines += ["", "## 验收标准草案", ""]
    lines += table(["ID", "标准", "指标", "目标值", "来源", "状态"], [(a.get("id"), a.get("statement"), a.get("metric"), a.get("target"), a.get("source"), a.get("status")) for a in data.get("acceptance", [])])
    for title, field in (("关键决策", "decisions"), ("依赖", "dependencies"), ("风险", "risks")):
        lines += ["", f"## {title}", ""] + bullets(data.get(field))
    return lines


def concept(data):
    lines = ["## 设计目标", ""] + bullets(data.get("design_goals")) + ["", "## 设计原则", ""] + bullets(data.get("principles"))
    lines += ["", "## 候选概念", ""]
    lines += table(["ID", "名称", "选定", "摘要", "理由"], [(c.get("id"), c.get("name"), "是" if c.get("selected") else "否", c.get("summary"), c.get("rationale")) for c in data.get("concepts", [])])
    functional = data.get("functional_architecture", [])
    lines += ["", "## 功能架构图", ""]
    lines += mermaid_tree(functional) + ["", "### 功能节点与需求覆盖", ""]
    lines += table(["ID", "名称", "父节点", "用途", "关联需求"], [(n.get("id"), n.get("label"), n.get("parent"), n.get("purpose"), n.get("requirement_ids")) for n in functional])
    ia = data.get("information_architecture", [])
    lines += ["", "## 信息架构图", ""]
    lines += mermaid_tree(ia) + ["", "### 信息节点", ""]
    lines += table(["ID", "名称", "父节点", "用途"], [(n.get("id"), n.get("label"), n.get("parent"), n.get("purpose")) for n in ia])
    flows = data.get("task_flows", [])
    lines += ["", "## 核心流程图", ""]
    lines += table(["ID", "名称", "场景", "角色", "触发", "步骤", "异常"], [(f.get("id"), f.get("name"), f.get("scenario_id"), f.get("actor"), f.get("trigger"), f.get("steps"), f.get("exceptions")) for f in flows])
    for flow in flows:
        lines += ["", f"### {flow.get('id', '')}｜{flow.get('name', '')}", ""] + mermaid_flow(flow.get("steps", []))
    lines += ["", "## 场景—旅程图—故事地图", "", "每个使用场景严格对应一张用户旅程图，每张旅程图严格对应一张用户故事地图。", ""]
    lines += table(["场景ID", "用户旅程图 JSON", "旅程图 HTML", "用户故事地图 JSON", "故事地图 HTML"], [
        (m.get("scenario_id"), m.get("journey_map"), m.get("journey_html"),
         m.get("story_map"), m.get("story_html")) for m in data.get("scenario_maps", [])
    ])
    prototype = data.get("concept_prototype", {})
    lines += ["", "## 概念原型（草图/纸面原型）", "", f"形式：{prototype.get('format', '')}"]
    for screen in prototype.get("screens", []):
        lines += ["", f"### {screen.get('id', '')}｜{screen.get('name', '')}", "", screen.get("purpose", ""), "", "```text", "+------------------------------------------------+", f"| {screen.get('name', '')}"]
        lines += ["+------------------------------------------------+"]
        lines += [f"| • {element}" for element in screen.get("elements", [])]
        lines += ["+------------------------------------------------+", "```"]
    lines += ["", "### 原型说明", ""] + bullets(prototype.get("notes"))
    lines += ["", "## 需求溯源", ""]
    lines += table(["来源", "概念元素", "验证提示"], [(t.get("source"), t.get("concept_element"), t.get("validation_hint")) for t in data.get("traceability", [])])
    return lines


def interaction(data):
    lines = ["## 平台与交互对象", "", data.get("platform", ""), "", "## 页面清单", ""]
    lines += table(["ID", "页面", "用途", "主动作"], [(p.get("id"), p.get("name"), p.get("purpose"), p.get("primary_action")) for p in data.get("pages", [])])
    lines += ["", "## 交互流", ""]
    lines += table(["ID", "任务流", "步骤"], [(f.get("id"), f.get("task_flow_id"), f.get("steps")) for f in data.get("flows", [])])
    lines += ["", "## 页面状态", ""]
    lines += table(["页面", "状态", "内容", "用户动作"], [(s.get("page_id"), s.get("state"), s.get("content"), s.get("action")) for s in data.get("states", [])])
    lines += ["", "## 组件", ""] + bullets(data.get("components"))
    lines += ["", "## 溯源", ""] + bullets(data.get("traceability"))
    prototype = data.get("prototype", {})
    if prototype:
        lines += ["", "## 原型", "", f"文件：{prototype.get('file', '未指定')}；状态：{prototype.get('status', '未指定')}"]
    return lines


def technical_solution(data):
    baseline = data.get("baseline", {})
    lines = ["## 设计基线与范围", "",
             f"需求分析：`{baseline.get('analysis', '')}`；概念设计：`{baseline.get('concept', '')}`；交互设计：`{baseline.get('interaction', '')}`", "",
             "### 设计范围", ""] + bullets(data.get("design_scope"))
    lines += ["", "### 技术约束", ""] + bullets(data.get("constraints"))

    lines += ["", "## 可行性预研（先于架构定稿）", "", "### 技术风险", ""]
    lines += table(["ID", "风险", "等级", "缓解措施"], [
        (r.get("id"), r.get("statement"), r.get("risk_level"), r.get("mitigation"))
        for r in data.get("risks", []) if isinstance(r, dict)
    ])
    lines += ["", "### Spike／原型验证", ""]
    lines += table(["ID", "风险", "问题", "方法", "计划", "成功标准", "关联选型", "状态", "证据", "决策影响"], [
        (s.get("id"), s.get("risk_id"), s.get("question"), s.get("method"), s.get("plan"),
         s.get("success_criteria"), s.get("decision_ids"), s.get("status"), s.get("evidence"),
         s.get("decision_impact")) for s in data.get("spikes", []) if isinstance(s, dict)
    ])

    architecture = data.get("architecture", {})
    modules = architecture.get("modules", [])
    lines += ["", "## 概要设计", "",
              f"架构状态：**{architecture.get('status', '')}**；架构风格：{architecture.get('style', '')}", "",
              architecture.get("rationale", ""), "", "### 模块架构图", ""]
    aliases = {m.get("id"): f"M{i}" for i, m in enumerate(modules) if m.get("id")}
    lines += ["```mermaid", "flowchart TD"]
    for module in modules:
        if module.get("id") in aliases:
            label = str(module.get("name", module.get("id"))).replace('"', "'").replace("\n", " ")
            lines.append(f'    {aliases[module.get("id")]}["{label}"]')
    for module in modules:
        for dependency in module.get("dependencies", []):
            if dependency in aliases and module.get("id") in aliases:
                lines.append(f"    {aliases[dependency]} --> {aliases[module.get('id')]}")
    lines += ["```", "", "### 模块划分", ""]
    lines += table(["ID", "模块", "职责", "依赖", "关联需求", "接口", "数据结构"], [
        (m.get("id"), m.get("name"), m.get("responsibility"), m.get("dependencies"),
         m.get("requirement_ids"), m.get("interface_ids"), m.get("data_structure_ids")) for m in modules
    ])

    lines += ["", "## 详细设计", "", "### 接口定义", ""]
    lines += table(["ID", "接口", "类型", "提供方", "消费方", "契约", "输入", "输出", "错误语义"], [
        (i.get("id"), i.get("name"), i.get("type"), i.get("provider"), i.get("consumer"),
         i.get("contract"), i.get("inputs"), i.get("outputs"), i.get("errors"))
        for i in data.get("interfaces", [])
    ])
    lines += ["", "### 数据结构", ""]
    for structure in data.get("data_structures", []):
        lines += ["", f"#### {structure.get('id', '')}｜{structure.get('name', '')}", "",
                  f"用途：{structure.get('purpose', '')}；存储：{structure.get('storage', '')}", ""]
        lines += table(["字段", "类型", "必填", "说明"], [
            (f.get("name"), f.get("type"), "是" if f.get("required") else "否", f.get("description"))
            for f in structure.get("fields", [])
        ])
        lines += ["", "关键不变量："] + bullets(structure.get("invariants"))

    lines += ["", "## 技术选型记录", ""]
    decision_rows = []
    for decision in data.get("technology_decisions", []):
        for option in decision.get("options", []):
            decision_rows.append((decision.get("id"), decision.get("topic"), option.get("name"),
                                  "是" if option.get("name") == decision.get("selected") else "否",
                                  option.get("pros"), option.get("cons"), decision.get("status"),
                                  decision.get("rationale")))
    lines += table(["ID", "决策点", "候选", "选择", "优点", "缺点", "状态", "理由"], decision_rows)
    return lines


def validation(data):
    lines = ["## 验证目标", ""] + bullets(data.get("objectives")) + ["", "## 通过标准", ""] + bullets(data.get("success_criteria"))
    lines += ["", "## 测试用例", ""]
    lines += table(["ID", "场景", "特性", "任务流", "步骤", "预期", "指标"], [(c.get("id"), c.get("scenario_id"), c.get("feature"), c.get("task_flow_id"), c.get("steps"), c.get("expected"), c.get("metric")) for c in data.get("test_cases", [])])

    review = data.get("expert_review", {})
    lines += ["", "## 多角色专家会审", "",
              "> AI 专家会审属于设计审查，不是用户测试；`ai_expert_review` 不能单独支撑 `passed/conditional`。", "",
              f"模式：**{review.get('mode', '未登记')}**；状态：**{review.get('status', '未登记')}**"]
    if review.get("rationale"):
        lines += ["", f"不适用/模式说明：{review.get('rationale')}"]
    reviewers = review.get("reviewers", [])
    if reviewers:
        lines += ["", "### 独立评审", ""]
        lines += table(["评审者", "角色", "范围", "执行标识", "独立性", "状态", "摘要"], [
            (r.get("id"), r.get("name") or r.get("role"), r.get("scope"),
             r.get("agent_id") or r.get("participant_ref") or "—",
             r.get("independence"), r.get("status"), r.get("summary")) for r in reviewers
        ])
        for reviewer in reviewers:
            raw_findings = reviewer.get("findings", [])
            if not raw_findings:
                continue
            lines += ["", f"### {reviewer.get('name') or reviewer.get('role')}｜原始发现", ""]
            lines += table(["ID", "严重度", "发现", "审查依据", "回流阶段", "建议"], [
                (f.get("id"), f.get("severity"), f.get("description"), f.get("artifact_refs"),
                 f.get("related_stage"), f.get("recommendation")) for f in raw_findings
            ])
    aggregation = review.get("aggregation", {})
    if aggregation:
        lines += ["", "### 主评审汇总与冲突仲裁", "", aggregation.get("summary", "")]
        lines += ["", "#### 原始发现处置", ""]
        lines += table(["动作", "原始发现", "主发现", "理由"], [
            (d.get("action"), d.get("source_finding_ids"), d.get("target_finding_id") or "—", d.get("rationale"))
            for d in aggregation.get("decisions", [])
        ])
        lines += ["", "#### 冲突仲裁", ""]
        lines += table(["ID", "冲突来源", "仲裁结论", "理由"], [
            (c.get("id"), c.get("source_finding_ids"), c.get("resolution"), c.get("rationale"))
            for c in aggregation.get("conflicts", [])
        ])

    lines += ["", "## 证据", ""]
    lines += table(["ID", "方法", "来源", "摘要"], [(e.get("id"), e.get("method"), e.get("source"), e.get("summary")) for e in data.get("evidence", [])])
    lines += ["", "## 发现与回流", ""]
    lines += table(["ID", "严重度", "问题", "证据", "专家来源", "回流阶段", "建议", "状态"], [
        (f.get("id"), f.get("severity"), f.get("description"), f.get("evidence_ids"),
         f.get("source_finding_ids"), f.get("related_stage"), f.get("recommendation"), f.get("status"))
        for f in data.get("findings", [])
    ])
    result = data.get("result", {})
    lines += ["", "## 结论", "", f"状态：**{result.get('status', '')}**", "", result.get("summary", "")]
    return lines


RENDERERS = {
    "requirement_discovery": ("需求发现", "discovery.json", discovery),
    "requirement_analysis": ("需求分析", "analysis.json", analysis),
    "concept_design": ("概念设计", "concept.json", concept),
    "interaction_design": ("交互设计", "interaction.json", interaction),
    "technical_solution_design": ("技术方案设计", "technical_design.json", technical_solution),
    "design_validation": ("设计验证", "validation.json", validation),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    data = load(args.input)
    stage = data.get("stage")
    if stage not in RENDERERS:
        raise SystemExit(f"未知 stage: {stage}")
    title, expected, renderer = RENDERERS[stage]
    lines = [f"# {data.get('project', '')}｜{title}", "", f"> 来源工件：`{expected}`；JSON 是单一事实源，本文件仅供审阅。", ""]
    lines += renderer(data)
    for title, field in (("假设（待验证，不视为事实）", "assumptions"), ("待解决问题", "open_questions")):
        lines += ["", f"## {title}", ""] + bullets(data.get(field))
    with open(args.output, "w", encoding="utf-8") as f:
        f.write("\n".join(lines).rstrip() + "\n")
    print(f"[OK] 已渲染 {args.output}")


if __name__ == "__main__":
    main()
