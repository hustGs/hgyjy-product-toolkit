#!/usr/bin/env python3
"""hgyjy-user-story: 从 hgyjy-user-journey 的旅程图输出导入草稿。

读取 journey_map.json（用户旅程图状态文件），生成一份**草稿**变更指令
JSON 数组，供人工/LLM 审阅修订后交给 update_map.py 执行。不直接改状态。

映射规则（v1.1 完整版）:
  journey.persona + scenario   → requirement.scenario（带【旅程图】出处标注）
  各阶段 pain_points 汇总      → requirement.pain_points
  journey.expectations         → requirement.goals
  阶段名序列                    → add_journey 骨干草稿（description=阶段 goal，
                                 名词短语，建议改动词短语）
  阶段 actions[]               → add_behavior 行为骨架（--no-behaviors 关闭）
  阶段 opportunities[]          → add_feature 草稿：
      what=机会点原文，why=同阶段痛点，who=persona，when="（阶段名）阶段"
      dod=痛点逐条「不再出现」（量化指标待补）
      type=关键词分类（feature/process/ops/training，非 feature 单独提醒）
      origin="<旅程图名>#<阶段名>"（供 export_to_journey.py 回写定位）
  阶段 emotion <= -1（低谷）或 == 2（峰值保护）→ 特性预填 priority=must（可推翻）
  阶段 evidence==hypothesis     → status=unverified + description 标注待验证
  moments[]                     → 审阅提示；文本含阶段名时标注该阶段含关键时刻

跨旅程查重：同旅程内 what 原文相同自动跳过（幂等）；跨旅程相同或高相似
（SequenceMatcher ≥ 0.7）只提示疑似重复，不自动合并。

用法:
  python3 import_journey.py --journey journey_map.json \
      [--story story_map.json] [--output draft_ops.json] [--no-behaviors]

一张旅程图只导入一张故事地图；如需拆图，先拆成不同使用场景并分别建旅程图。

  # 审阅修订后应用
  python3 update_map.py --file story_map.json --changes "$(cat draft_ops.json)"
"""

import argparse
import difflib
import json
import os
import re
import subprocess
import sys

UPDATE_MAP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "update_map.py")

EMOTION_LOW_THRESHOLD = -1   # 情绪低谷 → must
EMOTION_PEAK = 2             # 体验峰值 → must（保护/放大峰值）
NAME_MAX = 24
DUP_RATIO = 0.7              # 跨旅程疑似重复相似度阈值

# 机会点类型分流关键词（草稿必审，误判可在审阅时改 type）
TYPE_KEYWORDS = (
    ("training", ("培训", "教程", "手册", "教学", "训练", "上岗", "学习", "文档")),
    ("process", ("流程", "审批", "制度", "规范", "职责", "协作", "交接",
                 "sop", "标准化", "表单")),
    ("ops", ("运营", "推广", "回访", "巡检", "客服", "驻场", "服务台", "宣传")),
)


def _classify(text):
    """机会点 → 类型。命中多个类别时按 training > process > ops 优先（更具体的非软件类型优先）。"""
    low = text.lower()
    for type_, keywords in TYPE_KEYWORDS:
        if any(k in low for k in keywords):
            return type_
    return "feature"


def _norm(text):
    """查重规范化：去空白与常见标点、小写。"""
    return re.sub(r"[\s，。；、,.;:!?！？（）()【】\[\]\"'“”‘’…—-]+", "", text or "").lower()


def _short(text, used):
    """特性名：截断到 NAME_MAX（优先在标点边界截断），保证同一旅程内唯一。"""
    if len(text) <= NAME_MAX:
        name = text
    else:
        cut = text[:NAME_MAX]
        # 优先在最后一个分隔符处截断，避免截在词中间
        m = list(re.finditer(r"[，、；,;：:。\s]", cut))
        if m and m[-1].start() >= 8:
            name = cut[:m[-1].start()]
        else:
            name = cut + "…"
    if name not in used:
        used.add(name)
        return name
    i = 2
    while f"{name}({i})" in used:
        i += 1
    name = f"{name}({i})"
    used.add(name)
    return name


def main():
    ap = argparse.ArgumentParser(description="从旅程图导入故事地图草稿")
    ap.add_argument("--journey", required=True, help="journey_map.json 路径")
    ap.add_argument("--story", default="story_map.json",
                    help="目标 story_map.json（缺省 ./story_map.json，不存在则自动 init）")
    ap.add_argument("--output", help="草稿指令输出路径（缺省打印到 stdout）")
    ap.add_argument("--stages",
                    help="已禁用：一张旅程图只能对应一张故事地图，不能再按阶段拆成多图")
    ap.add_argument("--no-behaviors", action="store_true",
                    help="不生成用户行为骨架（默认按阶段 actions 生成）")
    args = ap.parse_args()

    try:
        with open(args.journey, "r", encoding="utf-8") as f:
            jmap = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError) as ex:
        print(f"[错误] 无法读取旅程图: {ex}", file=sys.stderr)
        sys.exit(1)

    journey = jmap.get("journey", {})
    stages = jmap.get("stages", [])
    moments = jmap.get("moments", [])
    if not journey.get("name") or not isinstance(stages, list):
        print("[错误] journey_map.json 结构不完整（缺少 journey.name 或 stages）", file=sys.stderr)
        sys.exit(1)

    if args.stages:
        print("[错误] 一张旅程图只能对应一张故事地图，不能按阶段拆分；"
              "请先拆分为不同使用场景并分别建立旅程图", file=sys.stderr)
        sys.exit(1)

    # 目标故事地图：不存在则用 update_map.py 现场 init（仍走脚本，不直接写 JSON）
    if not os.path.exists(args.story):
        init_op = {"op": "init", "name": journey["name"],
                   "scenario_id": journey.get("scenario_id", ""),
                   "source_journey": journey["name"]}
        r = subprocess.run([sys.executable, UPDATE_MAP, "--file", args.story,
                            "--changes", json.dumps([init_op], ensure_ascii=False)],
                           capture_output=True, text=True)
        if r.returncode != 0:
            print(r.stderr.strip() or r.stdout.strip(), file=sys.stderr)
            sys.exit(1)
        print(f"已初始化故事地图: {args.story}", file=sys.stderr)

    try:
        with open(args.story, "r", encoding="utf-8") as f:
            existing = json.load(f)
    except json.JSONDecodeError as ex:
        print(f"[错误] 故事地图不是合法 JSON: {ex}", file=sys.stderr)
        sys.exit(1)

    scenario_id = journey.get("scenario_id", "")
    source_journey = journey["name"]
    for field, expected in (("scenario_id", scenario_id), ("source_journey", source_journey)):
        existing_value = existing.get(field, "")
        if existing_value and expected and existing_value != expected:
            print(f"[错误] 目标故事地图已绑定 {field}={existing_value}，"
                  f"不能再导入 {expected}；一张故事地图只能对应一张旅程图", file=sys.stderr)
            sys.exit(1)

    ops = []
    binding = {}
    if scenario_id and existing.get("scenario_id") != scenario_id:
        binding["scenario_id"] = scenario_id
    if existing.get("source_journey") != source_journey:
        binding["source_journey"] = source_journey
    if binding:
        binding["op"] = "set_binding"
        ops.append(binding)
    notes = []       # 审阅提示
    warnings = []    # 假设/待验证清单

    pains = []
    for s in stages:
        for p in s.get("pain_points", []):
            if p not in pains:
                pains.append(p)

    req = {}
    if not (existing or {}).get("requirement", {}).get("scenario"):
        req["scenario"] = (f"【源自旅程图《{journey['name']}》】角色：{journey.get('persona', '')}。"
                           f"场景：{journey.get('scenario', '')}")
    if pains and not (existing or {}).get("requirement", {}).get("pain_points"):
        req["pain_points"] = "；".join(f"（{s['name']}）{p}" for s in stages
                                       for p in s.get("pain_points", []))
    if not (existing or {}).get("requirement", {}).get("goals"):
        req["goals"] = journey.get("expectations", "")
    if not (existing or {}).get("requirement", {}).get("source"):
        req["source"] = "hgyjy-user-journey 用户旅程图分析输出"

    if req:
        op = {"op": "set_requirement"}
        op.update(req)
        ops.append(op)

    existing_journeys = ({j["name"] for j in existing.get("journeys", [])}
                         if existing else set())

    # 跨旅程查重池：已有全部特性的 (journey名, name, what, 规范化what)
    pool = []
    for j in (existing or {}).get("journeys", []):
        feats = list(j.get("features", []))
        for b in j.get("behaviors", []):
            feats.extend(b.get("features", []))
        for ft in feats:
            pool.append((j["name"], ft.get("name", ""), ft.get("what") or "",
                         _norm(ft.get("what") or ft.get("name") or "")))

    def _cross_dup(jname, opp_text):
        """返回跨旅程疑似重复提示列表（同 journey 精确匹配由幂等逻辑处理）。"""
        hints = []
        n = _norm(opp_text)
        for pj, pname, pwhat, pnorm in pool:
            if pj == jname or not pnorm or not n:
                continue
            if pnorm == n:
                hints.append(f"与旅程「{pj}」特性「{pname}」原文相同，疑似重复")
            elif difflib.SequenceMatcher(None, n, pnorm).ratio() >= DUP_RATIO:
                hints.append(f"与旅程「{pj}」特性「{pname}」（{pwhat[:20]}…）高度相似，建议人工合并")
        return hints

    for s in stages:
        if s["name"] not in existing_journeys:
            op = {"op": "add_journey", "name": s["name"]}
            if s.get("goal"):
                op["description"] = s["goal"]
            ops.append(op)
            note = f"旅程步骤「{s['name']}」源自旅程图阶段（名词短语，建议改动词短语）"
            if s.get("goal"):
                note += "，阶段目标已写入 description"
            notes.append(note)
        # 行为骨架：阶段 actions → behaviors（特性默认仍挂旅程级，审阅时可迁移）
        if not args.no_behaviors and s["name"] not in existing_journeys:
            existing_bnames = set()
            used_b = set()
            for act in s.get("actions", []):
                bname = _short(act, used_b)
                if bname in existing_bnames:
                    continue
                existing_bnames.add(bname)
                ops.append({"op": "add_behavior", "journey": s["name"], "name": bname})
            if existing_bnames:
                notes.append(
                    f"旅程「{s['name']}」已按 {len(existing_bnames)} 条用户行动生成行为骨架；"
                    f"特性默认挂旅程级，审阅时建议迁移到行为下"
                    f"（delete 原特性 + add_feature 带 behavior 参数）")

    def _journey_features(jname):
        """返回该旅程已有特性的 (名称集合, what 原文集合)。"""
        names, whats = set(), set()
        if existing:
            for j in existing.get("journeys", []):
                if j["name"] != jname:
                    continue
                feats = list(j.get("features", []))
                for b in j.get("behaviors", []):
                    feats.extend(b.get("features", []))
                names = {f["name"] for f in feats}
                whats = {f.get("what") for f in feats}
        return names, whats

    # 关键时刻：文本包含阶段名 → 该阶段特性排期权重提示
    moment_stages = set()
    for m in moments:
        for s in stages:
            if s["name"] in m:
                moment_stages.add(s["name"])
    for m in moments:
        notes.append(f"关键时刻（供排期参考，未生成指令）: {m}")

    persona = journey.get("persona", "")
    for s in stages:
        hypo = s.get("evidence") == "hypothesis"
        stage_pains = s.get("pain_points", [])
        why = "；".join(stage_pains)
        emo = s.get("emotion")
        is_low = emo is not None and emo <= EMOTION_LOW_THRESHOLD
        is_peak = emo is not None and emo == EMOTION_PEAK
        suggest_must = is_low or is_peak
        used, existing_whats = _journey_features(s["name"])
        n_must = 0
        for opp_text in s.get("opportunities", []):
            if opp_text in existing_whats:
                continue
            name = _short(opp_text, used)
            desc = ""
            status = ""
            if hypo:
                desc = "【源自旅程图假设阶段·内容待验证】"
                status = "unverified"
                warnings.append(f"「{name}」（{s['name']}）来自假设阶段")
            ft = {"op": "add_feature", "journey": s["name"], "name": name,
                  "what": opp_text, "why": why, "description": desc,
                  "who": persona, "when": f"{s['name']}阶段",
                  "type": _classify(opp_text),
                  "origin": f"{journey['name']}#{s['name']}"}
            if stage_pains:
                ft["dod"] = "；".join(f"「{p}」不再出现" for p in stage_pains) + "（量化指标待补）"
            if status:
                ft["status"] = status
            if ft["type"] != "feature":
                notes.append(f"「{name}」分类为 {ft['type']}（非软件功能），请确认是否进入 backlog")
            for hint in _cross_dup(s["name"], opp_text):
                notes.append(f"「{name}」{hint}")
            if suggest_must:
                ft["priority"] = "must"
                n_must += 1
            if s["name"] in moment_stages:
                notes.append(f"「{name}」所在阶段「{s['name']}」含关键时刻，建议优先排期")
            ops.append(ft)
        if suggest_must and n_must:
            reason = f"情绪低谷（{emo}）" if is_low else f"体验峰值（{emo}，保护/放大峰值）"
            notes.append(f"阶段「{s['name']}」{n_must} 条特性已按{reason}预填 must，可推翻；"
                         f"同阶段信号共享，请仅保留核心条目")

    out = ops
    text = json.dumps(out, ensure_ascii=False, indent=2)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(text + "\n")
        print(f"草稿已写出 {args.output}（{len(ops)} 条指令）", file=sys.stderr)
    else:
        print(text)

    print(f"\n===== 导入摘要（{len(ops)} 条草稿指令）=====", file=sys.stderr)
    for n in notes:
        print(f"  [审阅] {n}", file=sys.stderr)
    if warnings:
        print(f"  --- 待验证（{len(warnings)} 条，来自假设阶段）---", file=sys.stderr)
        for w in warnings:
            print(f"  [待验证] {w}", file=sys.stderr)
    print("审阅修订后执行: python3 update_map.py --file story_map.json "
          "--changes \"$(cat 草稿.json)\"", file=sys.stderr)


if __name__ == "__main__":
    main()
