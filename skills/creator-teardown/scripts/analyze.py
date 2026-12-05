#!/usr/bin/env python3
"""Turn profile.json + notes.json into stats, a contact sheet, insights.md and a report draft.

Usage:
  python3 analyze.py creators/xhs-123 --top 10

Writes into the same directory:
  stats.json       all numbers used by the report
  sheet.jpg        contact sheet with index, likes and short title
  insights.md      handoff for content-recipe
  report.draft.md  answer-me-with-html draft with numbers filled in
"""
from __future__ import annotations

import argparse
import json
import os
import re
import statistics
import sys
from datetime import datetime, timedelta

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    Image = None

CJK_FONT_CANDIDATES = [
    "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
]
TIME_WORDS = ("童年", "少年", "小时候", "那年", "后来", "再见", "最后", "年", "月")
MORNING = (6, 12)
EVENING = (18, 24)


def score(note: dict) -> int:
    value = note.get("likes")
    if value is None:
        value = note.get("views")
    return int(value or 0)


def metric_name(notes: list[dict]) -> str:
    return "点赞" if any(n.get("likes") is not None for n in notes) else "播放"


def load(path: str, default):
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def parse_time(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def title_stats(notes: list[dict]) -> dict:
    titles = [n["title"] for n in notes]
    lengths = [len(re.sub(r"\s", "", t)) for t in titles]
    return {
        "avg_len": round(statistics.mean(lengths), 1) if lengths else 0,
        "ellipsis": sum(1 for t in titles if "…" in t or "..." in t),
        "second_person": sum(1 for t in titles if re.search(r"人[，,]", t)),
        "time_word": sum(1 for t in titles if any(w in t for w in TIME_WORDS)),
        "digit": sum(1 for t in titles if re.search(r"\d", t)),
    }


def week_buckets(notes: list[dict]) -> list[dict]:
    dated = [(parse_time(n["published_at"]), n) for n in notes]
    dated = [(t, n) for t, n in dated if t]
    if not dated:
        return []
    dated.sort(key=lambda x: x[0])
    start = dated[0][0]
    buckets: dict[int, list[dict]] = {}
    for t, n in dated:
        idx = (t.date() - start.date()).days // 7
        buckets.setdefault(idx, []).append(n)
    out = []
    for idx in sorted(buckets):
        group = buckets[idx]
        lo = start + timedelta(days=7 * idx)
        hi = lo + timedelta(days=6)
        out.append({
            "label": f"{lo:%m-%d}~{hi:%m-%d}",
            "n": len(group),
            "avg": round(statistics.mean(score(n) for n in group), 1),
            "total": sum(score(n) for n in group),
        })
    return out


def hour_buckets(notes: list[dict]) -> dict:
    out = {"早 06-12": 0, "午 12-18": 0, "晚 18-24": 0, "夜 00-06": 0}
    for n in notes:
        t = parse_time(n["published_at"])
        if not t:
            continue
        h = t.hour
        if MORNING[0] <= h < MORNING[1]:
            out["早 06-12"] += 1
        elif EVENING[0] <= h < EVENING[1]:
            out["晚 18-24"] += 1
        elif h >= EVENING[1] or h < MORNING[0]:
            out["夜 00-06"] += 1
        else:
            out["午 12-18"] += 1
    return out


def build_stats(profile: dict, notes: list[dict], top_n: int) -> dict:
    likes = [score(n) for n in notes]
    ranked = sorted(notes, key=score, reverse=True)
    top = ranked[:top_n]
    total = sum(likes)
    dated = sorted([n for n in notes if n.get("published_at")], key=lambda n: n["published_at"])
    return {
        "n": len(notes),
        "metric": metric_name(notes),
        "total_likes": total,
        "mean": round(statistics.mean(likes), 1) if likes else 0,
        "median": statistics.median(likes) if likes else 0,
        "max": max(likes) if likes else 0,
        "min": min(likes) if likes else 0,
        "top_n": top_n,
        "top_n_sum": sum(score(n) for n in top),
        "top_n_share": round(sum(score(n) for n in top) / total * 100, 1) if total else 0,
        "top_n_threshold": score(top[-1]) if top else 0,
        "first_date": dated[0]["published_at"][:10] if dated else None,
        "last_date": dated[-1]["published_at"][:10] if dated else None,
        "span_days": (
            (parse_time(dated[-1]["published_at"]).date() - parse_time(dated[0]["published_at"]).date()).days + 1
            if len(dated) > 1 else 1
        ),
        "type_counts": {t: sum(1 for n in notes if n["type"] == t) for t in {n["type"] for n in notes}},
        "weeks": week_buckets(notes),
        "hours": hour_buckets(notes),
        "title": title_stats(notes),
        "missing": {
            "collects": sum(1 for n in notes if n.get("collects") is None),
            "comments": sum(1 for n in notes if n.get("comments") is None),
            "ids": sum(1 for n in notes if not n.get("id")),
        },
        "top": [
            {"rank": i, "title": n["title"], "score": score(n),
             "type": n["type"], "published_at": n["published_at"]}
            for i, n in enumerate(top, 1)
        ],
    }


def make_sheet(notes: list[dict], out_path: str, cols: int = 6) -> str | None:
    if Image is None:
        print("缺少 Pillow，跳过封面拼图。pip install pillow")
        return None
    items = [n for n in notes if n.get("cover") and os.path.exists(n["cover"])]
    if not items:
        print("没有本地封面，跳过拼图。")
        return None
    w, h = 320, 460
    rows = (len(items) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * w, rows * h), "white")
    font = None
    for path in CJK_FONT_CANDIDATES:
        if os.path.exists(path):
            font = ImageFont.truetype(path, 20)
            break
    if font is None:
        font = ImageFont.load_default()
    for i, note in enumerate(items):
        im = Image.open(note["cover"]).convert("RGB")
        im.thumbnail((w, h - 36))
        x, y = (i % cols) * w, (i // cols) * h
        sheet.paste(im, (x + (w - im.width) // 2, y))
        label = f"#{i + 1} {score(note)}"
        ImageDraw.Draw(sheet).text((x + 8, y + h - 30), label, fill="black", font=font)
    sheet.save(out_path, quality=88)
    print(f"封面拼图: {out_path}")
    return out_path


def write_insights(path: str, profile: dict, stats: dict, notes: list[dict]) -> None:
    weeks = "\n".join(
        f"- {w['label']}: {w['n']} 条，均值 {w['avg']}" for w in stats["weeks"]
    )
    hours = "\n".join(f"- {k}: {v} 条" for k, v in stats["hours"].items())
    top = "\n".join(
        f"| {r['rank']} | {r['title']} | {r['score']} | {r['published_at'][:10] if r['published_at'] else ''} |"
        for r in stats["top"]
    )
    gaps = profile.get("data_quality") or []
    gap_text = "\n".join(f"- {g}" for g in gaps) or "- 无"
    body = f"""# {profile.get('handle')} 拆解结论

平台: {profile.get('platform')} · 抓取: {profile.get('captured_at')}
粉丝: {profile.get('followers')} · 获赞与收藏: {profile.get('likes_collects')}

## 数据

- 笔记 {stats['n']} 条，{stats['first_date']} 至 {stats['last_date']}，共 {stats['span_days']} 天
- {stats['metric']}合计 {stats['total_likes']}，均值 {stats['mean']}，中位 {stats['median']}，最高 {stats['max']}
- 前 {stats['top_n']} 条合计 {stats['top_n_sum']}，占 {stats['top_n_share']}%，门槛 {stats['top_n_threshold']}
- 类型: {stats['type_counts']}

按周:

{weeks}

发布时段:

{hours}

标题特征:

- 平均 {stats['title']['avg_len']} 字
- 含省略号 {stats['title']['ellipsis']} 条
- 含「人，」{stats['title']['second_person']} 条
- 含时间词 {stats['title']['time_word']} 条
- 含数字 {stats['title']['digit']} 条

## Top {stats['top_n']}

| # | 标题 | {stats['metric']} | 发布 |
| --- | --- | --- | --- |
{top}

## 主题编码

（待补：逐张看 sheet.jpg，给每条打场景/人物/道具/情绪标签，并写 3 条以上观察）

## 可迁移公式

（待补：5 条以内，每条一句话，必须能落到拍摄或写作动作）

## 不能迁移

（待补：平台特性、账号人设、资源门槛）

## 数据缺口

{gap_text}
"""
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(body)


def chart_rows(notes: list[dict]) -> str:
    dated = [n for n in notes if n.get("published_at")]
    dated.sort(key=lambda n: n["published_at"])
    top = max((score(n) for n in dated), default=0)
    seen: dict[str, int] = {}
    rows = []
    for n in dated:
        label = n["published_at"][5:10]
        seen[label] = seen.get(label, 0) + 1
        if seen[label] > 1:
            label += f"#{seen[label]}"
        star = "*" if score(n) == top else ""
        rows.append(f"{star}{label} | {score(n)}")
    return "\n".join(rows)


def write_draft(path: str, profile: dict, stats: dict, notes: list[dict]) -> None:
    top_rows = "\n".join(
        f"| {r['rank']} | {r['title']} | {r['score']} | （待补） | {r['published_at'][:10] if r['published_at'] else ''} |"
        for r in stats["top"]
    )
    weeks = "，".join(f"{w['label']} 均值 {w['avg']}" for w in stats["weeks"])
    gaps = profile.get("data_quality") or []
    gap_line = "；".join(gaps) if gaps else "无已知缺口"
    top_title = stats["top"][0]["title"] if stats["top"] else "（无）"
    top_cover = next(
        (n["cover"] for n in sorted(notes, key=score, reverse=True) if n.get("cover")),
        None,
    )
    if top_cover:
        image_block = f"![（待补：封面说明）]({os.path.abspath(top_cover)})"
    else:
        image_block = "（没有本地封面，本节改用文字描述）"
    timeline_rows = "\n".join(
        f"{w['label']} | 第 {i} 周 | {w['n']} 条，均值 {w['avg']}"
        for i, w in enumerate(stats["weeks"], 1)
    )
    draft = f"""---
title: {profile.get('handle')} · 账号拆解
subtitle: {stats['n']} 条笔记，前 {stats['top_n']} 条占 {stats['top_n_share']}% {stats['metric']}
source: {profile.get('platform')} · 抓取 {profile.get('captured_at')}
file: teardown-{profile.get('platform')}
cols: 3
---
{profile.get('handle')} 共 {stats['n']} 条笔记，均值 {stats['mean']}。前 {stats['top_n']} 条贡献 {stats['top_n_share']}% 的{stats['metric']}。

## A 结论

```callout info 一句话公式
（待补：用一句话写清这个号靠什么拿流量，不超过 40 字）
```

```kv
账号: {profile.get('handle')}（{profile.get('location') or '未知'}）
粉丝: {profile.get('followers') or '未知'}
笔记: {stats['n']} 条 / {stats['span_days']} 天
均值 / 中位: {stats['mean']} / {stats['median']}
最高: {stats['max']}
```

## B {stats['metric']} Top {stats['top_n']}

| # | 标题 | {stats['metric']} | 主题 | 发布 |
| --- | --- | --- | --- | --- |
{top_rows}

```callout warn 数据口径
榜单按{stats['metric']}排序。{gap_line}。
```

## C {stats['metric']}走势

按周均值：{weeks}。

```chart line
{chart_rows(notes)}
```

（待补：指出拐点与对应动作，一句话）

## D 选题母题

| 母题 | 标题样例 | 条数 | 均值 |
| --- | --- | --- | --- |
{chr(10).join(f"| （待补） | {r['title']} | 1 | {r['score']} |" for r in stats['top'][:5])}

（待补：合并成 4–5 个母题，写出条均与账号均值的倍数关系）

## E 标题公式

```annot
# （待补：为什么这句有效）
[{top_title}]{{（待补：这句的作用）}}
> （待补：字数、句式、留白）
```

（待补：列 3–5 条可套用的句式，再列禁用词）

## F 视觉公式

{image_block}

| 维度 | 做法 | 作用 |
| --- | --- | --- |
| 场景 | （待补） | （待补） |
| 角色 | （待补） | （待补） |
| 视角 | （待补） | （待补） |
| 封面 | （待补） | （待补） |
| 色调 | （待补） | （待补） |

## G 节奏

```timeline
{timeline_rows}
```

（待补：发布时段、更新频率、爆款后的追更动作）

## H 反例与复用

| 做法 | 结果 | 判断 |
| --- | --- | --- |
| （待补） | （待补） | no |

```callout ok 复刻步骤
1. （待补）
2. （待补）
3. （待补）
```
"""
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(draft)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("--top", type=int, default=10)
    args = ap.parse_args()

    profile = load(os.path.join(args.dir, "profile.json"), {})
    notes = load(os.path.join(args.dir, "notes.json"), [])
    if not notes:
        raise SystemExit(f"{args.dir}/notes.json 为空，先跑 fetch 脚本。")

    for note in notes:
        if note.get("cover") and not os.path.isabs(note["cover"]):
            note["cover"] = os.path.join(args.dir, note["cover"])

    ranked = sorted(notes, key=score, reverse=True)
    stats = build_stats(profile, notes, args.top)
    with open(os.path.join(args.dir, "stats.json"), "w", encoding="utf-8") as fh:
        json.dump(stats, fh, ensure_ascii=False, indent=2)

    make_sheet(ranked, os.path.join(args.dir, "sheet.jpg"))
    write_insights(os.path.join(args.dir, "insights.md"), profile, stats, notes)
    write_draft(os.path.join(args.dir, "report.draft.md"), profile, stats, notes)
    print(f"统计: {args.dir}/stats.json")
    print(f"结论: {args.dir}/insights.md")
    print(f"草稿: {args.dir}/report.draft.md（补全后渲染）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
