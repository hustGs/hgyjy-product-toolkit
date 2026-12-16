#!/usr/bin/env python3
"""产品主流程状态、前置依赖与工件门槛校验。仅使用 Python 标准库。"""

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import sys
import tempfile

STATE_FILE = "project_flow.json"
STAGES = [
    {"id": "requirement_discovery", "name": "需求发现", "skill": "hgyjy-requirement-discovery",
     "artifacts": ["discovery.json"]},
    {"id": "requirement_analysis", "name": "需求分析", "skill": "hgyjy-requirement-analysis",
     "artifacts": ["analysis.json"]},
    {"id": "concept_design", "name": "概念设计", "skill": "hgyjy-concept-design",
     "artifacts": ["concept.json"]},
    {"id": "interaction_design", "name": "交互设计", "skill": "hgyjy-interaction-design",
     "artifacts": ["interaction.json"]},
    {"id": "technical_solution_design", "name": "技术方案设计", "skill": "hgyjy-technical-solution-design",
     "artifacts": ["technical_design.json"]},
    {"id": "design_validation", "name": "设计验证", "skill": "hgyjy-design-validation",
     "artifacts": ["validation.json"]},
]
STAGE_MAP = {s["id"]: s for s in STAGES}
STAGE_IDS = [s["id"] for s in STAGES]
OPTIONAL_ARTIFACTS = {
    "requirement_discovery": ["discovery.md"],
    "requirement_analysis": ["analysis.md"],
    "concept_design": ["concept.md", "concept_prototype.html"],
    "interaction_design": ["interaction.md", "prototype.html"],
    "technical_solution_design": ["technical_design.md"],
    "design_validation": ["validation.md"],
}
SCENARIO_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
EXPERT_ROLES = {
    "domain": "领域专家",
    "product": "产品专家",
    "interaction": "交互专家",
    "technical": "技术专家",
    "qa": "测试专家",
}
EXPERT_MODES = {"multi_agent", "single_agent_roleplay", "human_panel", "not_applicable"}
REVIEW_STATUSES = {"planned", "in_progress", "completed", "not_applicable"}
AI_REVIEW_METHOD = "ai_expert_review"


def scenario_paths(scenario_id):
    """一个场景固定绑定一张旅程图和一张故事地图。"""
    base = f"scenarios/{scenario_id}"
    return {
        "journey_map": f"{base}/journey_map.json",
        "journey_html": f"{base}/journey_map.html",
        "story_map": f"{base}/story_map.json",
        "story_html": f"{base}/story_map.html",
    }


def scenario_map_entries(root):
    """从需求发现场景清单生成地图清单；concept.json 只登记，不另造场景。"""
    try:
        discovery = read_json(os.path.join(root, "discovery.json"))
    except (OSError, json.JSONDecodeError):
        return []
    if not isinstance(discovery, dict):
        return []
    result = []
    for scenario in discovery.get("scenarios", []):
        if not isinstance(scenario, dict):
            continue
        scenario_id = scenario.get("id")
        if not isinstance(scenario_id, str) or not SCENARIO_ID_RE.fullmatch(scenario_id):
            continue
        item = {"scenario_id": scenario_id, "actor": scenario.get("actor"),
                "name": scenario.get("name")}
        item.update(scenario_paths(scenario_id))
        result.append(item)
    return result


def stage_artifact_names(root, stage_id, include_optional=False):
    names = list(STAGE_MAP[stage_id]["artifacts"])
    entries = scenario_map_entries(root) if stage_id == "concept_design" else []
    for entry in entries:
        names += [entry["journey_map"], entry["story_map"]]
    if include_optional:
        names += list(OPTIONAL_ARTIFACTS[stage_id])
        for entry in entries:
            names += [entry["journey_html"], entry["story_html"]]
    return list(dict.fromkeys(names))


def now():
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()


def read_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def atomic_json(path, data):
    directory = os.path.dirname(os.path.abspath(path)) or "."
    fd, tmp = tempfile.mkstemp(prefix=".flow-", suffix=".json", dir=directory)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.write("\n")
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def digest_bytes(parts):
    h = hashlib.sha256()
    for label, payload in parts:
        h.update(label.encode("utf-8"))
        h.update(b"\0")
        h.update(payload)
        h.update(b"\0")
    return h.hexdigest()


def file_hash(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def artifact_hashes(root, stage_id, required_only=False):
    names = stage_artifact_names(root, stage_id, include_optional=not required_only)
    result = {}
    for name in names:
        path = os.path.join(root, name)
        if os.path.isfile(path):
            result[name] = file_hash(path)
    return result


def artifact_fingerprint(root, stage_id):
    hashes = artifact_hashes(root, stage_id, required_only=True)
    return digest_bytes([(name, bytes.fromhex(hashes[name])) for name in sorted(hashes)])


def input_fingerprint(root, state, stage_id):
    index = STAGE_IDS.index(stage_id)
    if index == 0:
        project = state.get("project", {})
        return digest_bytes([
            ("project", project.get("name", "").encode("utf-8")),
            ("brief", project.get("brief", "").encode("utf-8")),
        ])
    parts = []
    for previous in STAGES[:index]:
        for name in stage_artifact_names(root, previous["id"]):
            path = os.path.join(root, name)
            parts.append((previous["id"] + "/" + name,
                          open(path, "rb").read() if os.path.isfile(path) else b"<missing>"))
    return digest_bytes(parts)


def text(value):
    return isinstance(value, str) and bool(value.strip())


def list_of_dicts(value):
    return isinstance(value, list) and all(isinstance(x, dict) for x in value)


def require_fields(data, fields, label, errors):
    for field in fields:
        if field not in data:
            errors.append(f"{label} 缺字段 {field}")


def validate_common(data, stage_id, errors):
    if not isinstance(data, dict):
        errors.append("工件根节点必须是 JSON 对象")
        return
    if data.get("stage") != stage_id:
        errors.append(f"stage 必须为 {stage_id}")
    if not text(data.get("project")):
        errors.append("project 不能为空")
    for field in ("assumptions", "open_questions"):
        if not isinstance(data.get(field), list):
            errors.append(f"{field} 必须是数组（无内容时使用 []）")


def validate_journey(path, label, errors, expected_scenario=None, expected_actor=None):
    try:
        data = read_json(path)
    except (OSError, json.JSONDecodeError) as ex:
        errors.append(f"{label} 不可读: {ex}")
        return None
    if not isinstance(data, dict):
        errors.append(f"{label} 根节点必须是对象")
        return None
    journey = data.get("journey", {})
    for field in ("name", "persona", "scenario", "expectations"):
        if not text(journey.get(field)):
            errors.append(f"{label}: journey.{field} 不能为空")
    if expected_scenario and journey.get("scenario_id") != expected_scenario:
        errors.append(f"{label}: journey.scenario_id 必须为 {expected_scenario}，不得复用其他场景的旅程图")
    if expected_actor and journey.get("persona") != expected_actor:
        errors.append(f"{label}: journey.persona 必须与场景 {expected_scenario} 的 actor 一致")
    stages = data.get("stages")
    if not isinstance(stages, list) or not stages:
        errors.append(f"{label}: 至少需要一个阶段")
        return data
    names = []
    for i, stage in enumerate(stages):
        stage_label = f"{label}: stages[{i}]"
        if not isinstance(stage, dict):
            errors.append(stage_label + " 必须是对象")
            continue
        if not text(stage.get("name")) or not text(stage.get("goal")):
            errors.append(stage_label + " name/goal 不能为空")
        names.append(stage.get("name"))
        for field in ("actions", "touchpoints", "thoughts", "pain_points", "opportunities"):
            if not isinstance(stage.get(field), list):
                errors.append(f"{stage_label}.{field} 必须是数组")
        if stage.get("evidence") not in ("fact", "hypothesis"):
            errors.append(stage_label + ".evidence 必须为 fact/hypothesis")
        if stage.get("emotion") not in (-2, -1, 0, 1, 2, None):
            errors.append(stage_label + ".emotion 非法")
    if len(names) != len(set(names)):
        errors.append(f"{label}: 阶段名不可重复")
    moments = data.get("moments")
    if not isinstance(moments, list) or not moments or any(not text(m) for m in moments):
        errors.append(f"{label}: moments 至少一条，必须定位 Moments of Truth")
    return data


def story_features(story):
    result = []
    for journey in story.get("journeys", []):
        for feature in journey.get("features", []):
            result.append((journey.get("name", ""), feature))
        for behavior in journey.get("behaviors", []):
            for feature in behavior.get("features", []):
                result.append((journey.get("name", ""), feature))
    return result


def validate_story(path, label, errors, expected_scenario=None, expected_journey=None):
    try:
        story = read_json(path)
    except (OSError, json.JSONDecodeError) as ex:
        errors.append(f"{label} 不可读: {ex}")
        return None
    if not isinstance(story, dict):
        errors.append(f"{label} 根节点必须是对象")
        return None
    if expected_scenario and story.get("scenario_id") != expected_scenario:
        errors.append(f"{label}: scenario_id 必须为 {expected_scenario}，一张故事地图只能绑定一个场景")
    if expected_journey and story.get("source_journey") != expected_journey:
        errors.append(f"{label}: source_journey 必须为「{expected_journey}」，且只能由同目录旅程图导入")
    requirement = story.get("requirement", {})
    for field in ("name", "source", "scenario", "pain_points", "goals", "solution", "value", "dod"):
        if not text(requirement.get(field)):
            errors.append(f"{label}: requirement.{field} 不能为空")
    if not story.get("journeys"):
        errors.append(f"{label}: 至少需要一个旅程步骤")
    features = story_features(story)
    if not features:
        errors.append(f"{label}: 至少需要一个功能特性")
    for journey_name, feature in features:
        feature_label = f"{label}: 特性「{feature.get('name', '?')}」"
        for field in ("name", "who", "what", "when", "why", "dod"):
            if not text(feature.get(field)):
                errors.append(f"{feature_label} 的 {field} 不能为空（旅程: {journey_name}）")
        if "量化指标待补" in feature.get("dod", ""):
            errors.append(f"{feature_label} 的 DoD 仍是「量化指标待补」草稿")
    return story


def validate_discovery(root, data, errors):
    validate_common(data, "requirement_discovery", errors)
    if not text(data.get("business_goal")):
        errors.append("discovery.json: business_goal 不能为空")

    evidence = data.get("evidence")
    if not list_of_dicts(evidence) or not evidence:
        errors.append("discovery.json: evidence 至少一条；项目简报也可作为 project_brief 证据")
    else:
        ids = []
        for i, item in enumerate(evidence):
            require_fields(item, ("id", "summary", "source_type", "source", "factuality"),
                           f"discovery.json: evidence[{i}]", errors)
            ids.append(item.get("id"))
            if item.get("factuality") not in ("fact", "hypothesis"):
                errors.append(f"discovery.json: evidence[{i}].factuality 必须为 fact/hypothesis")
        if len(ids) != len(set(ids)):
            errors.append("discovery.json: evidence id 不可重复")
    known_evidence_ids = {e.get("id") for e in evidence} if list_of_dicts(evidence) else set()

    def check_refs(item, label):
        refs = item.get("evidence_ids")
        if not isinstance(refs, list):
            errors.append(label + ".evidence_ids 必须是数组")
        elif any(eid not in known_evidence_ids for eid in refs):
            errors.append(label + " 引用了未知证据")

    plan = data.get("research_plan")
    methods = ("user_interviews", "field_observation", "competitor_analysis", "telemetry_analysis")
    if not isinstance(plan, dict):
        errors.append("discovery.json: research_plan 必须是对象")
    else:
        for method in methods:
            item = plan.get(method)
            label = f"discovery.json: research_plan.{method}"
            if not isinstance(item, dict):
                errors.append(label + " 缺失或不是对象")
                continue
            if item.get("status") not in ("planned", "in_progress", "completed", "not_applicable"):
                errors.append(label + ".status 非法")
            if not text(item.get("objective")):
                errors.append(label + ".objective 不能为空")
            check_refs(item, label)
            if item.get("status") == "completed" and not item.get("evidence_ids"):
                errors.append(label + " 标记 completed 时必须关联证据")
            if item.get("status") == "not_applicable" and not text(item.get("rationale")):
                errors.append(label + " 标记 not_applicable 时必须填写 rationale")

    personas = data.get("personas")
    persona_names = set()
    if not list_of_dicts(personas) or not personas:
        errors.append("discovery.json: personas 至少一个用户画像")
    else:
        persona_names = {p.get("name") for p in personas}
        for i, persona in enumerate(personas):
            label = f"discovery.json: personas[{i}]"
            require_fields(persona, ("name", "role", "context", "goals", "behaviors", "evidence_ids", "evidence"), label, errors)
            if not text(persona.get("name")) or not text(persona.get("role")) or not text(persona.get("context")):
                errors.append(label + " 的 name/role/context 不能为空")
            if not persona.get("goals") or not isinstance(persona.get("behaviors"), list):
                errors.append(label + " 的 goals 至少一条，behaviors 必须是数组")
            if persona.get("evidence") not in ("fact", "hypothesis"):
                errors.append(label + ".evidence 必须为 fact/hypothesis")
            check_refs(persona, label)

    scenarios = data.get("scenarios")
    scenario_actors = {}
    if not list_of_dicts(scenarios) or not scenarios:
        errors.append("discovery.json: scenarios 至少一个使用场景")
    else:
        scenario_ids = [s.get("id") for s in scenarios]
        if len(scenario_ids) != len(set(scenario_ids)):
            errors.append("discovery.json: 场景 id 不可重复，每个场景必须独立映射旅程图和故事地图")
        for i, scenario in enumerate(scenarios):
            label = f"discovery.json: scenarios[{i}]"
            require_fields(scenario, ("id", "name", "actor", "trigger", "context", "goal", "frequency", "criticality", "evidence_ids", "factuality"), label, errors)
            if not isinstance(scenario.get("id"), str) or not SCENARIO_ID_RE.fullmatch(scenario.get("id", "")):
                errors.append(label + ".id 须以字母/数字开头，仅含字母、数字、下划线或连字符（用于独立地图目录）")
            scenario_actors[scenario.get("id")] = scenario.get("actor")
            if not text(scenario.get("name")) or not text(scenario.get("trigger")) or not text(scenario.get("goal")):
                errors.append(label + " 的 name/trigger/goal 不能为空")
            if scenario.get("actor") not in persona_names:
                errors.append(label + ".actor 必须引用已有画像")
            if scenario.get("frequency") not in ("high", "medium", "low", "unknown"):
                errors.append(label + ".frequency 非法")
            if scenario.get("criticality") not in ("high", "medium", "low", "unknown"):
                errors.append(label + ".criticality 非法")
            if scenario.get("factuality") not in ("fact", "hypothesis"):
                errors.append(label + ".factuality 非法")
            check_refs(scenario, label)

    jtbd = data.get("jtbd")
    if not list_of_dicts(jtbd) or not jtbd:
        errors.append("discovery.json: jtbd 至少一条用户任务陈述")
    else:
        for i, job in enumerate(jtbd):
            label = f"discovery.json: jtbd[{i}]"
            require_fields(job, ("id", "persona", "scenario_id", "when", "want", "so_that", "statement", "evidence_ids", "factuality"), label, errors)
            for field in ("when", "want", "so_that", "statement"):
                if not text(job.get(field)):
                    errors.append(f"{label}.{field} 不能为空")
            if job.get("persona") not in persona_names:
                errors.append(label + ".persona 必须引用已有画像")
            if job.get("scenario_id") not in scenario_actors:
                errors.append(label + ".scenario_id 必须引用已有场景")
            elif scenario_actors[job.get("scenario_id")] != job.get("persona"):
                errors.append(label + " 的 persona 与场景 actor 不一致")
            if job.get("factuality") not in ("fact", "hypothesis"):
                errors.append(label + ".factuality 非法")
            check_refs(job, label)

    pains = data.get("pain_points")
    pain_ids = set()
    if not list_of_dicts(pains) or not pains:
        errors.append("discovery.json: pain_points 至少一条痛点")
    else:
        pain_ids = {p.get("id") for p in pains}
        for i, pain in enumerate(pains):
            label = f"discovery.json: pain_points[{i}]"
            require_fields(pain, ("id", "statement", "persona", "scenario_id", "severity", "frequency", "current_alternative", "evidence_ids", "factuality"), label, errors)
            if not text(pain.get("statement")) or not text(pain.get("current_alternative")):
                errors.append(label + " 的 statement/current_alternative 不能为空")
            if pain.get("persona") not in persona_names:
                errors.append(label + ".persona 必须引用已有画像")
            if pain.get("scenario_id") not in scenario_actors:
                errors.append(label + ".scenario_id 必须引用已有场景")
            elif scenario_actors[pain.get("scenario_id")] != pain.get("persona"):
                errors.append(label + " 的 persona 与场景 actor 不一致")
            if pain.get("severity") not in ("high", "medium", "low", "unknown") or pain.get("frequency") not in ("high", "medium", "low", "unknown"):
                errors.append(label + " 的 severity/frequency 必须为 high/medium/low/unknown")
            if pain.get("factuality") not in ("fact", "hypothesis"):
                errors.append(label + ".factuality 非法")
            check_refs(pain, label)

    opportunities = data.get("opportunities")
    if not list_of_dicts(opportunities) or not opportunities:
        errors.append("discovery.json: opportunities 至少一条")
    else:
        for i, item in enumerate(opportunities):
            label = f"discovery.json: opportunities[{i}]"
            if not text(item.get("id")) or not text(item.get("statement")):
                errors.append(label + " 的 id/statement 不能为空")
            check_refs(item, label)
            pain_refs = item.get("pain_ids", [])
            if not isinstance(pain_refs, list) or any(pid not in pain_ids for pid in pain_refs):
                errors.append(label + ".pain_ids 引用了未知痛点")
    scope = data.get("scope", {})
    if not isinstance(scope, dict) or not scope.get("in") or not isinstance(scope.get("out"), list):
        errors.append("discovery.json: scope.in 至少一条，scope.out 必须是数组")


def validate_analysis(root, data, errors):
    validate_common(data, "requirement_analysis", errors)
    baseline = data.get("baseline", {})
    if not isinstance(baseline, dict) or baseline.get("discovery") != "discovery.json":
        errors.append("analysis.json: baseline.discovery 必须为 discovery.json")

    try:
        discovery = read_json(os.path.join(root, "discovery.json"))
        known_personas = {p.get("name") for p in discovery.get("personas", []) if isinstance(p, dict)}
    except (OSError, json.JSONDecodeError):
        known_personas = set()
    target_users = data.get("target_users")
    target_names = set()
    if not list_of_dicts(target_users) or not target_users:
        errors.append("analysis.json: target_users 至少一个目标用户")
    else:
        for i, user in enumerate(target_users):
            label = f"analysis.json: target_users[{i}]"
            require_fields(user, ("persona", "priority", "needs"), label, errors)
            if not text(user.get("persona")) or not text(user.get("needs")):
                errors.append(label + " 的 persona/needs 不能为空")
            if user.get("priority") not in ("primary", "secondary"):
                errors.append(label + ".priority 必须为 primary/secondary")
            if known_personas and user.get("persona") not in known_personas:
                errors.append(label + ".persona 必须引用发现阶段已有画像")
            target_names.add(user.get("persona"))

    value = data.get("value_proposition")
    if not isinstance(value, dict):
        errors.append("analysis.json: value_proposition 必须是对象")
    else:
        for field in ("for_who", "need", "solution", "benefit", "differentiation"):
            if not text(value.get(field)):
                errors.append(f"analysis.json: value_proposition.{field} 不能为空")

    scope = data.get("scope", {})
    if not isinstance(scope, dict) or not scope.get("in") or not scope.get("out"):
        errors.append("analysis.json: scope.in/scope.out 均至少一条，必须明确不做什么")

    acceptance = data.get("acceptance")
    acceptance_ids = set()
    if not list_of_dicts(acceptance) or not acceptance:
        errors.append("analysis.json: acceptance 至少一条验收标准草案")
    else:
        for i, item in enumerate(acceptance):
            label = f"analysis.json: acceptance[{i}]"
            require_fields(item, ("id", "statement", "metric", "target", "source", "status"), label, errors)
            if not text(item.get("id")) or not text(item.get("statement")):
                errors.append(label + " 的 id/statement 不能为空")
            if not text(item.get("metric")) or not text(item.get("target")) or not text(item.get("source")):
                errors.append(label + " 必须给出 metric/target/source")
            if item.get("status") != "draft":
                errors.append(label + ".status 必须为 draft（本阶段只形成验收草案）")
            acceptance_ids.add(item.get("id"))

    requirements = data.get("requirements")
    if not list_of_dicts(requirements) or not requirements:
        errors.append("analysis.json: requirements 至少一条，用于形成 PRD 骨架与优先级表")
    else:
        ids = []
        for i, item in enumerate(requirements):
            label = f"analysis.json: requirements[{i}]"
            require_fields(item, ("id", "name", "target_user", "statement", "value", "priority", "release", "acceptance_ids"), label, errors)
            ids.append(item.get("id"))
            for field in ("id", "name", "statement", "value", "release"):
                if not text(item.get(field)):
                    errors.append(f"{label}.{field} 不能为空")
            if item.get("target_user") not in target_names:
                errors.append(label + ".target_user 必须引用目标用户")
            if item.get("priority") not in ("must", "should", "could", "wont"):
                errors.append(label + ".priority 必须为 must/should/could/wont")
            refs = item.get("acceptance_ids")
            if not isinstance(refs, list) or not refs or any(aid not in acceptance_ids for aid in refs):
                errors.append(label + ".acceptance_ids 至少一条且必须引用已有验收草案")
        if len(ids) != len(set(ids)):
            errors.append("analysis.json: requirements id 不可重复")

    for field in ("decisions", "dependencies", "risks"):
        if not isinstance(data.get(field), list):
            errors.append(f"analysis.json: {field} 必须是数组")


def validate_concept(root, data, errors):
    validate_common(data, "concept_design", errors)
    for field in ("design_goals", "principles"):
        if not isinstance(data.get(field), list) or not data.get(field):
            errors.append(f"concept.json: {field} 至少一条")
    concepts = data.get("concepts")
    if not list_of_dicts(concepts) or not concepts:
        errors.append("concept.json: concepts 至少一个候选概念")
        selected = []
    else:
        selected = [c for c in concepts if c.get("selected") is True]
        for i, concept in enumerate(concepts):
            require_fields(concept, ("id", "name", "summary", "rationale"),
                           f"concept.json: concepts[{i}]", errors)
    if len(selected) != 1:
        errors.append("concept.json: 必须且只能有一个 selected=true 的概念")

    try:
        analysis = read_json(os.path.join(root, "analysis.json"))
        known_requirements = {r.get("id") for r in analysis.get("requirements", []) if isinstance(r, dict)}
        must_requirements = {r.get("id") for r in analysis.get("requirements", [])
                             if isinstance(r, dict) and r.get("priority") == "must"}
    except (OSError, json.JSONDecodeError):
        known_requirements, must_requirements = set(), set()
    functional = data.get("functional_architecture")
    covered_requirements = set()
    if not list_of_dicts(functional) or not functional:
        errors.append("concept.json: functional_architecture 至少一个功能节点")
    else:
        functional_ids = [n.get("id") for n in functional]
        if len(functional_ids) != len(set(functional_ids)):
            errors.append("concept.json: 功能架构节点 id 不可重复")
        for i, node in enumerate(functional):
            label = f"concept.json: functional_architecture[{i}]"
            require_fields(node, ("id", "label", "parent", "purpose", "requirement_ids"), label, errors)
            if not text(node.get("id")) or not text(node.get("label")) or not text(node.get("purpose")):
                errors.append(label + " 的 id/label/purpose 不能为空")
            if node.get("parent") and node.get("parent") not in functional_ids:
                errors.append(f"{label} 的 parent 不存在")
            refs = node.get("requirement_ids")
            if not isinstance(refs, list) or any(rid not in known_requirements for rid in refs):
                errors.append(label + ".requirement_ids 必须引用需求分析中的需求")
            covered_requirements.update(refs if isinstance(refs, list) else [])
        for rid in sorted(must_requirements - covered_requirements):
            errors.append(f"concept.json: must 需求 {rid} 未进入功能架构")

    ia = data.get("information_architecture")
    if not list_of_dicts(ia) or not ia:
        errors.append("concept.json: information_architecture 至少一个节点")
    else:
        ids = [n.get("id") for n in ia]
        if len(ids) != len(set(ids)):
            errors.append("concept.json: 信息架构节点 id 不可重复")
        for i, node in enumerate(ia):
            if not text(node.get("id")) or not text(node.get("label")) or not text(node.get("purpose")):
                errors.append(f"concept.json: information_architecture[{i}] 的 id/label/purpose 不能为空")
            if node.get("parent") and node.get("parent") not in ids:
                errors.append(f"concept.json: 信息架构节点 {node.get('id')} 的 parent 不存在")
    flows = data.get("task_flows")
    known_scenario_ids = {entry["scenario_id"] for entry in scenario_map_entries(root)}
    if not list_of_dicts(flows) or not flows:
        errors.append("concept.json: task_flows 至少一条")
    else:
        for i, flow in enumerate(flows):
            require_fields(flow, ("id", "name", "actor", "trigger", "scenario_id", "steps", "exceptions"),
                           f"concept.json: task_flows[{i}]", errors)
            if flow.get("scenario_id") not in known_scenario_ids:
                errors.append(f"concept.json: task_flows[{i}].scenario_id 必须引用需求发现中的场景")
            if not flow.get("steps"):
                errors.append(f"concept.json: task_flows[{i}].steps 至少一步")
    prototype = data.get("concept_prototype")
    if not isinstance(prototype, dict):
        errors.append("concept.json: concept_prototype 必须提供草图/纸面原型")
    else:
        if prototype.get("format") not in ("sketch", "paper", "wireframe"):
            errors.append("concept.json: concept_prototype.format 必须为 sketch/paper/wireframe")
        screens = prototype.get("screens")
        if not list_of_dicts(screens) or not screens:
            errors.append("concept.json: concept_prototype.screens 至少一个草图页面")
        else:
            for i, screen in enumerate(screens):
                label = f"concept.json: concept_prototype.screens[{i}]"
                require_fields(screen, ("id", "name", "purpose", "elements"), label, errors)
                if not text(screen.get("id")) or not text(screen.get("name")) or not text(screen.get("purpose")):
                    errors.append(label + " 的 id/name/purpose 不能为空")
                if not isinstance(screen.get("elements"), list) or not screen.get("elements"):
                    errors.append(label + ".elements 至少一条")
        if not isinstance(prototype.get("notes"), list):
            errors.append("concept.json: concept_prototype.notes 必须是数组")

    trace = data.get("traceability")
    if not list_of_dicts(trace) or not trace:
        errors.append("concept.json: traceability 至少一条")
    else:
        for i, item in enumerate(trace):
            require_fields(item, ("source", "concept_element", "validation_hint"),
                           f"concept.json: traceability[{i}]", errors)

    entries = scenario_map_entries(root)
    expected_ids = {entry["scenario_id"] for entry in entries}
    scenario_maps = data.get("scenario_maps")
    if not list_of_dicts(scenario_maps) or not scenario_maps:
        errors.append("concept.json: scenario_maps 必须逐场景登记 journey_map/story_map")
        scenario_maps = []
    seen_ids = set()
    for i, item in enumerate(scenario_maps):
        label = f"concept.json: scenario_maps[{i}]"
        require_fields(item, ("scenario_id", "journey_map", "story_map"), label, errors)
        scenario_id = item.get("scenario_id")
        if scenario_id in seen_ids:
            errors.append(f"concept.json: 场景 {scenario_id} 重复登记地图；一个场景只能有一张旅程图和一张故事地图")
        seen_ids.add(scenario_id)
        if scenario_id not in expected_ids:
            errors.append(f"{label}.scenario_id 未引用需求发现中的场景")
            continue
        expected = scenario_paths(scenario_id)
        for field in ("journey_map", "story_map"):
            if item.get(field) != expected[field]:
                errors.append(f"{label}.{field} 必须为 {expected[field]}")
        for field in ("journey_html", "story_html"):
            if item.get(field) and item.get(field) != expected[field]:
                errors.append(f"{label}.{field} 必须为 {expected[field]}")
    for scenario_id in sorted(expected_ids - seen_ids):
        errors.append(f"concept.json: 场景 {scenario_id} 缺少 scenario_maps 登记")

    traced = {(t.get("scenario_id"), t.get("source", "")) for t in (trace if list_of_dicts(trace) else [])}
    for entry in entries:
        scenario_id = entry["scenario_id"]
        journey_path = os.path.join(root, entry["journey_map"])
        journey = validate_journey(journey_path, entry["journey_map"], errors,
                                   expected_scenario=scenario_id, expected_actor=entry["actor"])
        journey_name = journey.get("journey", {}).get("name") if isinstance(journey, dict) else None
        story_path = os.path.join(root, entry["story_map"])
        story = validate_story(story_path, entry["story_map"], errors,
                               expected_scenario=scenario_id, expected_journey=journey_name)
        if story:
            for _, feature in story_features(story):
                if feature.get("priority") == "must" and (scenario_id, feature.get("name")) not in traced:
                    errors.append(f"concept.json: 场景 {scenario_id} 的 must 特性「{feature.get('name')}」未进入 traceability")


def validate_interaction(root, data, errors):
    validate_common(data, "interaction_design", errors)
    if not text(data.get("platform")):
        errors.append("interaction.json: platform 不能为空")
    pages = data.get("pages")
    if not list_of_dicts(pages) or not pages:
        errors.append("interaction.json: pages 至少一页")
        page_ids = []
    else:
        page_ids = [p.get("id") for p in pages]
        if len(page_ids) != len(set(page_ids)):
            errors.append("interaction.json: 页面 id 不可重复")
        for i, page in enumerate(pages):
            require_fields(page, ("id", "name", "purpose", "primary_action"),
                           f"interaction.json: pages[{i}]", errors)
    flows = data.get("flows")
    if not list_of_dicts(flows) or not flows:
        errors.append("interaction.json: flows 至少一条")
        flow_task_ids = []
    else:
        flow_task_ids = [f.get("task_flow_id") for f in flows]
        for i, flow in enumerate(flows):
            require_fields(flow, ("id", "task_flow_id", "steps"),
                           f"interaction.json: flows[{i}]", errors)
            if not flow.get("steps"):
                errors.append(f"interaction.json: flows[{i}].steps 至少一步")
            for j, step in enumerate(flow.get("steps", [])):
                if not text(step.get("action")) or not text(step.get("feedback")):
                    errors.append(f"interaction.json: flows[{i}].steps[{j}] 的 action/feedback 不能为空")
                if step.get("page_id") not in page_ids:
                    errors.append(f"interaction.json: flows[{i}].steps[{j}] 引用了未知 page_id")
    states = data.get("states")
    if not list_of_dicts(states) or not states:
        errors.append("interaction.json: states 至少一条")
        state_pages, state_kinds = [], set()
    else:
        state_pages = [s.get("page_id") for s in states]
        state_kinds = {s.get("state") for s in states}
        allowed = {"normal", "loading", "empty", "error", "success", "offline", "no_permission", "disabled"}
        for i, state in enumerate(states):
            require_fields(state, ("page_id", "state", "content", "action"),
                           f"interaction.json: states[{i}]", errors)
            if state.get("page_id") not in page_ids:
                errors.append(f"interaction.json: states[{i}] 引用了未知 page_id")
            if state.get("state") not in allowed:
                errors.append(f"interaction.json: states[{i}].state 非法")
    for page_id in page_ids:
        if page_id not in state_pages:
            errors.append(f"interaction.json: 页面 {page_id} 缺少状态规格")
    for kind in ("normal", "loading", "error"):
        if kind not in state_kinds:
            errors.append(f"interaction.json: 全局至少覆盖一个 {kind} 状态")
    concept_path = os.path.join(root, "concept.json")
    try:
        concept = read_json(concept_path)
        for task_flow in concept.get("task_flows", []):
            if task_flow.get("id") not in flow_task_ids:
                errors.append(f"interaction.json: 概念任务流 {task_flow.get('id')} 未被 flows 覆盖")
    except (OSError, json.JSONDecodeError):
        pass
    if not isinstance(data.get("components"), list) or not isinstance(data.get("traceability"), list):
        errors.append("interaction.json: components/traceability 必须是数组")


def validate_technical_solution(root, data, errors):
    """把产品规格翻译成可追踪的技术设计，并强制高风险预研先于定稿。"""
    validate_common(data, "technical_solution_design", errors)
    baseline = data.get("baseline", {})
    expected_baseline = {"analysis": "analysis.json", "concept": "concept.json", "interaction": "interaction.json"}
    if not isinstance(baseline, dict) or any(baseline.get(k) != v for k, v in expected_baseline.items()):
        errors.append("technical_design.json: baseline 必须固定引用 analysis/concept/interaction 三个上游工件")
    if not data.get("design_scope") or not isinstance(data.get("design_scope"), list):
        errors.append("technical_design.json: design_scope 至少一项")
    if not isinstance(data.get("constraints"), list):
        errors.append("technical_design.json: constraints 必须是数组（无内容时使用 []）")

    architecture = data.get("architecture")
    if not isinstance(architecture, dict):
        errors.append("technical_design.json: architecture 必须是对象")
        architecture = {}
    architecture_status = architecture.get("status")
    if architecture_status not in ("draft", "final"):
        errors.append("technical_design.json: architecture.status 必须为 draft/final")
    if not text(architecture.get("style")) or not text(architecture.get("rationale")):
        errors.append("technical_design.json: architecture.style/rationale 不能为空")
    modules = architecture.get("modules")
    if not list_of_dicts(modules) or not modules:
        errors.append("technical_design.json: architecture.modules 至少一个模块")
        modules = []
    module_ids = [m.get("id") for m in modules if text(m.get("id"))]
    if len(module_ids) != len(set(module_ids)):
        errors.append("technical_design.json: 模块 id 不可重复")
    known_modules = set(module_ids)
    try:
        analysis = read_json(os.path.join(root, "analysis.json"))
        known_requirements = {r.get("id") for r in analysis.get("requirements", []) if isinstance(r, dict)}
        must_requirements = {r.get("id") for r in analysis.get("requirements", [])
                             if isinstance(r, dict) and r.get("priority") == "must"}
    except (OSError, json.JSONDecodeError):
        known_requirements, must_requirements = set(), set()
    covered_requirements = set()
    dependency_graph = {}
    module_interface_refs, module_data_refs = [], []
    for i, module in enumerate(modules):
        label = f"technical_design.json: architecture.modules[{i}]"
        require_fields(module, ("id", "name", "responsibility", "dependencies", "requirement_ids",
                                "interface_ids", "data_structure_ids"), label, errors)
        if not text(module.get("id")) or not text(module.get("name")) or not text(module.get("responsibility")):
            errors.append(label + " 的 id/name/responsibility 不能为空")
        dependencies = module.get("dependencies")
        if not isinstance(dependencies, list):
            errors.append(label + ".dependencies 必须是数组")
            dependencies = []
        if any(dep not in known_modules for dep in dependencies):
            errors.append(label + ".dependencies 引用了未知模块")
        if module.get("id") in dependencies:
            errors.append(label + " 不得依赖自身")
        dependency_graph[module.get("id")] = dependencies
        refs = module.get("requirement_ids")
        if not isinstance(refs, list):
            errors.append(label + ".requirement_ids 必须是数组")
            refs = []
        if any(rid not in known_requirements for rid in refs):
            errors.append(label + ".requirement_ids 引用了未知需求")
        covered_requirements.update(refs)
        for field, collector in (("interface_ids", module_interface_refs), ("data_structure_ids", module_data_refs)):
            values = module.get(field)
            if not isinstance(values, list):
                errors.append(f"{label}.{field} 必须是数组")
            else:
                collector.extend(values)
    for rid in sorted(must_requirements - covered_requirements):
        errors.append(f"technical_design.json: must 需求 {rid} 未分配到技术模块")
    visit_state = set()

    def visit_module(module_id, path):
        if module_id in path:
            errors.append("technical_design.json: 模块依赖不得成环: " + " -> ".join(path + [module_id]))
            return
        if module_id in visit_state or module_id not in dependency_graph:
            return
        visit_state.add(module_id)
        for dep in dependency_graph[module_id]:
            visit_module(dep, path + [module_id])

    for module_id in dependency_graph:
        visit_module(module_id, [])

    interfaces = data.get("interfaces")
    if not list_of_dicts(interfaces) or not interfaces:
        errors.append("technical_design.json: interfaces 至少一条接口定义")
        interfaces = []
    interface_ids = [item.get("id") for item in interfaces if text(item.get("id"))]
    if len(interface_ids) != len(set(interface_ids)):
        errors.append("technical_design.json: 接口 id 不可重复")
    known_interfaces = set(interface_ids)
    for i, interface in enumerate(interfaces):
        label = f"technical_design.json: interfaces[{i}]"
        require_fields(interface, ("id", "name", "type", "provider", "consumer", "contract",
                                   "inputs", "outputs", "errors"), label, errors)
        if not text(interface.get("id")) or not text(interface.get("name")) or not text(interface.get("contract")):
            errors.append(label + " 的 id/name/contract 不能为空")
        for field in ("provider", "consumer"):
            if interface.get(field) not in known_modules and interface.get(field) != "external":
                errors.append(f"{label}.{field} 必须引用已有模块或 external")
        for field in ("inputs", "outputs", "errors"):
            if not isinstance(interface.get(field), list):
                errors.append(f"{label}.{field} 必须是数组")
    for ref in module_interface_refs:
        if ref not in known_interfaces:
            errors.append(f"technical_design.json: 模块引用了未知接口 {ref}")

    structures = data.get("data_structures")
    if not list_of_dicts(structures) or not structures:
        errors.append("technical_design.json: data_structures 至少一个数据结构")
        structures = []
    structure_ids = [item.get("id") for item in structures if text(item.get("id"))]
    if len(structure_ids) != len(set(structure_ids)):
        errors.append("technical_design.json: 数据结构 id 不可重复")
    known_structures = set(structure_ids)
    for i, structure in enumerate(structures):
        label = f"technical_design.json: data_structures[{i}]"
        require_fields(structure, ("id", "name", "purpose", "storage", "fields", "invariants"), label, errors)
        if not text(structure.get("id")) or not text(structure.get("name")) or not text(structure.get("purpose")):
            errors.append(label + " 的 id/name/purpose 不能为空")
        if not text(structure.get("storage")) or not isinstance(structure.get("invariants"), list):
            errors.append(label + " 必须填写 storage，invariants 必须是数组")
        fields = structure.get("fields")
        if not list_of_dicts(fields) or not fields:
            errors.append(label + ".fields 至少一个字段")
            continue
        field_names = []
        for j, field in enumerate(fields):
            field_label = f"{label}.fields[{j}]"
            require_fields(field, ("name", "type", "required", "description"), field_label, errors)
            if not text(field.get("name")) or not text(field.get("type")) or not text(field.get("description")):
                errors.append(field_label + " 的 name/type/description 不能为空")
            if not isinstance(field.get("required"), bool):
                errors.append(field_label + ".required 必须是布尔值")
            if text(field.get("name")):
                field_names.append(field.get("name"))
        if len(field_names) != len(set(field_names)):
            errors.append(label + " 字段名不可重复")
    for ref in module_data_refs:
        if ref not in known_structures:
            errors.append(f"technical_design.json: 模块引用了未知数据结构 {ref}")

    decisions = data.get("technology_decisions")
    if not list_of_dicts(decisions) or not decisions:
        errors.append("technical_design.json: technology_decisions 至少一条关键技术选型")
        decisions = []
    decision_ids = [d.get("id") for d in decisions if text(d.get("id"))]
    if len(decision_ids) != len(set(decision_ids)):
        errors.append("technical_design.json: 技术选型 id 不可重复")
    known_decisions = set(decision_ids)
    for i, decision in enumerate(decisions):
        label = f"technical_design.json: technology_decisions[{i}]"
        require_fields(decision, ("id", "topic", "options", "selected", "rationale", "status"), label, errors)
        if not text(decision.get("id")) or not text(decision.get("topic")) or not text(decision.get("rationale")):
            errors.append(label + " 的 id/topic/rationale 不能为空")
        if decision.get("status") not in ("provisional", "selected"):
            errors.append(label + ".status 必须为 provisional/selected")
        options = decision.get("options")
        if not list_of_dicts(options) or len(options) < 2:
            errors.append(label + ".options 至少比较两个候选")
        else:
            option_names = [o.get("name") for o in options if text(o.get("name"))]
            if len(option_names) != len(options) or len(option_names) != len(set(option_names)):
                errors.append(label + " 候选名称必须非空且不重复")
            if decision.get("selected") not in option_names:
                errors.append(label + ".selected 必须匹配一个候选")
            for option in options:
                if not isinstance(option.get("pros"), list) or not isinstance(option.get("cons"), list):
                    errors.append(label + " 每个候选必须包含 pros/cons 数组")

    risks = data.get("risks")
    spikes = data.get("spikes")
    if not isinstance(risks, list) or not isinstance(spikes, list):
        errors.append("technical_design.json: risks/spikes 必须是数组（无内容时使用 []）")
        risks, spikes = [], []
    risk_ids = [r.get("id") for r in risks if isinstance(r, dict) and text(r.get("id"))]
    if len(risk_ids) != len(set(risk_ids)):
        errors.append("technical_design.json: 风险 id 不可重复")
    known_risks = set(risk_ids)
    high_risks = set()
    for i, risk in enumerate(risks):
        label = f"technical_design.json: risks[{i}]"
        if not isinstance(risk, dict):
            errors.append(label + " 必须是对象")
            continue
        require_fields(risk, ("id", "statement", "risk_level", "mitigation"), label, errors)
        if not text(risk.get("id")) or not text(risk.get("statement")) or not text(risk.get("mitigation")):
            errors.append(label + " 的 id/statement/mitigation 不能为空")
        if risk.get("risk_level") not in ("high", "medium", "low"):
            errors.append(label + ".risk_level 必须为 high/medium/low")
        if risk.get("risk_level") == "high" and text(risk.get("id")):
            high_risks.add(risk.get("id"))
    spike_ids = [s.get("id") for s in spikes if isinstance(s, dict) and text(s.get("id"))]
    if len(spike_ids) != len(set(spike_ids)):
        errors.append("technical_design.json: spike id 不可重复")
    spikes_by_risk = {}
    spikes_by_decision = {}
    for i, spike in enumerate(spikes):
        label = f"technical_design.json: spikes[{i}]"
        if not isinstance(spike, dict):
            errors.append(label + " 必须是对象")
            continue
        require_fields(spike, ("id", "risk_id", "question", "method", "plan", "success_criteria",
                               "decision_ids", "status", "decision_impact"), label, errors)
        if not text(spike.get("id")) or not text(spike.get("question")) or not text(spike.get("method")):
            errors.append(label + " 的 id/question/method 不能为空")
        if spike.get("risk_id") not in known_risks:
            errors.append(label + ".risk_id 引用了未知风险")
        else:
            spikes_by_risk.setdefault(spike.get("risk_id"), []).append(spike)
        if not spike.get("plan") or not isinstance(spike.get("plan"), list):
            errors.append(label + ".plan 至少一步")
        if not spike.get("success_criteria") or not isinstance(spike.get("success_criteria"), list):
            errors.append(label + ".success_criteria 至少一项量化标准")
        decision_refs = spike.get("decision_ids")
        if not isinstance(decision_refs, list) or not decision_refs:
            errors.append(label + ".decision_ids 至少关联一项技术选型")
            decision_refs = []
        for decision_id in decision_refs:
            if decision_id not in known_decisions:
                errors.append(label + f" 引用了未知技术选型 {decision_id}")
            else:
                spikes_by_decision.setdefault(decision_id, []).append(spike)
        if spike.get("status") not in ("planned", "in_progress", "completed"):
            errors.append(label + ".status 必须为 planned/in_progress/completed")
        if spike.get("status") == "completed":
            evidence = spike.get("evidence")
            if not list_of_dicts(evidence) or not evidence:
                errors.append(label + " 标记 completed 必须有真实 evidence")
            else:
                for evidence_item in evidence:
                    if (not text(evidence_item.get("source")) or not text(evidence_item.get("summary"))
                            or evidence_item.get("result") not in ("pass", "fail", "inconclusive")):
                        errors.append(label + " 每条 evidence 必须包含 source/summary 及 pass/fail/inconclusive 结果")
            if not text(spike.get("decision_impact")):
                errors.append(label + " 完成时必须填写 decision_impact")
    for risk_id in sorted(high_risks - set(spikes_by_risk)):
        errors.append(f"technical_design.json: 高风险 {risk_id} 缺少 spike/原型验证")
    for decision in decisions:
        if decision.get("status") != "selected":
            continue
        for spike in spikes_by_decision.get(decision.get("id"), []):
            if spike.get("status") != "completed":
                errors.append(f"technical_design.json: 选型 {decision.get('id')} 关联的 spike {spike.get('id')} 未完成，不得标记 selected")
    if architecture_status == "final":
        for risk_id in sorted(high_risks):
            risk_spikes = spikes_by_risk.get(risk_id, [])
            if not risk_spikes or any(s.get("status") != "completed" for s in risk_spikes):
                errors.append(f"technical_design.json: 高风险 {risk_id} 的 spike 尚未全部完成，架构不得标记 final")
        for decision in decisions:
            if decision.get("status") != "selected":
                errors.append(f"technical_design.json: 架构 final 时选型 {decision.get('id')} 必须为 selected")


def validate_expert_review(data, evidence, findings, errors):
    """校验专家会审的独立执行、发现处置、冲突仲裁与主发现溯源。"""
    review = data.get("expert_review")
    if not isinstance(review, dict):
        errors.append("validation.json: expert_review 必须是对象；不适用时也要登记 mode/status/rationale")
        return
    mode = review.get("mode")
    status = review.get("status")
    if mode not in EXPERT_MODES:
        errors.append("validation.json: expert_review.mode 必须为 multi_agent/single_agent_roleplay/human_panel/not_applicable")
    if status not in REVIEW_STATUSES:
        errors.append("validation.json: expert_review.status 必须为 planned/in_progress/completed/not_applicable")
    if status == "not_applicable":
        if mode != "not_applicable":
            errors.append("validation.json: 专家会审不适用时 mode 必须为 not_applicable")
        if not text(review.get("rationale")):
            errors.append("validation.json: 专家会审 not_applicable 必须填写 rationale")
        if review.get("reviewers"):
            errors.append("validation.json: 专家会审不适用时 reviewers 必须为空")
        if any(isinstance(f, dict) and f.get("source_finding_ids") for f in findings):
            errors.append("validation.json: 专家会审不适用时主发现不得回链专家原始发现")
        return
    if mode == "not_applicable":
        errors.append("validation.json: 仅 status=not_applicable 时 mode 才能为 not_applicable")
        return

    reviewers = review.get("reviewers")
    if not list_of_dicts(reviewers):
        errors.append("validation.json: expert_review.reviewers 必须是对象数组")
        return
    roles = [r.get("role") if isinstance(r.get("role"), str) else None for r in reviewers]
    if any(role is None for role in roles):
        errors.append("validation.json: 专家会审 role 必须是非空字符串")
    known_roles = {role for role in roles if role}
    missing_roles = set(EXPERT_ROLES) - known_roles
    unknown_roles = known_roles - set(EXPERT_ROLES)
    if missing_roles:
        errors.append("validation.json: 专家会审缺少角色: " + ", ".join(sorted(missing_roles)))
    if unknown_roles:
        errors.append("validation.json: 专家会审包含未知角色: " + ", ".join(sorted(str(r) for r in unknown_roles)))
    if len(roles) != len(set(roles)):
        errors.append("validation.json: 专家会审角色不可重复")
    reviewer_ids = [r.get("id") for r in reviewers if text(r.get("id"))]
    if len(reviewer_ids) != len(set(reviewer_ids)):
        errors.append("validation.json: reviewer id 不可重复")

    raw_findings = {}
    completed_agents = []
    for i, reviewer in enumerate(reviewers):
        label = f"validation.json: expert_review.reviewers[{i}]"
        require_fields(reviewer, ("id", "role", "name", "scope", "status", "independence", "findings"), label, errors)
        if not text(reviewer.get("id")) or not text(reviewer.get("name")):
            errors.append(label + " 的 id/name 不能为空")
        if reviewer.get("status") not in ("planned", "in_progress", "completed"):
            errors.append(label + ".status 必须为 planned/in_progress/completed")
        if not reviewer.get("scope") or not isinstance(reviewer.get("scope"), list):
            errors.append(label + ".scope 至少一项")
        if reviewer.get("status") == "completed" and not text(reviewer.get("summary")):
            errors.append(label + " 完成时必须填写 summary")
        if status == "completed" and reviewer.get("status") != "completed":
            errors.append(label + " 未独立完成，会审整体不得标记 completed")

        independence = reviewer.get("independence")
        if mode == "multi_agent":
            if independence != "independent_agent":
                errors.append(label + " 在 multi_agent 下 independence 必须为 independent_agent")
            if reviewer.get("status") == "completed":
                if not text(reviewer.get("agent_id")):
                    errors.append(label + " 独立完成时必须记录真实 agent_id，不得伪造多 Agent")
                else:
                    completed_agents.append(reviewer.get("agent_id"))
        elif mode == "single_agent_roleplay":
            if independence != "roleplay":
                errors.append(label + " 在 single_agent_roleplay 下 independence 必须为 roleplay")
            if reviewer.get("agent_id"):
                errors.append(label + " 角色模拟不得填写 agent_id 或宣称独立子 Agent")
        elif mode == "human_panel":
            if independence != "human":
                errors.append(label + " 在 human_panel 下 independence 必须为 human")
            if reviewer.get("status") == "completed" and not text(reviewer.get("participant_ref")):
                errors.append(label + " 人工专家完成评审时必须记录 participant_ref")

        reviewer_findings = reviewer.get("findings")
        if not isinstance(reviewer_findings, list):
            errors.append(label + ".findings 必须是数组（无发现时使用 []）")
            continue
        for j, finding in enumerate(reviewer_findings):
            finding_label = f"{label}.findings[{j}]"
            if not isinstance(finding, dict):
                errors.append(finding_label + " 必须是对象")
                continue
            require_fields(finding, ("id", "severity", "description", "related_stage", "recommendation", "artifact_refs"), finding_label, errors)
            finding_id = finding.get("id")
            if not text(finding_id):
                errors.append(finding_label + ".id 不能为空")
            elif finding_id in raw_findings:
                errors.append(f"validation.json: 专家原始发现 id {finding_id} 不可重复")
            else:
                raw_findings[finding_id] = finding
            if finding.get("severity") not in ("blocker", "major", "minor"):
                errors.append(finding_label + ".severity 非法")
            if finding.get("related_stage") not in STAGE_IDS:
                errors.append(finding_label + ".related_stage 非法")
            refs = finding.get("artifact_refs")
            if not isinstance(refs, list) or not refs or any(not text(ref) for ref in refs):
                errors.append(finding_label + ".artifact_refs 至少一项，AI 意见必须指明审查依据")
    if len(completed_agents) != len(set(completed_agents)):
        errors.append("validation.json: multi_agent 各专家必须使用不同 agent_id")

    finding_map = {f.get("id"): f for f in findings if isinstance(f, dict) and text(f.get("id"))}
    for finding_id, finding in finding_map.items():
        source_ids = finding.get("source_finding_ids", [])
        if not isinstance(source_ids, list):
            errors.append(f"validation.json: findings[{finding_id}].source_finding_ids 必须是数组")
            continue
        if any(not text(sid) for sid in source_ids):
            errors.append(f"validation.json: findings[{finding_id}].source_finding_ids 必须是非空字符串 ID")
            continue
        if len(source_ids) != len(set(source_ids)):
            errors.append(f"validation.json: findings[{finding_id}].source_finding_ids 不可重复")
        unknown = [sid for sid in source_ids if sid not in raw_findings]
        if unknown:
            errors.append(f"validation.json: findings[{finding_id}] 引用了未知专家发现: {unknown}")
        if source_ids and status != "completed":
            errors.append(f"validation.json: findings[{finding_id}] 只能在会审完成后回链专家发现")

    if status != "completed":
        return
    if mode in ("multi_agent", "single_agent_roleplay"):
        if not any(isinstance(e, dict) and e.get("method") == AI_REVIEW_METHOD for e in evidence):
            errors.append("validation.json: 已完成 AI 专家会审必须在 evidence 中登记 method=ai_expert_review；该证据不能单独支撑通过")
    elif mode == "human_panel":
        if not any(isinstance(e, dict) and e.get("method") in ("human_expert_review", "expert_walkthrough") for e in evidence):
            errors.append("validation.json: 已完成人工专家组评审必须登记 human_expert_review/expert_walkthrough 证据")

    aggregation = review.get("aggregation")
    if not isinstance(aggregation, dict):
        errors.append("validation.json: 会审完成时必须有 aggregation，记录去重、处置和冲突仲裁")
        return
    if not text(aggregation.get("summary")):
        errors.append("validation.json: expert_review.aggregation.summary 不能为空")
    decisions = aggregation.get("decisions")
    conflicts = aggregation.get("conflicts")
    if not isinstance(decisions, list) or not isinstance(conflicts, list):
        errors.append("validation.json: aggregation.decisions/conflicts 必须是数组（无内容时使用 []）")
        return

    disposition_count = {}
    accepted_by_target = {}
    for i, decision in enumerate(decisions):
        label = f"validation.json: aggregation.decisions[{i}]"
        if not isinstance(decision, dict):
            errors.append(label + " 必须是对象")
            continue
        require_fields(decision, ("action", "source_finding_ids", "rationale"), label, errors)
        action = decision.get("action")
        if action not in ("accept", "merge", "reject"):
            errors.append(label + ".action 必须为 accept/merge/reject")
        if not text(decision.get("rationale")):
            errors.append(label + ".rationale 不能为空")
        source_ids = decision.get("source_finding_ids")
        if not isinstance(source_ids, list) or not source_ids:
            errors.append(label + ".source_finding_ids 至少一项")
            continue
        if any(not text(sid) for sid in source_ids):
            errors.append(label + ".source_finding_ids 必须是非空字符串 ID")
            continue
        if len(source_ids) != len(set(source_ids)):
            errors.append(label + ".source_finding_ids 不可重复")
        if action in ("accept", "reject") and len(source_ids) != 1:
            errors.append(label + " 在 accept/reject 时必须且只能引用一条原始发现")
        if action == "merge" and len(source_ids) < 2:
            errors.append(label + " 在 merge 时至少引用两条原始发现")
        for source_id in source_ids:
            disposition_count[source_id] = disposition_count.get(source_id, 0) + 1
            if source_id not in raw_findings:
                errors.append(label + f" 引用了未知原始发现 {source_id}")
        target_id = decision.get("target_finding_id")
        if action in ("accept", "merge"):
            target = finding_map.get(target_id)
            if not target:
                errors.append(label + " 必须引用有效 target_finding_id")
            else:
                accepted_by_target.setdefault(target_id, set()).update(source_ids)
                target_sources = target.get("source_finding_ids", [])
                if isinstance(target_sources, list) and any(sid not in target_sources for sid in source_ids):
                    errors.append(label + f" 的目标发现 {target_id} 未通过 source_finding_ids 回链全部原始发现")
        elif target_id:
            errors.append(label + " 在 reject 时不得填写 target_finding_id")
    for source_id in raw_findings:
        count = disposition_count.get(source_id, 0)
        if count == 0:
            errors.append(f"validation.json: 专家原始发现 {source_id} 缺少 accept/merge/reject 处置")
        elif count > 1:
            errors.append(f"validation.json: 专家原始发现 {source_id} 被重复处置")
    for target_id, target in finding_map.items():
        raw_target_sources = target.get("source_finding_ids", [])
        target_sources = (set(raw_target_sources) if isinstance(raw_target_sources, list)
                          and all(text(sid) for sid in raw_target_sources) else set())
        accepted_sources = accepted_by_target.get(target_id, set())
        if target_sources != accepted_sources:
            errors.append(f"validation.json: 主发现 {target_id} 的回链集合必须与所有 accept/merge 决策一致")

    conflict_ids = []
    for i, conflict in enumerate(conflicts):
        label = f"validation.json: aggregation.conflicts[{i}]"
        if not isinstance(conflict, dict):
            errors.append(label + " 必须是对象")
            continue
        require_fields(conflict, ("id", "source_finding_ids", "resolution", "rationale"), label, errors)
        conflict_ids.append(conflict.get("id"))
        if not text(conflict.get("id")) or not text(conflict.get("resolution")) or not text(conflict.get("rationale")):
            errors.append(label + " 的 id/resolution/rationale 不能为空")
        source_ids = conflict.get("source_finding_ids")
        if (not isinstance(source_ids, list) or any(not text(sid) for sid in source_ids)
                or len(set(source_ids)) < 2 or any(sid not in raw_findings for sid in source_ids)):
            errors.append(label + " 必须引用至少两条不同的已知原始发现")
    conflict_ids = [cid for cid in conflict_ids if text(cid)]
    if len(conflict_ids) != len(set(conflict_ids)):
        errors.append("validation.json: 冲突记录 id 不可重复")


def validate_validation(root, data, errors):
    validate_common(data, "design_validation", errors)
    for field in ("objectives", "success_criteria", "test_cases"):
        if not isinstance(data.get(field), list) or not data.get(field):
            errors.append(f"validation.json: {field} 至少一条")
    cases = data.get("test_cases") or []
    covered_features, covered_flows = set(), set()
    for i, case in enumerate(cases):
        if not isinstance(case, dict):
            errors.append(f"validation.json: test_cases[{i}] 必须是对象")
            continue
        require_fields(case, ("id", "scenario_id", "feature", "task_flow_id", "steps", "expected", "metric"),
                       f"validation.json: test_cases[{i}]", errors)
        covered_features.add((case.get("scenario_id"), case.get("feature")))
        covered_flows.add(case.get("task_flow_id"))
        if not case.get("steps"):
            errors.append(f"validation.json: test_cases[{i}].steps 至少一步")
    evidence = data.get("evidence")
    findings = data.get("findings")
    if not isinstance(evidence, list) or not isinstance(findings, list):
        errors.append("validation.json: evidence/findings 必须是数组")
        evidence, findings = [], []
    evidence_ids = []
    for i, item in enumerate(evidence):
        if not isinstance(item, dict) or not text(item.get("id")) or not text(item.get("method")) or not text(item.get("summary")) or not text(item.get("source")):
            errors.append(f"validation.json: evidence[{i}] 的 id/method/summary/source 不能为空")
        if isinstance(item, dict) and text(item.get("id")):
            evidence_ids.append(item.get("id"))
    if len(evidence_ids) != len(set(evidence_ids)):
        errors.append("validation.json: evidence id 不可重复")
    known_evidence_ids = set(evidence_ids)
    finding_ids = []
    for i, finding in enumerate(findings):
        if not isinstance(finding, dict):
            errors.append(f"validation.json: findings[{i}] 必须是对象")
            continue
        require_fields(finding, ("id", "severity", "description", "related_stage", "recommendation", "status"),
                       f"validation.json: findings[{i}]", errors)
        if text(finding.get("id")):
            finding_ids.append(finding.get("id"))
        if finding.get("severity") not in ("blocker", "major", "minor"):
            errors.append(f"validation.json: findings[{i}].severity 非法")
        if finding.get("related_stage") not in STAGE_IDS:
            errors.append(f"validation.json: findings[{i}].related_stage 非法")
        if finding.get("status") not in ("open", "resolved", "accepted"):
            errors.append(f"validation.json: findings[{i}].status 非法")
        evidence_ids = finding.get("evidence_ids", [])
        if not isinstance(evidence_ids, list) or any(eid not in known_evidence_ids for eid in evidence_ids):
            errors.append(f"validation.json: findings[{i}].evidence_ids 引用了未知证据")
    if len(finding_ids) != len(set(finding_ids)):
        errors.append("validation.json: findings id 不可重复")
    validate_expert_review(data, evidence, findings, errors)
    result = data.get("result", {})
    status = result.get("status") if isinstance(result, dict) else None
    if status not in ("not_run", "passed", "conditional", "failed"):
        errors.append("validation.json: result.status 必须为 not_run/passed/conditional/failed")
    if not isinstance(result, dict) or not text(result.get("summary")):
        errors.append("validation.json: result.summary 不能为空")
    if status in ("passed", "conditional") and not evidence:
        errors.append("validation.json: passed/conditional 必须有验证证据")
    if status in ("passed", "conditional") and not any(
            isinstance(e, dict) and e.get("method") != AI_REVIEW_METHOD for e in evidence):
        errors.append("validation.json: AI 专家会审不能单独支撑 passed/conditional；必须有真实测试、观察、访谈、日志或人工走查证据")
    open_blockers = [f for f in findings if isinstance(f, dict) and f.get("severity") == "blocker" and f.get("status") == "open"]
    if status == "passed" and open_blockers:
        errors.append("validation.json: 存在开放 blocker 时不得标记 passed")
    for entry in scenario_map_entries(root):
        try:
            story = read_json(os.path.join(root, entry["story_map"]))
        except (OSError, json.JSONDecodeError):
            continue
        for _, feature in story_features(story):
            key = (entry["scenario_id"], feature.get("name"))
            if feature.get("priority") == "must" and key not in covered_features:
                errors.append(f"validation.json: 场景 {entry['scenario_id']} 的 must 特性「{feature.get('name')}」缺少 test_cases 覆盖")
    try:
        interaction = read_json(os.path.join(root, "interaction.json"))
        for flow in interaction.get("flows", []):
            if flow.get("task_flow_id") not in covered_flows:
                errors.append(f"validation.json: 任务流 {flow.get('task_flow_id')} 缺少 test_cases 覆盖")
    except (OSError, json.JSONDecodeError):
        pass


VALIDATORS = {
    "requirement_discovery": validate_discovery,
    "requirement_analysis": validate_analysis,
    "concept_design": validate_concept,
    "interaction_design": validate_interaction,
    "technical_solution_design": validate_technical_solution,
    "design_validation": validate_validation,
}


def validate_stage(root, stage_id):
    errors = []
    stage = STAGE_MAP[stage_id]
    for name in stage_artifact_names(root, stage_id):
        if not os.path.isfile(os.path.join(root, name)):
            errors.append(f"缺少工件: {name}")
    if errors:
        return errors
    primary = stage["artifacts"][0]
    try:
        data = read_json(os.path.join(root, primary))
    except (OSError, json.JSONDecodeError) as ex:
        return [f"{primary} 不可读: {ex}"]
    VALIDATORS[stage_id](root, data, errors)
    return errors


def load_state(root):
    return read_json(os.path.join(root, STATE_FILE))


def effective_status(root, state, stage_id):
    record = state.get("stages", {}).get(stage_id, {})
    recorded = record.get("status", "pending")
    if recorded == "completed":
        index = STAGE_IDS.index(stage_id)
        for previous in STAGES[:index]:
            previous_status, previous_reason = effective_status(root, state, previous["id"])
            if previous_status != "completed":
                return "stale", f"上游「{previous['name']}」当前为 {previous_status}，需在其完成后重新登记"
        missing = [n for n in stage_artifact_names(root, stage_id) if not os.path.isfile(os.path.join(root, n))]
        if missing:
            return "missing", "工件已删除: " + ", ".join(missing)
        if record.get("artifact_fingerprint") != artifact_fingerprint(root, stage_id):
            return "modified", "阶段工件在完成登记后发生变化"
        if record.get("input_fingerprint") != input_fingerprint(root, state, stage_id):
            return "stale", "上游工件或项目简报已变化"
        return "completed", "工件与上下游哈希一致"
    if recorded == "needs_rework":
        return "needs_rework", record.get("reason", "验证或变更要求返工")
    if recorded == "in_progress":
        return "in_progress", "阶段已开始但尚未完成登记"
    present = all(os.path.isfile(os.path.join(root, n)) for n in stage_artifact_names(root, stage_id))
    if present:
        return "unregistered", "工件已存在，完成校验后可登记"
    return "missing", "工件不完整"


def build_report(root, state, target):
    if target not in STAGE_MAP:
        raise ValueError(f"未知阶段: {target}")
    rows = []
    plan = []
    for stage in STAGES[:STAGE_IDS.index(target) + 1]:
        status, reason = effective_status(root, state, stage["id"])
        errors = validate_stage(root, stage["id"]) if status in ("unregistered", "modified") else []
        if errors:
            reason += "；校验: " + "；".join(errors)
        row = {"id": stage["id"], "name": stage["name"], "skill": stage["skill"],
               "status": status, "reason": reason, "errors": errors,
               "artifacts": stage_artifact_names(root, stage["id"])}
        rows.append(row)
        if status != "completed":
            plan.append(stage["id"])
    return {"project": state.get("project", {}), "target": target,
            "stages": rows, "execution_plan": plan,
            "ready": not plan}


def cmd_init(args):
    root = os.path.abspath(args.root)
    os.makedirs(root, exist_ok=True)
    path = os.path.join(root, STATE_FILE)
    if os.path.exists(path):
        raise ValueError(f"{STATE_FILE} 已存在；直接执行 check，不要重复 init")
    if not args.project.strip() or not args.brief.strip():
        raise ValueError("project 与 brief 均不能为空")
    state = {"schema_version": 1,
             "project": {"name": args.project.strip(), "brief": args.brief.strip()},
             "stages": {s["id"]: {"status": "pending"} for s in STAGES},
             "history": [{"time": now(), "action": "init", "detail": args.project.strip()}]}
    atomic_json(path, state)
    print(f"[OK] 已初始化 {args.project.strip()}；主流程状态: {path}")


def cmd_check(args):
    root = os.path.abspath(args.root)
    report = build_report(root, load_state(root), args.target)
    if args.json_output:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return
    print(f"项目: {report['project'].get('name', '')}；目标: {STAGE_MAP[args.target]['name']}")
    for row in report["stages"]:
        print(f"- {row['name']} [{row['status']}] {row['reason']} → {row['skill']}")
    if report["ready"]:
        print("[OK] 前置工件齐全且未过期，无需补建。")
    else:
        print("执行计划: " + " → ".join(STAGE_MAP[s]["name"] for s in report["execution_plan"]))


def cmd_complete(args):
    root = os.path.abspath(args.root)
    state = load_state(root)
    stage_id = args.stage
    index = STAGE_IDS.index(stage_id)
    for previous in STAGES[:index]:
        status, reason = effective_status(root, state, previous["id"])
        if status != "completed":
            raise ValueError(f"前置阶段「{previous['name']}」未完成（{status}: {reason}），禁止越级登记")
    errors = validate_stage(root, stage_id)
    if errors:
        raise ValueError("工件门槛未通过：\n- " + "\n- ".join(errors))
    primary = STAGE_MAP[stage_id]["artifacts"][0]
    artifact = read_json(os.path.join(root, primary))
    expected_project = state.get("project", {}).get("name", "")
    if artifact.get("project") != expected_project:
        raise ValueError(f"{primary} 的 project「{artifact.get('project')}」与主流程项目「{expected_project}」不一致")
    record = state["stages"].get(stage_id, {})
    record.update({"status": "completed", "completed_at": now(),
                   "artifacts": artifact_hashes(root, stage_id),
                   "artifact_fingerprint": artifact_fingerprint(root, stage_id),
                   "input_fingerprint": input_fingerprint(root, state, stage_id)})
    record.pop("reason", None)
    state["stages"][stage_id] = record
    state.setdefault("history", []).append({"time": now(), "action": "complete", "stage": stage_id})
    atomic_json(os.path.join(root, STATE_FILE), state)
    print(f"[OK] {STAGE_MAP[stage_id]['name']}已完成登记，后续阶段可继续。")


def cmd_reopen(args):
    root = os.path.abspath(args.root)
    state = load_state(root)
    stage_id = args.stage
    if not args.reason.strip():
        raise ValueError("reopen 必须给出 reason")
    record = state["stages"].get(stage_id, {})
    record.update({"status": "needs_rework", "reason": args.reason.strip(), "reopened_at": now()})
    state["stages"][stage_id] = record
    state.setdefault("history", []).append({"time": now(), "action": "reopen", "stage": stage_id,
                                             "reason": args.reason.strip()})
    atomic_json(os.path.join(root, STATE_FILE), state)
    print(f"[OK] {STAGE_MAP[stage_id]['name']}已重开；执行 check 查看本阶段及下游重建计划。")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("init")
    p.add_argument("--root", default=".")
    p.add_argument("--project", required=True)
    p.add_argument("--brief", required=True)
    p.set_defaults(func=cmd_init)
    for command in ("check", "status"):
        p = sub.add_parser(command)
        p.add_argument("--root", default=".")
        p.add_argument("--target", choices=STAGE_IDS, default="design_validation")
        p.add_argument("--json", dest="json_output", action="store_true")
        p.set_defaults(func=cmd_check)
    p = sub.add_parser("complete")
    p.add_argument("--root", default=".")
    p.add_argument("--stage", choices=STAGE_IDS, required=True)
    p.set_defaults(func=cmd_complete)
    p = sub.add_parser("reopen")
    p.add_argument("--root", default=".")
    p.add_argument("--stage", choices=STAGE_IDS, required=True)
    p.add_argument("--reason", required=True)
    p.set_defaults(func=cmd_reopen)
    args = parser.parse_args()
    try:
        args.func(args)
    except (ValueError, OSError, json.JSONDecodeError) as ex:
        print(f"[FAIL] {ex}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
