#!/usr/bin/env python3
"""hgyjy-user-story: 故事地图交付状态回写旅程图（闭环 export）。

读取 story_map.json + journey_map.json，生成 journey 侧**草稿**变更指令
（resolve_pain 等），供审阅后交给 update_journey.py 执行。不直接改状态。

回写规则:
  特性 status=delivered 且带 origin（"<旅程图名>#<阶段名>"，import 时写入）
    → 定位 journey 侧同名阶段；该特性 why 中引用过的阶段痛点
      （import 时 why=同阶段痛点拼接），凡仍挂在 pain_points 的
      → 生成 resolve_pain 草稿（痛点移入 resolved_pains，图上划线标绿）
    → 附情绪复评提示（阶段痛点解决后 emotion 应重新评估）
  特性 status=unverified
    → 列入待验证清单（不生成指令）：人工验证后
      ① story 侧 set_feature status=verified
      ② journey 侧 set_stage evidence=fact

幂等：已在 resolved_pains 的痛点自动跳过；origin 图名与当前 journey_map
不符时按阶段名继续匹配并给出 warning（图可能中途改名）。

用法:
  python3 export_to_journey.py --story story_map.json --journey journey_map.json \
      [--output backwrite_ops.json]

  # 审阅后应用
  python3 update_journey.py --file journey_map.json --changes "$(cat backwrite_ops.json)"
"""

import argparse
import json
import os
import sys

# journey skill 的 update_journey.py 默认相对位置（同插件目录下）
DEFAULT_UPDATE_JOURNEY = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "..", "..", "hgyjy-user-journey", "scripts", "update_journey.py")


def _load(path, label):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        print(f"[错误] {label}不存在: {path}", file=sys.stderr)
        sys.exit(1)
    except json.JSONDecodeError as ex:
        print(f"[错误] {label}不是合法 JSON: {ex}", file=sys.stderr)
        sys.exit(1)


def _all_features(story):
    for j in story.get("journeys", []):
        for ft in j.get("features", []):
            yield j["name"], ft
        for b in j.get("behaviors", []):
            for ft in b.get("features", []):
                yield j["name"], ft


def main():
    ap = argparse.ArgumentParser(description="故事地图交付状态回写旅程图（草稿）")
    ap.add_argument("--story", required=True, help="story_map.json 路径")
    ap.add_argument("--journey", required=True, help="journey_map.json 路径")
    ap.add_argument("--output", help="回写草稿输出路径（缺省打印到 stdout）")
    args = ap.parse_args()

    story = _load(args.story, "故事地图")
    jmap = _load(args.journey, "旅程图")

    journey_name = jmap.get("journey", {}).get("name", "")
    stages = {s["name"]: s for s in jmap.get("stages", [])}

    ops = []
    notes = []
    unverified = []
    delivered_count = 0

    for jname, ft in _all_features(story):
        status = ft.get("status") or ""
        fname = ft.get("name", "?")
        if status == "unverified":
            unverified.append((jname, fname, ft.get("origin", "")))
            continue
        if status != "delivered":
            continue
        delivered_count += 1
        origin = ft.get("origin") or ""
        if not origin:
            notes.append(f"「{fname}」已交付但无 origin 溯源，无法自动回写，请人工核对旅程图")
            continue
        if "#" in origin:
            map_name, stage_name = origin.rsplit("#", 1)
        else:
            map_name, stage_name = "", origin
        if map_name and journey_name and map_name != journey_name:
            notes.append(f"「{fname}」origin 图名《{map_name}》与当前旅程图《{journey_name}》不符，"
                         f"按阶段名「{stage_name}」继续匹配")
        stage = stages.get(stage_name)
        if stage is None:
            notes.append(f"「{fname}」origin 阶段「{stage_name}」在旅程图中不存在，跳过")
            continue
        why = ft.get("why") or ""
        resolved = set(stage.get("resolved_pains", []))
        hit = 0
        for pain in stage.get("pain_points", []):
            if pain in resolved:
                continue
            if why and pain in why:
                ops.append({"op": "resolve_pain", "stage": stage_name, "value": pain})
                resolved.add(pain)
                hit += 1
        if hit:
            notes.append(f"「{fname}」→ 阶段「{stage_name}」回写 {hit} 条已解决痛点；"
                         f"建议复评该阶段情绪（原 emotion={stage.get('emotion')}）")
        else:
            notes.append(f"「{fname}」已交付，但阶段「{stage_name}」痛点与其 why 无文本匹配"
                         f"（特性可能改过 why），请人工核对")

    text = json.dumps(ops, ensure_ascii=False, indent=2)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(text + "\n")
        print(f"回写草稿已写出 {args.output}（{len(ops)} 条指令）", file=sys.stderr)
    else:
        print(text)

    print(f"\n===== 回写摘要 =====", file=sys.stderr)
    print(f"  已交付特性 {delivered_count} 条 → 生成 resolve_pain 草稿 {len(ops)} 条", file=sys.stderr)
    for n in notes:
        print(f"  [审阅] {n}", file=sys.stderr)
    if unverified:
        print(f"  --- 待验证清单（{len(unverified)} 条，人工验证后处理）---", file=sys.stderr)
        for jname, fname, origin in unverified:
            print(f"  [待验证] 「{fname}」（旅程: {jname}）", file=sys.stderr)
            print(f"      验证后: story 侧 set_feature status=verified；"
                  f"journey 侧对应阶段 set_stage evidence=fact", file=sys.stderr)
    if ops:
        uj = os.path.normpath(DEFAULT_UPDATE_JOURNEY)
        print(f"审阅后执行: python3 {uj} --file journey_map.json "
              f"--changes \"$(cat {args.output or '回写草稿.json'})\"", file=sys.stderr)
    else:
        print("  无可回写内容（无已交付且痛点匹配的特性）", file=sys.stderr)


if __name__ == "__main__":
    main()
